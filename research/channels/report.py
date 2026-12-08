"""Self-contained offline channel picker; raw sensor arrays stay on the user's machine."""
import base64
import json
from html import escape
from io import BytesIO

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


REASONS = {"constant_fit": "학습 기준값이 일정함", "fit_outside_limits": "학습 기준 구간 안에서 관리한계 이탈",
           "duplicate_label_rows": "동일 채널 라벨 행 중복", "no_observed_test": "test 관측값 없음",
           "insufficient_or_nonfinite_fit": "학습 구간 길이 부족 또는 비유한 값", "unresolved_limits": "관리한계 계산 불가"}


def chart_image(values, record, fit, marked):
    fig, (ax, track) = plt.subplots(2, 1, figsize=(10, 3.7), sharex=True,
                                    gridspec_kw={"height_ratios": [5, 1]}, layout="constrained")
    x = np.arange(len(values))
    ax.plot(x, np.where(np.isfinite(values), values, np.nan), color="#253e55", linewidth=.8)
    for start, end in record["labels"] or []:
        ax.axvspan(start-.5, end+.5, color="#ffc75a", alpha=.42)
        track.broken_barh([(start-.5, end-start+1)], (.58, .3), facecolors="#b47a16")
    for start, end in record.get("alarms", []):
        track.broken_barh([(start-.5, end-start+1)], (.08, .3), facecolors="#bc3854")
    if "limits" in fit:
        for limit in fit["limits"]:
            ax.axhline(limit, color="#317a72", ls="--", linewidth=1)
    ax.scatter(x[marked], values[marked], s=7, color="#bc3854", zorder=3)
    ax.set(ylabel="Scaled signal", title=f"{record['spacecraft']}  /  {record['channel']}   ·   test")
    ax.grid(axis="y", alpha=.15)
    track.set(ylim=(0,1), xlim=(-.5,len(values)-.5), xlabel="Test sample index (0-based)")
    track.set_yticks([.23,.73], ["Alarm","Label"])
    for axis in (ax,track):
        axis.spines[["right","top"]].set_visible(False)
    out = BytesIO()
    try:
        fig.savefig(out, format="png", dpi=105)
        return base64.b64encode(out.getvalue()).decode("ascii")
    finally:
        plt.close(fig)


def fraction(value):
    return "산출 불가" if value is None else f"{value:.1%}"


def panel(record, image):
    labels = record["labels"]
    n = record["test_n"]
    notes = f"test {n:,}시점 · 결측/비유한 {record['unknown_n']:,}시점"
    if record["hold"]:
        reason = REASONS[record["hold"]]
        details = f"<p><b>평가 보류</b> · {reason}. 경보와 성능 수치를 산출하지 않았습니다.</p>"
        if labels is None:
            notes += " · 라벨 중복으로 정답 구간 표시 보류"
    else:
        m = record["metrics"]["chart"]
        details = (f"<p><b>사건 포착 {m['hits']}/{m['events']} ({fraction(m['event_recall'])})</b>"
                   f" · 놓침 {m['misses']}건 · 오경보 {m['false_alarm_intervals']}구간"
                   f" / 전체 경보 {m['alarm_intervals']}구간</p>")
        delays = []
        for (start,end), lag in zip(labels, m["delay_by_event_samples"]):
            status = "놓침" if lag is None else f"{lag:,}시점 후"
            delays.append(f"<tr><td>{start:,}–{end:,}</td><td>{status}</td></tr>")
        if delays:
            details += "<table><tr><th>라벨 구간 (양 끝 포함)</th><th>첫 포착 지연</th></tr>" + "".join(delays) + "</table>"
    return (f"<h2>{escape(record['spacecraft'])} / {escape(record['channel'])}</h2>"
            f"<p>{notes}</p><img alt='센서 기록과 라벨·경보 구간' src='data:image/png;base64,{image}'>"
            + details)


def write_report(path, report, images):
    rows = report["channels"]
    summary = {k: v for k, v in report.items() if k != "channels"}
    summary["channels"] = [{k: v for k, v in row.items() if k not in ("labels", "alarms")}
                           for row in rows]
    path.with_name("summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    active = next((i for i, r in enumerate(rows) if r["hold"] is None), 0)
    options, sections = [], []
    for i, (r,image) in enumerate(zip(rows, images, strict=True)):
        status = "평가 보류" if r["hold"] else "평가 완료"
        options.append(f"<option value='{i}' {'selected' if i==active else ''}>{escape(r['channel'])} · {status}</option>")
        sections.append(f"<section {'hidden' if i!=active else ''}>{panel(r,image)}</section>")
    path.write_text(f"""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>MelSpace 채널 평가</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f5f7f9;color:#192c3a;font:16px/1.55 system-ui,sans-serif}}
main{{max-width:1040px;margin:auto;padding:clamp(16px,4vw,44px)}}h1,h2{{line-height:1.2}}
section{{background:white;border:1px solid #d3dee4;border-radius:12px;padding:clamp(12px,2.5vw,28px);margin-top:16px}}
select{{font:inherit;padding:8px;max-width:100%}}img{{display:block;width:100%;height:auto}}
td,th{{padding:5px 18px 5px 0;text-align:left}}table{{border-collapse:collapse}}tr{{border-bottom:1px solid #dae2e6}}
aside{{color:#405665;margin:16px 0}}</style><main><h1>MelSpace 채널 평가</h1>
<p>선택한 {report['requested']}개 중 {report['scored']}개 평가 · {sum(report['held'].values())}개 보류</p>
<label>센서 채널 <select id="channel">{''.join(options)}</select></label>
<aside>남색 선은 공개 센서값, 노란 띠는 라벨 구간, 붉은 점은 경보, 녹색 점선은 학습 구간에서 고정한 관리한계입니다.
가로축은 test 시작을 0으로 한 시점 인덱스입니다. 보류 채널에는 경보를 매기지 않습니다.</aside>
{''.join(sections)}<p>한 사건에 경보가 한 시점이라도 겹치면 1회 포착합니다.
공개 test 값은 test 극값으로 스케일링됐으며 train도 같은 스케일인지는 확인되지 않았습니다.</p>
</main><script>const pick=document.querySelector('select');const panels=document.querySelectorAll('section');
pick.addEventListener('change',()=>panels.forEach((section,i)=>section.hidden=i!==Number(pick.value)));</script></html>""", encoding="utf-8")
