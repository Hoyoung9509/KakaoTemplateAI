# 개발자 모니터링 시스템

템플릿 생성 및 검증 요청을 실시간으로 추적하고 모니터링하는 종합 시스템입니다.

## 📋 주요 기능

### 🚀 실시간 요청 추적
- 모든 템플릿 생성/검증 요청을 실시간으로 추적
- 요청 시작부터 완료까지 전체 라이프사이클 모니터링
- 사용자 정보, 원본 메시지, 처리 상태 실시간 확인

### 🔍 검증 단계별 상세 모니터링
- **1차 제약 검증**: 기본 규칙 및 형식 검사 과정 추적
- **2차 의미적 검증**: RAG 기반 정책 검증 과정 추적
- **최종 검증**: 통합 검증 및 승인 과정 추적
- 각 단계별 처리 시간, 성공/실패, 오류 세부사항 기록

### 📊 실시간 대시보드
- 활성 요청 현황 실시간 표시
- 성능 메트릭 (성공률, 평균 응답시간)
- 검증 단계별 통계 및 성공률
- 최근 완료 요청 히스토리

### ❌ 오류 분석 및 추적
- 검증 실패 사례 분석
- 반려된 변수 및 오류 세부사항
- 실패 패턴 분석

## 🏗️ 시스템 아키텍처

```
Frontend (Vue.js)
    ↓ HTTP
Backend (Spring Boot)
    ↓ HTTP
AI Server (FastAPI)
    ↓
모니터링 시스템
    ├── RequestTrackingMiddleware (요청 추적)
    ├── ValidationLogger (검증 로깅)
    ├── MonitoringService (데이터 관리)
    └── MonitoringRoutes (API 엔드포인트)
```

## 🚀 설치 및 설정

### 1. AI 서버에 모니터링 시스템 활성화

```python
# main.py
from monitoring.request_tracking_middleware import RequestTrackingMiddleware
from monitoring import monitoring_routes

app = FastAPI(...)

# 미들웨어 추가
app.add_middleware(RequestTrackingMiddleware)

# 라우터 등록
app.include_router(monitoring_routes.router)
```

### 2. 검증 함수에 모니터링 데코레이터 적용

```python
from monitoring.validation_logger import semantic_validation_monitor

@semantic_validation_monitor("AlimtalkValidator")
async def validate_template(request_data):
    # 검증 로직
    return validation_result
```

### 3. 프론트엔드 모니터링 페이지 접근

```
http://localhost:3000/monitoring
```

## 📡 API 엔드포인트

### 대시보드 API
- `GET /monitoring/dashboard` - 대시보드 메인 정보
- `GET /monitoring/statistics` - 통계 정보

### 요청 추적 API
- `GET /monitoring/requests/active` - 활성 요청 목록
- `GET /monitoring/requests/recent` - 최근 완료 요청
- `GET /monitoring/requests/{trace_id}` - 요청 상세 정보

### 검증 분석 API
- `GET /monitoring/validation/stages` - 검증 단계별 요약
- `GET /monitoring/validation/failures` - 검증 실패 분석

### 성능 분석 API
- `GET /monitoring/performance/overview` - 성능 개요
- `GET /monitoring/performance/trends` - 성능 트렌드

## 📊 모니터링 화면 구성

### 1. 메인 대시보드
- **헤더 통계**: 활성 요청 수, 성공률, 평균 응답시간
- **실시간 요청**: 현재 처리 중인 요청들 실시간 표시
- **최근 완료**: 최근 완료된 요청들 히스토리

### 2. 검증 단계 분석
- **1차 제약 검증**: 기본 규칙 검사 통계 및 성공률
- **2차 의미적 검증**: RAG 기반 정책 검증 통계
- **최종 검증**: 통합 검증 결과 분석

### 3. 요청 상세 정보 모달
- **기본 정보**: 사용자, 요청 타입, 처리 시간
- **처리 단계**: 단계별 타임라인 및 상태
- **검증 세부사항**: 각 검증 단계의 입출력 데이터
- **오류 분석**: 실패 시 상세 오류 정보

## 🔍 주요 추적 정보

