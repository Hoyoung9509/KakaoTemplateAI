"""
요청 추적 미들웨어
모든 API 요청을 자동으로 추적하고 모니터링합니다.
"""
import json
import time
from typing import Callable, Dict, Any, Optional
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response as StarletteResponse

from .monitoring_service import monitoring_service, RequestStatus
import logging

logger = logging.getLogger(__name__)

class RequestTrackingMiddleware(BaseHTTPMiddleware):
    """요청 추적 미들웨어"""

    def __init__(self, app, track_paths: list = None):
        super().__init__(app)
        # 추적할 경로들 (기본적으로 템플릿 관련 경로들)
        self.track_paths = track_paths or [
            "/ai/template/",
            "/alimtalk/validate",
            "/api/ai-generation",
            "/api/template/validate"
        ]

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """미들웨어 메인 로직"""

        # 추적 대상인지 확인
        if not self._should_track_request(request):
            return await call_next(request)

        # 요청 정보 추출
        user_info = await self._extract_user_info(request)
        request_data = await self._extract_request_data(request)

        # 요청 추적 시작
        trace_id = monitoring_service.start_request_trace(
            user_id=user_info.get("user_id"),
            user_name=user_info.get("user_name"),
            user_email=user_info.get("user_email"),
            request_type=self._determine_request_type(request),
            original_message=request_data.get("original_message", ""),
            request_data={
                "method": request.method,
                "path": str(request.url.path),
                "query_params": dict(request.query_params),
                "headers": dict(request.headers),
                "body": request_data
            }
        )

        # trace_id를 request state에 저장하여 다른 곳에서 사용할 수 있도록 함
        request.state.trace_id = trace_id

        start_time = time.time()

        try:
            # 처리 상태로 업데이트
            monitoring_service.update_request_status(
                trace_id,
                RequestStatus.PROCESSING,
                f"{request.method} {request.url.path}"
            )

            # 실제 요청 처리
            response = await call_next(request)

            # 응답 데이터 추출
            response_data = await self._extract_response_data(response)

            # 성공 완료 처리
            monitoring_service.complete_request(
                trace_id,
                success=response.status_code < 400,
                response_data={
                    "status_code": response.status_code,
                    "headers": dict(response.headers),
                    "body": response_data
                }
            )

            # 응답 헤더에 trace_id 추가
            response.headers["X-Trace-ID"] = trace_id

            return response

        except Exception as e:
            # 에러 완료 처리
            monitoring_service.complete_request(
                trace_id,
                success=False,
                error_message=str(e)
            )

            logger.error(f"요청 처리 중 오류 발생 - Trace ID: {trace_id}, Error: {str(e)}")
            raise

    def _should_track_request(self, request: Request) -> bool:
        """요청 추적 여부 결정"""
        path = str(request.url.path)

        # 헬스체크, 정적 파일 등은 제외
        if path in ["/health", "/docs", "/openapi.json", "/favicon.ico"]:
            return False

        # 추적 대상 경로인지 확인
        return any(track_path in path for track_path in self.track_paths)

    async def _extract_user_info(self, request: Request) -> Dict[str, Any]:
        """요청에서 사용자 정보 추출"""
        user_info = {}

        try:
            # Authorization 헤더에서 사용자 정보 추출 시도
            if hasattr(request.state, 'current_user'):
                user = request.state.current_user
                user_info = {
                    "user_id": user.get("user_id"),
                    "user_name": user.get("user_name"),
                    "user_email": user.get("email")
                }

            # 요청 본문에서 사용자 정보 추출 시도 (백엔드에서 전달하는 경우)
            if request.method == "POST":
                # 본문을 읽되, 나중에 다시 읽을 수 있도록 저장
                body = await request.body()
                if body:
                    try:
                        body_data = json.loads(body.decode())
                        if "currentUser" in body_data:
                            current_user = body_data["currentUser"]
                            user_info.update({
                                "user_id": current_user.get("accountId"),
                                "user_name": current_user.get("userName"),
                                "user_email": current_user.get("email")
                            })
                    except (json.JSONDecodeError, AttributeError):
                        pass

        except Exception as e:
            logger.warning(f"사용자 정보 추출 실패: {e}")

        return user_info

    async def _extract_request_data(self, request: Request) -> Dict[str, Any]:
        """요청 데이터 추출"""
        request_data = {}

        try:
            if request.method in ["POST", "PUT", "PATCH"]:
                body = await request.body()
                if body:
                    try:
                        body_data = json.loads(body.decode())
                        request_data = body_data

                        # 원본 메시지 추출
                        if "userMessage" in body_data:
                            request_data["original_message"] = body_data["userMessage"]
                        elif "user_text" in body_data:
                            request_data["original_message"] = body_data["user_text"]
                        elif "templateContent" in body_data:
                            request_data["original_message"] = body_data["templateContent"][:100] + "..."

                    except json.JSONDecodeError:
                        request_data = {"raw_body": body.decode()[:500]}

        except Exception as e:
            logger.warning(f"요청 데이터 추출 실패: {e}")

        return request_data

    async def _extract_response_data(self, response: Response) -> Dict[str, Any]:
        """응답 데이터 추출"""
        response_data = {}

        try:
            # 응답 본문을 읽되, 원본은 유지
            if hasattr(response, 'body'):
                body_bytes = response.body
                if body_bytes:
                    try:
                        body_str = body_bytes.decode('utf-8')
                        response_data = json.loads(body_str)
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        response_data = {"raw_body": str(body_bytes)[:500]}

        except Exception as e:
            logger.warning(f"응답 데이터 추출 실패: {e}")

        return response_data

    def _determine_request_type(self, request: Request) -> str:
        """요청 타입 결정"""
        path = str(request.url.path)

        if "/ai-generation" in path or "/template/generate" in path:
            return "template_generation"
        elif "/validate" in path:
            return "template_validation"
        else:
            return "unknown"


class ContextTrackingMixin:
    """모니터링 컨텍스트를 제공하는 믹스인 클래스"""

    @staticmethod
    def get_current_trace_id(request: Request = None) -> Optional[str]:
        """현재 요청의 trace_id 반환"""
        if request and hasattr(request.state, 'trace_id'):
            return request.state.trace_id
        return None

    @staticmethod
    def update_step(trace_id: str, step_name: str, status: RequestStatus = None):
        """현재 단계 업데이트"""
        if trace_id:
            if status:
                monitoring_service.update_request_status(trace_id, status, step_name)
            else:
                monitoring_service.update_request_status(trace_id, RequestStatus.PROCESSING, step_name)


# 요청 컨텍스트 헬퍼 함수들
def get_trace_id_from_request(request: Request) -> Optional[str]:
    """요청에서 trace_id 추출"""
    return getattr(request.state, 'trace_id', None)

def log_step(trace_id: str, step_name: str, details: Dict[str, Any] = None):
    """단계별 로그 기록"""
    if trace_id:
        monitoring_service.update_request_status(
            trace_id,
            RequestStatus.PROCESSING,
            step_name
        )

        if details:
            logger.info(f"📋 단계 진행 - Trace ID: {trace_id}, Step: {step_name}, Details: {details}")