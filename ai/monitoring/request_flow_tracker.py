"""
요청 흐름 추적기
- 요청이 시스템 어디로 가는지 추적
- 각 서비스 간 데이터 흐름 기록
- API 호출 및 응답 상세 로깅
- 전체 요청 경로 시각화를 위한 데이터 수집
"""
import json
import time
import uuid
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum
import logging
from enhanced_step_logger import enhanced_step_logger, ProcessingStage

logger = logging.getLogger("request_flow_tracker")


class ServiceType(Enum):
    """서비스 타입"""
    FRONTEND = "frontend"
    BACKEND_API = "backend_api"
    AI_SERVICE = "ai_service"
    VALIDATION_SERVICE = "validation_service"
    DATABASE = "database"
    EXTERNAL_API = "external_api"
    CHROMADB = "chromadb"


class FlowDirection(Enum):
    """흐름 방향"""
    INCOMING = "incoming"
    OUTGOING = "outgoing"
    INTERNAL = "internal"


@dataclass
class ServiceCall:
    """서비스 호출 정보"""
    call_id: str
    request_id: str
    timestamp: float
    direction: FlowDirection
    source_service: ServiceType
    target_service: ServiceType

    # 호출 정보
    method: str  # GET, POST, etc.
    endpoint: str
    headers: Dict[str, str]

    # 데이터
    request_data: Dict[str, Any]
    response_data: Optional[Dict[str, Any]] = None

    # 메타데이터
    status_code: Optional[int] = None
    duration: Optional[float] = None
    error_message: Optional[str] = None

    # 추가 정보
    user_id: Optional[str] = None
    session_id: Optional[str] = None


@dataclass
class RequestFlow:
    """요청 흐름 전체 정보"""
    request_id: str
    user_id: Optional[str]
    original_request: Dict[str, Any]
    start_time: float
    end_time: Optional[float] = None

    # 서비스 호출들
    service_calls: List[ServiceCall] = None

    # 경로 정보
    request_path: List[str] = None  # 거쳐간 서비스들
    current_service: Optional[ServiceType] = None

    # 결과
    final_response: Optional[Dict[str, Any]] = None
    overall_status: str = "processing"

    def __post_init__(self):
        if self.service_calls is None:
            self.service_calls = []
        if self.request_path is None:
            self.request_path = []


