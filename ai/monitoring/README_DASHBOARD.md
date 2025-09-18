# 검증 파이프라인 모니터링 대시보드

단계별로 쉽게 알아볼 수 있는 실시간 모니터링 대시보드입니다.

## 📊 주요 기능

### 1. 실시간 모니터링
- 검증 파이프라인 5단계 실시간 추적
- WebSocket 기반 실시간 데이터 업데이트
- 성능 메트릭 시각화 (Chart.js)
- 시스템 상태 모니터링

### 2. 단계별 검증 현황
- **사전 검증**: 입력 데이터 유효성 확인
- **제약 검증**: 문법 및 규칙 검증
- **의미적 검증**: RAG 기반 정책 검증
- **AI 분석**: GPT 기반 최종 검증
- **최종 결과**: 종합 판정

### 3. 알림 시스템
- 임계값 기반 자동 알림
- 다양한 심각도 (INFO, WARNING, ERROR, CRITICAL)
- 여러 알림 채널 지원 (콘솔, 이메일, Slack)
- 알림 히스토리 및 해결 추적

### 4. 성능 메트릭
- 평균 처리 시간
- 성공률 추적
- 오류율 분석
- 단계별 병목 지점 식별

## 🚀 빠른 시작

### 1. 의존성 설치

```bash
pip install fastapi uvicorn websockets jinja2
```

### 2. 대시보드 실행

```bash
# 개발 모드 (자동 재로드)
python monitoring/dashboard_integration.py

# 또는 직접 실행
python -m uvicorn monitoring.dashboard_app:app --host 127.0.0.1 --port 8000 --reload
```

### 3. 대시보드 접속

- **메인 대시보드**: http://localhost:8000
- **API 문서**: http://localhost:8000/docs
- **시스템 상태**: http://localhost:8000/api/health

## 📈 대시보드 구성

### 상단 상태 바
```
┌─────────────┬─────────────┬─────────────┬─────────────┐
│  총 검증 수  │   성공률    │ 평균 처리시간 │  시스템 상태  │
│     150     │   98.7%    │   1.2초     │    정상     │
└─────────────┴─────────────┴─────────────┴─────────────┘
```

### 단계별 모니터링
```
┌───────────────────────────────────────────────────────┐
│                📊 단계별 검증 현황                     │
├─────────────┬─────────────┬─────────────┬─────────────┤
│  사전 검증   │  제약 검증   │  의미적 검증  │   AI 분석   │
│    정상     │    정상     │    주의     │    정상     │
│  120건/0.2초 │  120건/0.5초 │ 118건/1.1초  │ 115건/2.1초  │
└─────────────┴─────────────┴─────────────┴─────────────┘
```

### 성능 차트
- **실시간 성능 추이**: 처리 시간 및 성공률 라인 차트
- **오류 현황**: 오류 유형별 도넛 차트

## 🔔 알림 시스템

### 기본 알림 규칙

| 규칙명 | 메트릭 | 임계값 | 심각도 | 지속시간 |
|--------|--------|--------|--------|----------|
| 높은_응답시간 | 평균 처리시간 | > 5초 | WARNING | 60초 |
| 매우_높은_응답시간 | 평균 처리시간 | > 10초 | ERROR | 30초 |
| 낮은_성공률 | 성공률 | < 90% | WARNING | 120초 |
| 매우_낮은_성공률 | 성공률 | < 80% | CRITICAL | 60초 |
| 높은_오류율 | 오류율 | > 10% | ERROR | 60초 |

### 알림 예시
```
🚨 [CRITICAL] 2024-01-15 14:30:25
규칙: 매우_낮은_성공률
메시지: 성공률이 임계값 아래로 떨어졌습니다. 현재: 75.2%, 임계값: 80%
현재값: 75.2, 임계값: 80.0
알림 ID: 매우_낮은_성공률_success_rate_1705298425
```

## 🛠️ 설정 및 커스터마이징

### 1. 커스텀 알림 규칙 추가

```python
from monitoring.alert_system import AlertRule, AlertType, AlertSeverity

custom_rule = AlertRule(
    name="GPT_응답시간_초과",
    alert_type=AlertType.RESPONSE_TIME,
    severity=AlertSeverity.WARNING,
    metric_path="performance.avg_gpt_time",
    threshold=5.0,
    comparison="gt",
    duration_seconds=120,
    cooldown_seconds=300
)

alert_system.add_rule(custom_rule)
```

### 2. 알림 채널 추가

```python
# 이메일 알림
email_channel = EmailAlertChannel(
    smtp_server="smtp.gmail.com",
    port=587,
    username="your_email@gmail.com",
    password="your_password",
    recipients=["admin@company.com"]
)

# Slack 알림
slack_channel = SlackAlertChannel(
    webhook_url="https://hooks.slack.com/services/..."
)

alert_system.add_channel(email_channel)
alert_system.add_channel(slack_channel)
```

