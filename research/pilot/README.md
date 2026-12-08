# A-1 train 관리도 이식 점검

공개 채널 하나에서 팹가드의 기존 관리도를 호출하고, 병커의 동일 입력 비교와 폴가드의 저장 결과 대조 방식을 작은 합성 사례에 적용했다. Codex가 작성한 독립 점검 스크립트다. 학습자가 작성할 첫 그래프와 멜스페이스 탐지기는 별도 과제로 남아 있다.

두 표는 [최초 실행한 멜스페이스 코드 `1cd18cf`](https://github.com/heechan9/Melspace/blob/1cd18cf2b4e8dc012d713fa40272254ee17fe1d8/research/pilot/replay.py)의 [저장 결과](../../results/pilot/a1-train-and-synthetic.json)에서 가져왔다. 첫 표는 `shape`, `dtype`, `observed_train`을, 둘째 표는 `synthetic_only`를 사용한다. [당시 저장본](https://github.com/heechan9/Melspace/blob/1cd18cf2b4e8dc012d713fa40272254ee17fe1d8/research/pilot/expected.json)과 현재 파일의 집계값은 같다. 현재 JSON에는 실행 시 대조한 두 SHA-256, 팹가드 커밋, 평가 범위를 담은 `metadata`도 포함했다.

## 공개 train 점검

이번 탐색의 예정 채널은 A-1 한 개이며 1/1개를 실행했다. 기준 구간이 상수여서 경보율을 계산한 채널은 0개, 계산 불가는 1개다. 나머지 채널은 처음부터 이번 탐색 범위 밖이다. 전체 데이터에 대한 정식 평가 채널 수는 아직 확정하지 않았다.

PR #7에서 연습용으로 정한 A-1의 첫 열을 사용했다. 첫 절반으로 기준을 계산하고 한 시점을 비운 다음 나머지 train을 확인하는 순서를 센서값 열람 전에 정했다. 이 분할은 이번 탐색에만 쓴다. 공개 test 값은 test 자체의 최솟값·최댓값을 이용해 스케일링돼 있다. train에도 같은 스케일이 적용됐는지는 확인되지 않아 train 기준을 test에 그대로 적용할 수 있는지는 미확인이다. [데이터 출처와 전처리](../../docs/DATA.md) 원자료 test 배열과 test 성능은 열람·산출하지 않았다.

| 항목 | 결과 |
|---|---|
| train 형태와 자료형 | 2,880행 × 25열, float64 |
| 기준 / 간격 / 이후 | 1,440 / 1 / 1,439 시점 |
| 기준 구간 첫 열의 유한 고유값 수 | 1 |
| 관리도 적용 | 기준 구간 이동범위가 0이라 관리한계를 계산할 수 없음 |
| 이후 경보 수와 경보율 | 산출 불가 |

## 고정 합성 입력 검산

합성 기록의 시점 인덱스는 0부터 99까지다. 인덱스 50(51번째 관측 위치)은 결측이다. 두 사건의 인덱스 범위는 20–21과 70–71이며 양 끝을 포함한다. 관리도 입력에는 라벨 밖 인덱스 91에도 큰 값이 있다. 표의 점검량은 표시한 시점 수다. 마지막 열은 경보가 차지한 시점 수를 세므로 구간 단위 오경보 건수와 구분한다.

표시한 시점이 라벨 구간 안에 하나라도 있으면 그 사건을 한 번 포착한 것으로 센다. 같은 사건의 두 점을 표시해도 포착은 한 건이다. 긴 경보 하나가 두 사건에 걸치면 양쪽 모두 세는 방식이며, telemanom 원 코드의 첫 사건 매칭 방식과 차이가 있다. [평가 규칙](../../docs/EVALUATION.md)

| 방식 | 표시 시점 | 포착 사건 / 2 | 라벨 밖 표시 시점 |
|---|---:|---:|---:|
| 경보 없음 | 0 | 0 | 0 |
| 관측값 전부 표시 | 99 | 2 | 95 |
| 팹가드 개별값 관리도 | 5 | 2 | 1 |
| 관측 순서상 첫 5개 표시 | 5 | 0 | 5 |

5개 비교는 계산 단위와 인덱스 정렬을 확인하기 위한 예제다. 우주 센서 포착률, 작업시간 절감 또는 새 방법의 성능을 추정하지 않는다.

## 재실행

Bash에서 `python3`으로 실행되는 환경에 NumPy가 설치돼 있어야 한다. 두 입력은 저장소 밖에 둔다.

1. [팹가드 고정 소스](https://github.com/heechan9/fabguard-ai/blob/51c6add4ef65aa224b7e49b383e30de646666af9/src/fabguard/spc.py)의 Raw 파일을 `spc.py`로 저장한다.
2. [공개 데이터](https://www.kaggle.com/datasets/patrickfleith/nasa-anomaly-detection-dataset-smap-msl) ZIP에서 `data/data/train/A-1.npy` 하나를 꺼낸다. 두 파일은 실행 중 이 점검에서 기록한 SHA-256과 대조한다.
3. 저장소 루트의 Bash에서 다음을 실행한다. 종료 코드 0과 빈 출력은 재실행 결과가 저장본과 일치한다는 뜻이다.

```bash
set -o pipefail
python3 research/pilot/replay.py /path/to/spc.py /path/to/train/A-1.npy |
  diff -u results/pilot/a1-train-and-synthetic.json -
```
