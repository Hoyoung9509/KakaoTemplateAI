"""
개발자 모니터링 서비스
템플릿 생성 요청의 전체 라이프사이클을 추적하고 모니터링합니다.
"""
import asyncio
import json
import time
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class RequestStatus(Enum):
    """요청 상태"""
    STARTED = "started"
    PROCESSING = "processing"
    VALIDATION_STAGE_1 = "validation_stage_1"
    VALIDATION_STAGE_2 = "validation_stage_2"
    COMPLETED = "completed"
    FAILED = "failed"

class ValidationStage(Enum):
    """검증 단계"""
    CONSTRAINT = "constraint"  # 1차 제약 검증
    SEMANTIC = "semantic"      # 2차 의미적 검증
    FINAL = "final"           # 최종 검증

@dataclass
class RequestTrace:
    """요청 추적 정보"""
    trace_id: str
    user_id: Optional[str]
    user_name: Optional[str]
    user_email: Optional[str]
    request_type: str  # "template_generation" or "template_validation"
    original_message: str
    timestamp: datetime
    status: RequestStatus
    current_step: str

    # 메타데이터
    request_data: Dict[str, Any]
    response_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None

    # 성능 메트릭
    start_time: float = 0.0
    end_time: Optional[float] = None
    duration_ms: Optional[float] = None

    # 처리 단계별 기록
    steps: List[Dict[str, Any]] = None

    def __post_init__(self):
        if self.steps is None:
            self.steps = []
        if self.start_time == 0.0:
            self.start_time = time.time()

@dataclass
class ValidationStepTrace:
    """검증 단계별 추적 정보"""
    step_id: str
    trace_id: str
    stage: ValidationStage
    validator_name: str
    start_time: float
    end_time: Optional[float] = None
    duration_ms: Optional[float] = None
    status: str = "processing"  # processing, success, failed

    # 검증 세부사항
    input_data: Dict[str, Any] = None
    output_data: Optional[Dict[str, Any]] = None
    validation_result: Optional[bool] = None
    error_details: Optional[str] = None
    rejected_variables: List[str] = None
    validation_errors: List[Dict[str, Any]] = None

    def __post_init__(self):
        if self.input_data is None:
            self.input_data = {}
        if self.rejected_variables is None:
            self.rejected_variables = []
        if self.validation_errors is None:
            self.validation_errors = []

