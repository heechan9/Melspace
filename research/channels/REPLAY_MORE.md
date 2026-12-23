# 추가 실험 재현

Python 3.12, NumPy 2.3.5, scikit-learn 1.8.0을 사용했다. 저장소 루트에서 [기존 재현 안내](REVIEW_ALLOCATION.md)를 따라 local-temporal과 local-fixed를 만든다. 아래에서 각 실험이 추가된 브랜치까지 실행할 수 있다. 표준 출력의 JSON을 같은 이름의 results/channels 파일과 비교한다. 새 명령은 원본을 수정하지 않는다.

```sh
python -m pip install numpy==2.3.5 matplotlib==3.10.8 scikit-learn==1.8.0 scipy==1.17.0 joblib==1.5.3 threadpoolctl==3.6.0
T=results/local-temporal/temporal.json
M=results/local-fixed/metrics.json
python research/channels/fusion.py "$T" "$M"
python research/channels/rechecks.py "$T" "$M"
python research/channels/time_budget.py "$T" "$M"
python research/channels/point_models.py "$T" "$M" telemetry.zip
python research/channels/external.py /path/to/NAB
python research/channels/sensitivity.py "$T" "$M"
python -m unittest discover -s research/channels
```

[NAB 고정 버전](https://github.com/numenta/NAB/tree/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140)은 Git 줄바꿈 변환 없이 원래 바이트로 준비한다. 원자료를 이 저장소에 올리지 않는다. 기존 입력은 정규화한 JSON 해시로 대조하며 생성 코드는 LF 기준으로 기록한다. 코드의 신뢰 여부를 해시 하나로 판정할 수 없다.

99건 비교는 두 순환 방식의 완료 건수를 맞춘다. 시간 비교는 공통 상한만 맞추며 완료 건수가 달라진다. 두 비교 모두 50채널 67사건을 분모로 삼는다. 시점 5% 실험은 채널마다 올림하며 사건 안의 선택 시점 하나만 있어도 확인으로 센다. 구간이 길수록 일정 간격 표본에 유리하다. 이 수치를 실시간 경보 성능으로 읽지 않는다.

[사후 분석](../replay/README.md)은 같은 고정 입력에서 채널 제외, 모의 시간 초과 처리, 등간격의 최대 공백을 확인한다. 출력의 두 값은 단일값 순환, 결합 후 순환 순서다. 기존 5개 실험 결과와 구분해 sensitivity.json에 저장한다.