class RequestFlowTracker:
    """요청 흐름 추적기"""

    def __init__(self):
        self.active_flows: Dict[str, RequestFlow] = {}
        self.completed_flows: List[RequestFlow] = []
        self.max_completed_flows = 1000

    def start_request_flow(self,
                          user_id: Optional[str] = None,
                          original_request: Dict[str, Any] = None,
                          entry_point: ServiceType = ServiceType.FRONTEND) -> str:
        """요청 흐름 추적 시작"""

        request_id = str(uuid.uuid4())

        flow = RequestFlow(
            request_id=request_id,
            user_id=user_id,
            original_request=original_request or {},
            start_time=time.time(),
            current_service=entry_point
        )

        flow.request_path.append(entry_point.value)
        self.active_flows[request_id] = flow

        # 강화된 로거와 연동
        enhanced_step_logger.start_request_processing(
            request_id=request_id,
            user_id=user_id,
            user_input=original_request.get('user_input', '') if original_request else '',
            request_type=original_request.get('request_type', 'unknown') if original_request else 'unknown',
            metadata={'entry_point': entry_point.value}
        )

        logger.info("="*120)
        logger.info(f"[FLOW START] 새로운 요청 흐름 추적 시작")
        logger.info(f"[REQUEST ID] {request_id}")
        logger.info(f"[USER ID] {user_id}")
        logger.info(f"[ENTRY POINT] {entry_point.value}")
        logger.info(f"[TIMESTAMP] {datetime.fromtimestamp(flow.start_time).isoformat()}")

        if original_request:
            logger.info("[ORIGINAL REQUEST]")
            self._log_data_safely(original_request)

        logger.info("="*120)

        return request_id

    def track_service_call(self,
                          request_id: str,
                          direction: FlowDirection,
                          source_service: ServiceType,
                          target_service: ServiceType,
                          method: str,
                          endpoint: str,
                          request_data: Dict[str, Any] = None,
                          headers: Dict[str, str] = None,
                          user_id: Optional[str] = None) -> str:
        """서비스 호출 추적"""

        if request_id not in self.active_flows:
            logger.error(f"[ERROR] 활성 흐름을 찾을 수 없음: {request_id}")
            return ""

        call_id = f"{request_id}_{len(self.active_flows[request_id].service_calls)}"

        service_call = ServiceCall(
            call_id=call_id,
            request_id=request_id,
            timestamp=time.time(),
            direction=direction,
            source_service=source_service,
            target_service=target_service,
            method=method,
            endpoint=endpoint,
            headers=headers or {},
            request_data=request_data or {},
            user_id=user_id
        )

        flow = self.active_flows[request_id]
        flow.service_calls.append(service_call)

        # 현재 서비스 업데이트
        if direction == FlowDirection.OUTGOING:
            flow.current_service = target_service
            if target_service.value not in flow.request_path:
                flow.request_path.append(target_service.value)

        logger.info(f"\n[SERVICE CALL] {direction.value.upper()} 서비스 호출")
        logger.info(f"[CALL ID] {call_id}")
        logger.info(f"[REQUEST ID] {request_id}")
        logger.info(f"[FLOW] {source_service.value} → {target_service.value}")
        logger.info(f"[METHOD] {method}")
        logger.info(f"[ENDPOINT] {endpoint}")
        logger.info(f"[TIMESTAMP] {datetime.fromtimestamp(service_call.timestamp).isoformat()}")

        if headers:
            logger.info("[HEADERS]")
            for key, value in headers.items():
                # 민감한 정보 마스킹
                if key.lower() in ['authorization', 'cookie', 'x-api-key']:
                    value = '***MASKED***'
                logger.info(f"   {key}: {value}")

        if request_data:
            logger.info("[REQUEST DATA]")
            self._log_data_safely(request_data)

        # 요청 경로 표시
        logger.info(f"[REQUEST PATH] {' → '.join(flow.request_path)}")

        return call_id

    def complete_service_call(self,
                             call_id: str,
                             response_data: Dict[str, Any] = None,
                             status_code: int = None,
                             error_message: str = None):
        """서비스 호출 완료"""

        service_call = self._find_service_call(call_id)
        if not service_call:
            logger.error(f"[ERROR] 서비스 호출을 찾을 수 없음: {call_id}")
            return

        service_call.response_data = response_data
        service_call.status_code = status_code
        service_call.error_message = error_message
        service_call.duration = time.time() - service_call.timestamp

        status_text = f"[{status_code}]" if status_code else "[UNKNOWN]"
        if error_message:
            status_text += " [ERROR]"

        logger.info(f"\n[SERVICE CALL COMPLETE] {service_call.source_service.value} → {service_call.target_service.value}")
        logger.info(f"[CALL ID] {call_id}")
        logger.info(f"[STATUS] {status_text}")
        logger.info(f"[DURATION] {service_call.duration:.3f}초")

        if error_message:
            logger.error(f"[ERROR MESSAGE] {error_message}")

        if response_data:
            logger.info("[RESPONSE DATA]")
            self._log_data_safely(response_data)

    def track_data_transformation(self,
                                 request_id: str,
                                 transformation_type: str,
                                 input_data: Dict[str, Any],
                                 output_data: Dict[str, Any],
                                 service: ServiceType,
                                 details: Dict[str, Any] = None):
        """데이터 변환 추적"""

        logger.info(f"\n[DATA TRANSFORMATION] {service.value}에서 데이터 변환")
        logger.info(f"[REQUEST ID] {request_id}")
        logger.info(f"[TRANSFORMATION] {transformation_type}")

        logger.info("[INPUT DATA]")
        self._log_data_safely(input_data, max_lines=20)

        logger.info("[OUTPUT DATA]")
        self._log_data_safely(output_data, max_lines=20)

        if details:
            logger.info("[TRANSFORMATION DETAILS]")
            self._log_data_safely(details)

        # 변환 통계
        input_size = len(json.dumps(input_data)) if input_data else 0
        output_size = len(json.dumps(output_data)) if output_data else 0

        logger.info(f"[TRANSFORMATION STATS] 입력크기: {input_size}bytes, 출력크기: {output_size}bytes")

    def track_validation_flow(self,
                             request_id: str,
                             validation_stage: str,
                             input_template: str,
                             validation_rules: List[str],
                             validation_results: Dict[str, Any],
                             rejected_variables: List[str] = None,
                             failure_reasons: List[str] = None):
        """검증 흐름 추적"""

        logger.info(f"\n[VALIDATION FLOW] {validation_stage} 검증 흐름")
        logger.info(f"[REQUEST ID] {request_id}")
        logger.info(f"[STAGE] {validation_stage}")

        logger.info("[INPUT TEMPLATE]")
        logger.info(f"   {input_template}")

        logger.info(f"[VALIDATION RULES] {len(validation_rules)}개 규칙 적용")
        for i, rule in enumerate(validation_rules, 1):
            logger.info(f"   {i}. {rule}")

        logger.info("[VALIDATION RESULTS]")
        self._log_data_safely(validation_results)

        if rejected_variables:
            logger.error(f"[REJECTED VARIABLES] {len(rejected_variables)}개 변수 반려")
            for var in rejected_variables:
                logger.error(f"   - {var}")

        if failure_reasons:
            logger.error(f"[FAILURE REASONS] {len(failure_reasons)}개 실패 사유")
            for reason in failure_reasons:
                logger.error(f"   - {reason}")

    def track_ai_generation_flow(self,
                                request_id: str,
                                user_input: str,
                                generated_template: str,
                                model_info: Dict[str, Any],
                                generation_params: Dict[str, Any],
                                tokens_used: Dict[str, int]):
        """AI 생성 흐름 추적"""

        logger.info(f"\n[AI GENERATION FLOW] AI 템플릿 생성 흐름")
        logger.info(f"[REQUEST ID] {request_id}")

        logger.info("[USER INPUT]")
        logger.info(f"   {user_input}")

        logger.info("[GENERATED TEMPLATE]")
        logger.info(f"   {generated_template}")

        logger.info("[MODEL INFO]")
        self._log_data_safely(model_info)

        logger.info("[GENERATION PARAMS]")
        self._log_data_safely(generation_params)

        logger.info("[TOKEN USAGE]")
        logger.info(f"   입력 토큰: {tokens_used.get('prompt', 0)}")
        logger.info(f"   출력 토큰: {tokens_used.get('completion', 0)}")
        logger.info(f"   총 토큰: {tokens_used.get('total', 0)}")

        # 생성 효율성 분석
        if tokens_used.get('total', 0) > 0:
            input_ratio = tokens_used.get('prompt', 0) / tokens_used.get('total', 1) * 100
            output_ratio = tokens_used.get('completion', 0) / tokens_used.get('total', 1) * 100
            logger.info(f"[EFFICIENCY] 입력비율: {input_ratio:.1f}%, 출력비율: {output_ratio:.1f}%")

    def complete_request_flow(self,
                             request_id: str,
                             final_response: Dict[str, Any] = None,
                             overall_status: str = "completed"):
        """요청 흐름 완료"""

        if request_id not in self.active_flows:
            logger.error(f"[ERROR] 활성 흐름을 찾을 수 없음: {request_id}")
            return

        flow = self.active_flows[request_id]
        flow.end_time = time.time()
        flow.final_response = final_response
        flow.overall_status = overall_status

        total_duration = flow.end_time - flow.start_time

        # 완료된 흐름으로 이동
        self.completed_flows.append(flow)
        del self.active_flows[request_id]

        # 메모리 관리
        if len(self.completed_flows) > self.max_completed_flows:
            self.completed_flows = self.completed_flows[-self.max_completed_flows:]

        # 강화된 로거 완료
        enhanced_step_logger.complete_request_processing(
            request_id=request_id,
            final_result=final_response or {},
            overall_status=overall_status
        )

        # 흐름 완료 로깅
        logger.info("\n" + "="*120)
        logger.info(f"[FLOW COMPLETE] 요청 흐름 완료")
        logger.info(f"[REQUEST ID] {request_id}")
        logger.info(f"[OVERALL STATUS] {overall_status}")
        logger.info(f"[TOTAL DURATION] {total_duration:.3f}초")
        logger.info(f"[SERVICES INVOLVED] {len(set(flow.request_path))}개 서비스")
        logger.info(f"[TOTAL SERVICE CALLS] {len(flow.service_calls)}개 호출")

        # 서비스별 통계
        service_stats = {}
        for call in flow.service_calls:
            service = call.target_service.value
            if service not in service_stats:
                service_stats[service] = {'calls': 0, 'total_time': 0}
            service_stats[service]['calls'] += 1
            if call.duration:
                service_stats[service]['total_time'] += call.duration

        logger.info("[SERVICE STATISTICS]")
        for service, stats in service_stats.items():
            avg_time = stats['total_time'] / max(stats['calls'], 1) if stats['calls'] > 0 and stats['total_time'] > 0 else 0
            logger.info(f"   {service}: {stats['calls']}회 호출, 평균 {avg_time:.3f}초")

        # 전체 경로 표시
        logger.info(f"[COMPLETE PATH] {' → '.join(flow.request_path)}")

        if final_response:
            logger.info("[FINAL RESPONSE]")
            self._log_data_safely(final_response)

        # 성능 분석
        self._analyze_flow_performance(flow)

        logger.info("="*120)

    def get_flow_summary(self, request_id: str) -> Optional[Dict[str, Any]]:
        """흐름 요약 정보 반환"""

        # 활성 흐름에서 찾기
        if request_id in self.active_flows:
            flow = self.active_flows[request_id]
        else:
            # 완료된 흐름에서 찾기
            flow = next((f for f in self.completed_flows if f.request_id == request_id), None)

        if not flow:
            return None

        return {
            'request_id': flow.request_id,
            'user_id': flow.user_id,
            'status': flow.overall_status,
            'start_time': flow.start_time,
            'end_time': flow.end_time,
            'duration': (flow.end_time - flow.start_time) if flow.end_time else None,
            'request_path': flow.request_path,
            'service_calls': len(flow.service_calls),
            'current_service': flow.current_service.value if flow.current_service else None
        }

    def _find_service_call(self, call_id: str) -> Optional[ServiceCall]:
        """서비스 호출 찾기"""
        for flow in self.active_flows.values():
            for call in flow.service_calls:
                if call.call_id == call_id:
                    return call
        return None

    def _log_data_safely(self, data: Any, max_lines: int = 50):
        """안전하게 데이터 로깅"""
        try:
            if isinstance(data, (dict, list)):
                # 민감한 정보 마스킹
                masked_data = self._mask_sensitive_data(data)
                json_str = json.dumps(masked_data, ensure_ascii=False, indent=2)
                lines = json_str.split('\n')

                if len(lines) > max_lines:
                    lines = lines[:max_lines] + ['   ... (truncated)']

                for line in lines:
                    logger.info(line)
            else:
                logger.info(f"   {data}")
        except Exception as e:
            logger.error(f"   데이터 로깅 실패: {e}")

    def _mask_sensitive_data(self, data: Any) -> Any:
        """민감한 데이터 마스킹"""
        if isinstance(data, dict):
            masked = {}
            for key, value in data.items():
                if key.lower() in ['password', 'token', 'secret', 'key', 'authorization']:
                    masked[key] = '***MASKED***'
                elif isinstance(value, (dict, list)):
                    masked[key] = self._mask_sensitive_data(value)
                else:
                    masked[key] = value
            return masked
        elif isinstance(data, list):
            return [self._mask_sensitive_data(item) for item in data]
        else:
            return data

    def _analyze_flow_performance(self, flow: RequestFlow):
        """흐름 성능 분석"""
        logger.info("[PERFORMANCE ANALYSIS]")

        if not flow.service_calls:
            logger.info("   서비스 호출이 없습니다.")
            return

        # 가장 느린 호출 찾기
        slowest_call = max(flow.service_calls, key=lambda x: x.duration or 0)
        if slowest_call.duration:
            logger.info(f"   가장 느린 호출: {slowest_call.source_service.value} → {slowest_call.target_service.value} ({slowest_call.duration:.3f}초)")

        # 호출 빈도 분석
        call_frequency = {}
        for call in flow.service_calls:
            key = f"{call.source_service.value} → {call.target_service.value}"
            call_frequency[key] = call_frequency.get(key, 0) + 1

        if call_frequency:
            most_frequent = max(call_frequency.items(), key=lambda x: x[1])
            logger.info(f"   가장 빈번한 호출: {most_frequent[0]} ({most_frequent[1]}회)")
        else:
            logger.info("   호출 빈도 데이터가 없습니다.")

        # 오류 분석
        error_calls = [call for call in flow.service_calls if call.error_message]
        if error_calls:
            logger.info(f"   오류 발생 호출: {len(error_calls)}개")
            for call in error_calls:
                logger.info(f"      {call.source_service.value} → {call.target_service.value}: {call.error_message}")


# 전역 인스턴스
request_flow_tracker = RequestFlowTracker()