class MonitoringService:
    """모니터링 서비스 클래스"""

    def __init__(self):
        self.active_requests: Dict[str, RequestTrace] = {}
        self.completed_requests: List[RequestTrace] = []
        self.validation_steps: Dict[str, List[ValidationStepTrace]] = {}
        self.max_completed_requests = 1000  # 메모리 관리를 위한 제한

    def start_request_trace(self,
                          user_id: Optional[str] = None,
                          user_name: Optional[str] = None,
                          user_email: Optional[str] = None,
                          request_type: str = "template_generation",
                          original_message: str = "",
                          request_data: Dict[str, Any] = None) -> str:
        """새로운 요청 추적 시작"""
        trace_id = str(uuid.uuid4())

        trace = RequestTrace(
            trace_id=trace_id,
            user_id=user_id,
            user_name=user_name,
            user_email=user_email,
            request_type=request_type,
            original_message=original_message,
            timestamp=datetime.now(),
            status=RequestStatus.STARTED,
            current_step="요청 접수",
            request_data=request_data or {},
            start_time=time.time()
        )

        self.active_requests[trace_id] = trace
        self.validation_steps[trace_id] = []

        logger.info(f"🚀 요청 추적 시작 - Trace ID: {trace_id}, User: {user_name}({user_email}), Type: {request_type}")

        return trace_id

    def update_request_status(self, trace_id: str, status: RequestStatus, current_step: str = ""):
        """요청 상태 업데이트"""
        if trace_id not in self.active_requests:
            logger.warning(f"⚠️ 존재하지 않는 trace_id: {trace_id}")
            return

        trace = self.active_requests[trace_id]
        trace.status = status
        if current_step:
            trace.current_step = current_step

        step_info = {
            "timestamp": datetime.now().isoformat(),
            "status": status.value,
            "step": current_step,
            "duration_from_start": (time.time() - trace.start_time) * 1000
        }
        trace.steps.append(step_info)

        logger.info(f"📊 상태 업데이트 - Trace ID: {trace_id}, Status: {status.value}, Step: {current_step}")

    def start_validation_step(self,
                            trace_id: str,
                            stage: ValidationStage,
                            validator_name: str,
                            input_data: Dict[str, Any] = None) -> str:
        """검증 단계 시작"""
        step_id = str(uuid.uuid4())

        validation_step = ValidationStepTrace(
            step_id=step_id,
            trace_id=trace_id,
            stage=stage,
            validator_name=validator_name,
            start_time=time.time(),
            input_data=input_data or {}
        )

        if trace_id not in self.validation_steps:
            self.validation_steps[trace_id] = []

        self.validation_steps[trace_id].append(validation_step)

        # 메인 요청 상태도 업데이트
        status_map = {
            ValidationStage.CONSTRAINT: RequestStatus.VALIDATION_STAGE_1,
            ValidationStage.SEMANTIC: RequestStatus.VALIDATION_STAGE_2,
            ValidationStage.FINAL: RequestStatus.VALIDATION_STAGE_2
        }

        self.update_request_status(
            trace_id,
            status_map.get(stage, RequestStatus.PROCESSING),
            f"{stage.value} 검증 - {validator_name}"
        )

        logger.info(f"🔍 검증 단계 시작 - Trace ID: {trace_id}, Stage: {stage.value}, Validator: {validator_name}")

        return step_id

    def complete_validation_step(self,
                               step_id: str,
                               success: bool,
                               output_data: Dict[str, Any] = None,
                               error_details: str = None,
                               rejected_variables: List[str] = None,
                               validation_errors: List[Dict[str, Any]] = None):
        """검증 단계 완료"""
        step = self._find_validation_step(step_id)
        if not step:
            logger.warning(f"⚠️ 존재하지 않는 step_id: {step_id}")
            return

        step.end_time = time.time()
        step.duration_ms = (step.end_time - step.start_time) * 1000
        step.status = "success" if success else "failed"
        step.validation_result = success
        step.output_data = output_data or {}
        step.error_details = error_details
        step.rejected_variables = rejected_variables or []
        step.validation_errors = validation_errors or []

        status_text = "성공" if success else "실패"
        logger.info(f"✅ 검증 단계 완료 - Step ID: {step_id}, Status: {status_text}, Duration: {step.duration_ms:.2f}ms")

        if not success and rejected_variables:
            logger.info(f"❌ 반려된 변수: {rejected_variables}")

    def complete_request(self,
                        trace_id: str,
                        success: bool,
                        response_data: Dict[str, Any] = None,
                        error_message: str = None):
        """요청 완료"""
        if trace_id not in self.active_requests:
            logger.warning(f"⚠️ 존재하지 않는 trace_id: {trace_id}")
            return

        trace = self.active_requests[trace_id]
        trace.end_time = time.time()
        trace.duration_ms = (trace.end_time - trace.start_time) * 1000
        trace.status = RequestStatus.COMPLETED if success else RequestStatus.FAILED
        trace.response_data = response_data
        trace.error_message = error_message
        trace.current_step = "완료" if success else "실패"

        # 완료 단계 추가
        step_info = {
            "timestamp": datetime.now().isoformat(),
            "status": trace.status.value,
            "step": trace.current_step,
            "duration_from_start": trace.duration_ms
        }
        trace.steps.append(step_info)

        # 완료된 요청으로 이동
        self.completed_requests.append(trace)
        del self.active_requests[trace_id]

        # 메모리 관리
        if len(self.completed_requests) > self.max_completed_requests:
            self.completed_requests = self.completed_requests[-self.max_completed_requests:]

        status_text = "성공" if success else "실패"
        logger.info(f"🏁 요청 완료 - Trace ID: {trace_id}, Status: {status_text}, Duration: {trace.duration_ms:.2f}ms")

    def get_request_detail(self, trace_id: str) -> Optional[Dict[str, Any]]:
        """특정 요청의 상세 정보 조회"""
        # 활성 요청에서 찾기
        if trace_id in self.active_requests:
            trace = self.active_requests[trace_id]
        else:
            # 완료된 요청에서 찾기
            trace = next((t for t in self.completed_requests if t.trace_id == trace_id), None)

        if not trace:
            return None

        # 검증 단계 정보 추가
        validation_steps = self.validation_steps.get(trace_id, [])

        return {
            "trace": asdict(trace),
            "validation_steps": [asdict(step) for step in validation_steps]
        }

    def get_active_requests(self) -> List[Dict[str, Any]]:
        """현재 활성 요청 목록"""
        return [asdict(trace) for trace in self.active_requests.values()]

    def get_recent_requests(self, limit: int = 50) -> List[Dict[str, Any]]:
        """최근 완료된 요청 목록"""
        recent = sorted(self.completed_requests, key=lambda x: x.timestamp, reverse=True)[:limit]
        return [asdict(trace) for trace in recent]

    def get_statistics(self) -> Dict[str, Any]:
        """통계 정보"""
        total_requests = len(self.active_requests) + len(self.completed_requests)

        if not self.completed_requests:
            return {
                "total_requests": total_requests,
                "active_requests": len(self.active_requests),
                "completed_requests": 0,
                "success_rate": 0,
                "average_duration_ms": 0,
                "validation_statistics": {}
            }

        completed = self.completed_requests
        successful = [r for r in completed if r.status == RequestStatus.COMPLETED]

        # 평균 처리 시간 계산
        durations = [r.duration_ms for r in completed if r.duration_ms is not None]
        avg_duration = sum(durations) / len(durations) if durations else 0

        # 검증 통계
        validation_stats = self._calculate_validation_statistics()

        return {
            "total_requests": total_requests,
            "active_requests": len(self.active_requests),
            "completed_requests": len(completed),
            "success_rate": len(successful) / len(completed) * 100 if completed else 0,
            "average_duration_ms": avg_duration,
            "validation_statistics": validation_stats
        }

    def _find_validation_step(self, step_id: str) -> Optional[ValidationStepTrace]:
        """검증 단계 찾기"""
        for steps in self.validation_steps.values():
            for step in steps:
                if step.step_id == step_id:
                    return step
        return None

    def _calculate_validation_statistics(self) -> Dict[str, Any]:
        """검증 통계 계산"""
        all_steps = []
        for steps in self.validation_steps.values():
            all_steps.extend(steps)

        if not all_steps:
            return {}

        # 단계별 통계
        stage_stats = {}
        for stage in ValidationStage:
            stage_steps = [s for s in all_steps if s.stage == stage]
            if stage_steps:
                successful = [s for s in stage_steps if s.status == "success"]
                durations = [s.duration_ms for s in stage_steps if s.duration_ms is not None]

                stage_stats[stage.value] = {
                    "total_count": len(stage_steps),
                    "success_count": len(successful),
                    "success_rate": len(successful) / len(stage_steps) * 100,
                    "average_duration_ms": sum(durations) / len(durations) if durations else 0
                }

        return stage_stats

# 전역 모니터링 서비스 인스턴스
monitoring_service = MonitoringService()