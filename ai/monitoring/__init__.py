"""
개발자 모니터링 시스템

이 패키지는 템플릿 생성 및 검증 요청을 실시간으로 추적하고 모니터링하는 시스템을 제공합니다.

주요 기능:
- 요청 추적 및 로깅
- 검증 단계별 상세 모니터링
- 실시간 대시보드
- 성능 분석
- 오류 추적

사용법:
1. FastAPI 앱에 RequestTrackingMiddleware 추가
2. monitoring_routes.router를 앱에 등록
3. 검증 함수에 @validation_monitor 데코레이터 적용
"""

from .monitoring_service import monitoring_service, RequestStatus, ValidationStage
from .request_tracking_middleware import RequestTrackingMiddleware, get_trace_id_from_request, log_step
from .validation_logger import (
    ValidationLogger,
    validation_monitor,
    constraint_validation_monitor,
    semantic_validation_monitor,
    final_validation_monitor
)
from .monitoring_routes import router

__all__ = [
    'monitoring_service',
    'RequestStatus',
    'ValidationStage',
    'RequestTrackingMiddleware',
    'get_trace_id_from_request',
    'log_step',
    'ValidationLogger',
    'validation_monitor',
    'constraint_validation_monitor',
    'semantic_validation_monitor',
    'final_validation_monitor',
    'router'
]

__version__ = "1.0.0"