### 요청 레벨
- **Trace ID**: 고유 추적 식별자
- **사용자 정보**: 이름, 이메일
- **요청 타입**: 템플릿 생성/검증
- **원본 메시지**: 사용자 입력 내용
- **처리 시간**: 시작~완료까지 총 시간
- **상태**: 시작됨/처리중/완료/실패

### 검증 단계 레벨
- **검증 단계**: constraint/semantic/final
- **검증기 이름**: 실행된 검증기 식별
- **처리 시간**: 해당 단계 소요 시간
- **입출력 데이터**: 검증 입력 및 결과 데이터
- **오류 정보**: 실패 시 상세 오류 내용
- **반려 변수**: 검증 실패된 변수 목록

## 🎯 실제 사용 사례

### 개발자 관점
1. **실시간 요청 모니터링**: 현재 어떤 요청들이 처리되고 있는지 실시간 확인
2. **성능 분석**: 평균 응답시간, 처리량, 성공률 추적
3. **오류 디버깅**: 실패한 요청의 상세 정보와 오류 원인 분석
4. **검증 로직 개선**: 어떤 검증 단계에서 주로 실패하는지 패턴 분석

### 운영팀 관점
1. **시스템 상태 모니터링**: 서비스 정상 작동 여부 확인
2. **사용자 지원**: 특정 사용자의 요청 처리 상태 확인
3. **품질 관리**: 검증 성공률 및 서비스 품질 지표 관리

## 🔧 고급 설정

### 자동 새로고침 설정
```javascript
// 모니터링 페이지에서 5초마다 자동 새로고침
const autoRefresh = ref(true)
const refreshInterval = ref(5000)
```

### 메모리 관리
```python
# 완료된 요청 최대 저장 개수 설정
monitoring_service.max_completed_requests = 1000
```

### 추적 경로 설정
```python
# 특정 경로만 추적하도록 설정
middleware = RequestTrackingMiddleware(
    track_paths=[
        "/ai/template/",
        "/alimtalk/validate"
    ]
)
```

## 📈 성능 메트릭

### 주요 지표
- **요청 처리량**: 시간당 처리된 요청 수
- **평균 응답시간**: 요청 시작부터 완료까지 평균 시간
- **성공률**: 전체 요청 대비 성공한 요청 비율
- **검증 단계별 성공률**: 각 검증 단계의 통과율

### 성능 임계값
- **빠른 응답**: < 5초
- **보통 응답**: 5-10초
- **느린 응답**: > 10초

## 🚨 알림 및 경고

### 성능 경고
- 평균 응답시간이 10초를 초과할 경우
- 성공률이 80% 미만일 경우
- 활성 요청이 50개를 초과할 경우

### 오류 경고
- 연속 5회 이상 검증 실패 시
- 특정 검증 단계 성공률이 70% 미만일 때

## 💡 모범 사례

1. **정기적인 모니터링**: 매일 대시보드를 확인하여 시스템 상태 점검
2. **오류 패턴 분석**: 주기적으로 실패 사례를 분석하여 검증 로직 개선
3. **성능 최적화**: 응답시간이 긴 요청들을 분석하여 병목 지점 개선
4. **사용자 지원**: 사용자 문의 시 Trace ID로 요청 상태 확인

## 🔒 보안 고려사항

- 모니터링 페이지는 인증된 사용자만 접근 가능
- 민감한 개인정보는 로그에 기록하지 않음
- 요청 데이터는 일정 기간 후 자동 삭제

## 🛠️ 문제 해결

### 일반적인 문제
1. **모니터링 데이터가 표시되지 않음**: 미들웨어가 제대로 등록되었는지 확인
2. **검증 단계가 추적되지 않음**: 데코레이터가 적용되었는지 확인
3. **성능이 느림**: 메모리 사용량과 저장된 요청 수 확인

### 로그 확인
```bash
# AI 서버 로그 확인
tail -f logs/monitoring.log
```

## 📞 지원

문제가 발생하거나 개선 사항이 있으면 개발팀에 문의하세요.

---

이 모니터링 시스템을 통해 템플릿 서비스의 품질과 성능을 지속적으로 개선할 수 있습니다! 🚀