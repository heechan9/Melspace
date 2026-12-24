# 이동평균 경보를 더한 효과는 점검 조건에 따라 달랐다

[고정 계획](https://github.com/heechan9/Melspace/commit/dea893bb5e6617f2c667aa251e3b3ceb3f81f444) · [시험 전 코드와 보정값](https://github.com/heechan9/Melspace/commit/2bf26d9fff6003b8f2e67b67d656ed17de5cb919) · [전체 결과](../../results/channels/aws_review.json) · [전처리 기록](../../results/channels/aws_lock.json)

**예상**은 데이터에 따라 효과가 달라진다는 것이었다. **변경**은 NASA의 경보 점검 순서를 별도 분야인 [NAB realAWSCloudwatch](https://github.com/numenta/NAB/tree/ea702d75cc2258d9d7dd35ca8e5e2539d71f3140)에 적용한 것이다. 기존 외부 실험은 다른 파일에서 관측 시점 5%를 고른 실험이었다.

## 실행 결과

각 칸은 점검한 알림 수와 확인한 사건 수다. 전체 파일의 알림을 한 목록에 합쳤다. 9개 파일의 평가 대상은 11사건이다.

|조건|길이순|순환|순환 + 이동평균|
|---|---|---|---|
|99건씩|99건 / 7개|99건 / 9개|99건 / 9개|
|기존 221건의 20% 올림|45건 / 5개|45건 / 6개|45건 / 8개|
|가상 4,105초|99건 / 7개|100건 / 9개|55건 / 8개|

**배운 점**은 예산을 바꾸면 결론도 달라진다는 것이다. 주 비교인 99건에서는 순환과 결합이 같은 사건을 확인했다. 45건에서 결합은 CPU 24ae8d·77c1ca의 첫 사건을 더 확인했다. 가상 시간에서는 24ae8d의 두 번째를 놓쳤다. 한 건에 30초와 활성 시점당 1초를 가정하고 다음 알림이 남은 한도를 넘으면 멈춘 결과다. 실제 시간, 공식 NAB 점수, 우주선 운용 성능으로 해석할 수 없다.

17개 중 간격 불규칙 5개, 시각 순서 2개, 단일값 보정 실패 1개를 보류했다. 전체 30구간 중 보류 파일 12개 구간, 시험 전 7개 구간, 경계 0개 구간을 제외했다. 평가 파일 중 2개에는 시험 사건이 없었고 1개에는 알림도 없었다. 9개 중 8개에만 이동평균을 추가했다. 전체 후보는 221건에서 301건이 됐다. 결과의 files 항목은 각 파일에서 따로 고른 수치다. 이를 합해도 전체 대기열 결과가 되지 않는다.

학습과 보정에는 각 파일 앞 40%만 썼다. 여기에 이상이 섞일 수 있다. 전체 파일의 결측·시각 품질을 사후 검사했고, 알림 길이는 끝나야 알 수 있다. 따라서 실시간 탐지 검증으로 볼 수 없다. 보류가 많고 표본이 작아 일반화나 우월성을 주장하지 않는다. 기존 규칙은 유지한다.

## 재현

Python과 NumPy 환경에서 위 링크의 NAB 버전을 원래 바이트로 준비한다. 시간·학습 규칙은 [계획](AWS_PLAN.md)에 있다. 아래 명령에서 새 lock 파일을 사용한다. 파일 전체 해시는 입력 일치 확인에만 이용한다.

~~~sh
python research/channels/aws_review.py /path/to/NAB aws-local.lock --freeze
python research/channels/aws_review.py /path/to/NAB aws-local.lock > aws-local.json
cmp aws-local.lock results/channels/aws_lock.json
cmp aws-local.json results/channels/aws_review.json
python -m unittest discover -s research/channels -p test_aws_review.py
~~~
