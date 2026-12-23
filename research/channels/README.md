# MelSpace 채널 평가

브라우저에서 채널을 고르면 센서값, 정답 구간, 관리한계, 경보 위치를 같은 축에서 볼 수 있습니다. 평가 가능한 채널에는 사건별 첫 경보 지연이 표시됩니다. 보류 채널에서는 센서 그래프와 보류 이유를 볼 수 있습니다.

[후속 실험에서 세 탐지기와 같은 점검량의 결과를 비교했습니다.](TEMPORAL.md) 아래 실행 방법은 첫 고정 관리도용입니다.

## 실행

이 실험은 Python 3.12.16에서 확인했습니다. 같은 버전의 별도 환경을 권장합니다. [공개 Kaggle 데이터](https://www.kaggle.com/datasets/patrickfleith/nasa-anomaly-detection-dataset-smap-msl)를 ZIP으로 내려받으세요. 이 평가에서 사용한 ZIP에는 루트에 `labeled_anomalies.csv`, 그 아래 `data/data/train`과 `data/data/test`가 있습니다. 아래 명령은 저장소 루트에서 실행합니다.

```sh
python -m pip install -r research/channels/requirements.txt
python research/channels/evaluate.py list telemetry.zip
python research/channels/evaluate.py run telemetry.zip --freeze results/channels/freeze.json --out results/local-channel-report
```

`results/local-channel-report/index.html`을 브라우저로 열면 됩니다. 파일 하나에 모든 그래프가 들어 있어 오프라인에서도 볼 수 있습니다. 두 채널만 확인하려면 마지막 명령에 `--channel A-1 --channel D-16`을 더하고 `--out results/local-subset`처럼 새 출력 폴더를 지정하세요. `metrics.json`에는 경보·라벨 위치와 사건·시점별 지표가, `summary.json`에는 원시 센서값이나 구간 좌표를 제외한 채널별 집계와 입력 해시가 들어갑니다.

동일한 데이터·코드에서 고정 파일을 재생성하려면 `python research/channels/evaluate.py prepare telemetry.zip --freeze local-freeze.json`을 실행하세요. 이 단계에서는 train만 계산에 사용합니다. 평가기는 입력 ZIP, 기준 코드, 규칙, 채널별 학습 결과를 다시 대조합니다. 고정 파일이나 출력 폴더를 새로 만들 때는 비어 있는 이름을 지정하세요.

## 실제 실행

[규칙 b0d7e20](https://github.com/heechan9/Melspace/commit/b0d7e208fa17a08f1996a718ae4d07848c609bc4)에서 범위와 분할을 정했고, test 센서값을 열기 전에 [구현과 계산된 관리한계 2643f3e](https://github.com/heechan9/Melspace/commit/2643f3eff08904c489fec0956085fc655dec7547)를 기록했습니다. 채널 ID는 공개 라벨 CSV의 서로 다른 81개를 전부 포함합니다. train 앞 절반에서 평균과 이웃한 값의 평균 절대 차이로 관리한계를 계산합니다. 다음 한 시점을 건너뛰고 나머지 train은 진단용으로 씁니다. 폭 계수와 채널 보류 규칙은 고정했습니다. [프로토콜](protocol.json) · [학습 고정 파일](../../results/channels/freeze.json) · [실행 결과](../../results/channels/summary.json)

| 채널 | test 시점 | 라벨 이상 시점 | 사건 포착 | 전체 경보 구간 | 오경보 구간 |
|---|---:|---:|---:|---:|---:|
| MSL D-16 | 2,191 | 651 | 0/1 | 0 | 0 |
| SMAP S-1 | 7,331 | 448 | 0/1 | 0 | 0 |

두 채널 모두 test 값 전체가 train에서 정한 상·하한 안에 들어왔습니다. 사건 포착률은 0/2이고 포착 지연과 경보 정밀도는 계산할 수 없습니다. 나머지 79개는 보류했습니다. 61개는 학습 기준 구간 자체에 한계 이탈이 있었고, 17개는 그 구간의 값이 일정했고, P-2는 같은 채널에 서로 다른 라벨 행이 두 개였습니다. 보류 채널은 놓침의 분모에서 제외합니다.

같은 두 채널에서 무경보 대조군은 0/2, 모든 시점 경보 대조군은 2/2를 포착했습니다. 후자는 경보 시점 중 라벨에 속한 비율이 D-16 29.7%, S-1 6.1%입니다. 한 번이라도 겹치면 사건을 포착한 것으로 세므로 사건 수치와 시점 수치를 함께 읽어야 합니다. 지연 단위는 test 시작을 0으로 한 시점 수입니다. 두 구간 끝을 포함하고 결측은 경보를 끊습니다. [지표 정의](../../docs/EVALUATION.md)

공개 test는 test 극값으로 스케일링됐습니다. train이 같은 기준인지 확인되지 않아 이 결과는 공개 배포본을 대상으로 한 오프라인 측정에 한정합니다. [FabGuard 관리도 원본](https://github.com/heechan9/fabguard-ai/blob/51c6add4ef65aa224b7e49b383e30de646666af9/src/fabguard/spc.py)으로 두 채널을 다시 계산해 경보 위치, 포착, 오경보, 지연이 일치함을 확인했습니다. 이번 탐지기·화면·평가 코드는 소유자의 구현 요청에 따라 Codex가 작성했습니다.

### 검토 후 재실행

최초 실행 뒤 ZIP 복사본 하나에서 해시와 배열을 함께 읽도록 입출력을 보완했습니다. Windows 체크아웃에서도 해시 대상 파일의 줄바꿈은 LF로 유지됩니다. 평가 기준과 채널별 학습 결과는 [최초 고정 파일](https://github.com/heechan9/Melspace/blob/2643f3eff08904c489fec0956085fc655dec7547/results/channels/freeze.json)과 동일합니다. 새 고정 파일은 평가기 소스 해시 변경을 반영합니다. 결과에는 화면·공개 집계 생성 코드의 해시인 `reporter_sha256`도 따로 기록합니다.
