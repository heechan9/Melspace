# 알림의 20%만 다시 본다면

단일값 50채널에서 점검 대상이 A-5에 32건, P-1에 16건 몰렸습니다. 채널별로 한 건씩 돌아가며 고르면 두 채널에서 각각 7건을 점검하게 됩니다. 점검한 채널은 19개에서 24개로 늘고, 이상 구간 안에서 시작한 알림은 30건에서 44건으로 늘었습니다. 같은 사건의 반복 알림을 한 번만 세면 **17개 사건에서 22개 사건으로 늘었습니다.**

[비교 전 고정한 계획](https://github.com/heechan9/Melspace/commit/8c8ca559facb237357ea09feb6137f0d1491b5d6) · [최초 실행 1836091](https://github.com/heechan9/Melspace/commit/183609186f84393f9c5d0fcfc5622a730ae8e580) · [현재 평가 코드](review_allocation.py) · [결과와 채널별 점검량](../../results/channels/review_allocation.json) · [기존 알림 생성 방식](NOTIFICATIONS.md)

## 분모와 판정

| 집단 | 전체 알림 | 점검 건수 | 전체 사건 | 새 알림이 있었던 사건 | 지속 길이순 | 채널별 순환 | 추가 / 빠짐 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 단일값 50채널 | 491 | 99 | 67 | 24 | 17 | 22 | 5 / 0 |
| 세 탐지기 공통 7채널 | 243 | 49 | 9 | 5 | 4 | 4 | 0 / 0 |
| 공통에서 P-10·P-14 제외 | 231 | 47 | 7 | 5 | 4 | 4 | 0 / 0 |

단일값 집단에서 전체 사건 기준 17/67 → 22/67입니다. 새 알림이 있었던 사건만 분모로 잡으면 17/24 → 22/24입니다. 알림이 한 번도 새로 시작되지 않은 43개 사건은 두 목록 모두 선택할 수 없습니다. 새로 포함된 사건은 F-8#1, G-4#1, P-7#1, T-3#1, T-3#2입니다. #은 원본 CSV에서 해당 채널의 구간이 나열된 순번이며 1부터 셉니다.

전체 81개 중 24개는 [앞선 제외 조건](NOTIFICATIONS.md)을 유지했습니다. 단일값 집단의 50개 채널 중 24개에만 새 알림이 있었습니다. 두 집단과 중복 파일을 제외한 보조 결과는 각각 별도로 읽습니다.

## 어떻게 고르나

1. 공통 집단은 세 탐지기 중 하나 이상, 단일값 집단은 Shewhart의 경보를 씁니다. 같은 채널에서 경보가 꺼진 공백이 3시점 이하이면 한 건으로 묶습니다. 첫 경보는 그대로 남깁니다.
2. 경보가 켜졌던 시점 수를 셉니다. 중복 시점은 한 번, 공백은 0번입니다. 긴 순으로 정렬하고 동점이면 채널 ID 문자순, 같은 채널이면 이른 시작 순으로 고릅니다.
3. 순환 방식은 각 채널의 첫 순위를 모아 위 기준으로 정렬하고, 다음 순위끼리 같은 방식으로 이어 갑니다. 두 방식 모두 같은 후보에서 같은 개수만 고릅니다. 점검 비율을 곱한 뒤 올림합니다.
4. 선택 후에만 라벨을 대조합니다. 알림 시작이 양 끝을 포함한 이상 구간 안에 있어야 그 사건을 확인했다고 셉니다. 한 알림이 두 구간에 속하면 사건은 2건, 적중한 알림은 1건입니다. 같은 사건에 여러 알림이 있어도 사건은 한 번만 셉니다. 사건 집합이 기존 사건을 모두 포함하고 하나 이상 추가해야 해당 조건을 후속 검토 후보로 둡니다.

## 조건을 바꾸면

| 단일값 50채널 | 점검 건수 | 길이순 → 순환 | 추가 / 빠짐 | 빠진 사건 |
|---|---:|---:|---:|---|
| 10% | 50 | 15 → 19 | 5 / 1 | F-4#1 |
| 20% | 99 | 17 → 22 | 5 / 0 | 없음 |
| 30% | 148 | 17 → 23 | 6 / 0 | 없음 |
| 20% 동점 시 최근 우선 | 99 | 17 → 21 | 5 / 1 | P-1#2 |

마지막 행은 실행 뒤 추가한 민감도 분석입니다. P-1#2는 시간순으로 세 번째 구간입니다. 동점 시 채널 ID 순서만 뒤집으면 17 → 22가 유지됩니다. 최근 우선과 ID 역순을 함께 쓰면 17 → 21입니다. 7채널과 5채널은 세 가지 동점 변형에서 모두 4 → 4입니다.

이미 본 시험 기록을 다시 사용했습니다. 길이는 종료 후에 알 수 있어 사후 점검에만 쓸 수 있습니다. 집단 간 시간축을 동기화하지 않았습니다. 99건의 활성 시점 합은 19,055 → 18,930으로 서로 다릅니다. 점검 건수만 맞췄고 실제 소요 시간은 미측정입니다. 기존 시험 구간의 스케일링 한계가 남아 있습니다. 새 자료에서의 탐지 개선이나 운용 채택을 주장하지 않습니다.

## 적용한 비교 원칙

- [FabGuard](https://github.com/heechan9/fabguard-ai/pull/297)의 동일 점검 건수와 그룹별 배분 확인, [Bunkering AI](https://github.com/heechan9/bunkering-ai/pull/164)의 비교 가능 조건을 적용했습니다.
- 별도 데모는 [PaulGuard 검토안](https://github.com/heechan9/AdversarialAI_Security/pull/122)의 기록 중복·범위 검사와 [TriGuard](https://github.com/heechan9/triguard-ai/pull/48)의 보류·재점검 절차를 응용했습니다. 사람이 남긴 연습 이력은 자동 집계에 사용하지 않습니다.

## 재현

이번 비교는 저장해 둔 경보 구간과 라벨만 읽었습니다. 원본 ZIP에서 입력을 다시 만드는 과정은 생략했습니다. 아래 명령은 저장소 루트에서 실행하며 Python 3.11 이상과 [기존 의존성](README.md#실행)이 필요합니다. 출력은 새 경로를 사용합니다.

### 1. 저장된 입력이 없을 때만 두 파일 만들기

[공개 ZIP](README.md#실행)에서 시작하면 evaluate.py가 고정 기준을 재계산하고 temporal.py가 학습 계획과 고정 기준을 재계산합니다. 각각 기존 고정값과 대조합니다. 입력 파일이 이미 있으면 바로 2단계로 갑니다.

```sh
python research/channels/evaluate.py run telemetry.zip --freeze results/channels/freeze.json --out results/local-fixed
python research/channels/temporal.py telemetry.zip --out results/local-temporal
```

### 2. 저장한 JSON 두 개로 점검 순서만 비교하기

이 단계는 재학습하지 않습니다. 입력 자료를 읽기 전에 계획 전체를 정규화해 코드에 고정한 SHA-256과 대조합니다. 기준 커밋, 점검 비율 또는 입력 해시가 바뀌면 중단합니다. 이 검사는 평가 코드가 그대로라는 전제에서 계획 변경을 감지합니다. temporal.json 전체와 채널 ID별 라벨을 정규화한 뒤 [계획 파일](review_plan.json)의 SHA-256과 대조합니다. 첫 평가의 metrics.json에서는 채널 ID와 라벨만 사용합니다. 채널 ID가 중복되거나 대상 집합 또는 검사한 내용이 달라지면 중단합니다. 계획 파일 자체는 [사전 기록한 버전](https://github.com/heechan9/Melspace/commit/8c8ca559facb237357ea09feb6137f0d1491b5d6)을 사용하세요.

```sh
python -m unittest discover -s research/channels
python research/channels/review_allocation.py results/local-temporal/temporal.json results/local-fixed/metrics.json --out results/local-allocation.json
python -c "from pathlib import Path; assert Path('results/local-allocation.json').read_bytes() == Path('results/channels/review_allocation.json').read_bytes()"
```

공개 결과에는 시점별 센서 기록과 개별 알림 좌표를 넣지 않았습니다. 고정 자료에서 같은 채널의 라벨끼리 겹치는 쌍은 없었습니다. 겹침 처리 보완 전후의 결과 파일은 동일합니다.