### 3. 메트릭 수집 설정

```python
# 메트릭 수집기 설정
metrics_collector = ValidationMetricsCollector(
    max_sessions=1000,          # 최대 세션 수
    cleanup_interval_hours=24,  # 정리 간격
    enable_detailed_logging=True # 상세 로깅
)
```

## 📡 API 엔드포인트

### 대시보드 API
- `GET /` - 메인 대시보드 페이지
- `GET /api/health` - 시스템 상태 확인
- `GET /api/metrics/current` - 현재 메트릭 조회
- `GET /api/metrics/stages` - 단계별 메트릭 조회
- `GET /api/metrics/history` - 메트릭 히스토리 조회
- `WebSocket /ws/metrics` - 실시간 메트릭 스트림

### 알림 API
- `GET /api/alerts/active` - 활성 알림 조회
- `GET /api/alerts/history` - 알림 히스토리 조회
- `GET /api/system/status` - 전체 시스템 상태

### 테스트 API
- `POST /api/test/validate` - 검증 테스트 실행

```bash
# 검증 테스트 예시
curl -X POST "http://localhost:8000/api/test/validate" \
  -H "Content-Type: application/json" \
  -d '{
    "template_text": "안녕하세요 #{customer_name}님",
    "category": "transaction",
    "variables_detected": {"customer_name": "홍길동"}
  }'
```

## 🧪 테스트 및 데모

### 자동 테스트 데이터 생성

대시보드는 개발 모드에서 자동으로 테스트 데이터를 생성합니다:

```python
# 테스트 템플릿 예시
test_templates = [
    {
        "template_text": "안녕하세요 #{customer_name}님, 주문이 완료되었습니다.",
        "category": "transaction",
        "variables_detected": {"customer_name": "홍길동"}
    },
    {
        "template_text": "🎉 특별 할인 이벤트! #{discount_rate}% 할인",
        "category": "marketing",
        "variables_detected": {"discount_rate": "20"}
    }
]
```

### 성능 시뮬레이션
- 정상 처리시간: 0.5-3.0초
- 높은 지연 시뮬레이션: 8.0-15.0초 (10% 확률)
- 성공률: 95%
- GPT 성공률: 90%

## 📊 모니터링 메트릭

### 세션 통계
```json
{
  "total_validations": 150,
  "successful_validations": 148,
  "failed_validations": 2,
  "error_rate": 1.33,
  "avg_session_duration": 125.5,
  "active_sessions": 3
}
```

### 성능 메트릭
```json
{
  "total_validations": 150,
  "avg_total_time": 1.23,
  "min_total_time": 0.45,
  "max_total_time": 15.67,
  "success_rate": 98.67,
  "p95_response_time": 2.45,
  "p99_response_time": 5.23
}
```

### 오류 요약
```json
{
  "constraint_errors": 1,
  "semantic_errors": 0,
  "gpt_errors": 1,
  "system_errors": 0,
  "constraint_error_rate": 0.67,
  "semantic_error_rate": 0.0,
  "gpt_error_rate": 0.67
}
```

## 🔧 트러블슈팅

### 1. WebSocket 연결 실패
```
🔴 연결 끊김
```
- 서버가 실행 중인지 확인
- 방화벽 설정 확인
- 브라우저의 개발자 도구에서 오류 메시지 확인

### 2. 메트릭 데이터가 표시되지 않음
- 검증 파이프라인이 실행되고 있는지 확인
- 메트릭 수집기가 초기화되었는지 확인
- 테스트 데이터 생성이 활성화되어 있는지 확인

### 3. 알림이 작동하지 않음
- 알림 규칙이 활성화되어 있는지 확인
- 임계값 설정이 적절한지 확인
- 알림 채널이 올바르게 설정되었는지 확인

### 4. 높은 메모리 사용량
```python
# 메트릭 정리 간격 단축
metrics_collector.cleanup_interval_hours = 6

# 최대 세션 수 제한
metrics_collector.max_sessions = 500
```

## 🔮 향후 개선 계획

1. **고급 분석**
   - 트렌드 분석 및 예측
   - 이상 탐지 알고리즘
   - 성능 병목 자동 진단

2. **확장성**
   - 다중 인스턴스 지원
   - 데이터베이스 연동
   - 클러스터 모니터링

3. **사용자 경험**
   - 커스텀 대시보드 위젯
   - 알림 규칙 웹 에디터
   - 모바일 친화적 인터페이스

4. **통합**
   - Prometheus/Grafana 연동
   - ELK Stack 연동
   - CI/CD 파이프라인 통합

---

**문의사항이나 개선 제안이 있으시면 이슈를 등록해 주세요! 🚀**