"""
강화된 단계별 로깅 시스템
- 요청의 전체 생명주기 추적
- 각 단계별 상세 처리 과정 기록
- 검증 실패 시 구체적인 사유 분석
- 성능 메트릭 및 오류 분석
"""
import json
import time
import traceback
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum
import logging

# 기존 로거 설정
logger = logging.getLogger("enhanced_step_logger")


class ProcessingStage(Enum):
    """처리 단계 정의"""
    REQUEST_RECEIVED = "request_received"
    INPUT_VALIDATION = "input_validation"
    TEMPLATE_PARSING = "template_parsing"
    AI_GENERATION = "ai_generation"
    CONSTRAINT_VALIDATION = "constraint_validation"
    SEMANTIC_VALIDATION = "semantic_validation"
    FINAL_VALIDATION = "final_validation"
    RESPONSE_GENERATION = "response_generation"
    REQUEST_COMPLETED = "request_completed"


class StepStatus(Enum):
    """단계 상태"""
    STARTED = "started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class ProcessingStep:
    """처리 단계 상세 정보"""
    step_id: str
    stage: ProcessingStage
    name: str
    status: StepStatus
    start_time: float
    end_time: Optional[float] = None
    duration: Optional[float] = None

    # 입력/출력 데이터
    input_data: Dict[str, Any] = None
    output_data: Dict[str, Any] = None

    # 처리 세부사항
    processing_details: Dict[str, Any] = None

    # 오류 및 경고
    errors: List[str] = None
    warnings: List[str] = None

    # 성능 메트릭
    memory_usage: Optional[float] = None
    cpu_usage: Optional[float] = None

    def __post_init__(self):
        if self.input_data is None:
            self.input_data = {}
        if self.output_data is None:
            self.output_data = {}
        if self.processing_details is None:
            self.processing_details = {}
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []


@dataclass
class RequestProcessingLog:
    """요청 처리 전체 로그"""
    request_id: str
    user_id: Optional[str]
    user_input: str
    request_type: str
    start_time: float
    end_time: Optional[float] = None
    total_duration: Optional[float] = None

    # 처리 단계들
    steps: List[ProcessingStep] = None

    # 최종 결과
    final_result: Dict[str, Any] = None
    overall_status: str = "processing"

    # 메타데이터
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.steps is None:
            self.steps = []
        if self.metadata is None:
            self.metadata = {}


class EnhancedStepLogger:
    """강화된 단계별 로거"""

    def __init__(self):
        self.active_requests: Dict[str, RequestProcessingLog] = {}
        self.completed_requests: List[RequestProcessingLog] = []
        self.max_completed_requests = 1000

    def start_request_processing(self,
                                request_id: str,
                                user_id: Optional[str],
                                user_input: str,
                                request_type: str = "template_generation",
                                metadata: Dict[str, Any] = None) -> RequestProcessingLog:
        """요청 처리 시작"""

        processing_log = RequestProcessingLog(
            request_id=request_id,
            user_id=user_id,
            user_input=user_input,
            request_type=request_type,
            start_time=time.time(),
            metadata=metadata or {}
        )

        self.active_requests[request_id] = processing_log

        logger.info("="*100)
        logger.info(f"[REQUEST START] 새로운 요청 처리 시작")
        logger.info(f"[REQUEST ID] {request_id}")
        logger.info(f"[USER ID] {user_id}")
        logger.info(f"[REQUEST TYPE] {request_type}")
        logger.info(f"[USER INPUT] {user_input}")
        logger.info(f"[TIMESTAMP] {datetime.fromtimestamp(processing_log.start_time).isoformat()}")
        if metadata:
            logger.info(f"[METADATA] {json.dumps(metadata, ensure_ascii=False, indent=2)}")
        logger.info("="*100)

        return processing_log

    def start_step(self,
                  request_id: str,
                  stage: ProcessingStage,
                  step_name: str,
                  input_data: Dict[str, Any] = None) -> str:
        """단계 시작"""

        if request_id not in self.active_requests:
            logger.error(f"[ERROR] 활성 요청을 찾을 수 없음: {request_id}")
            return ""

        step_id = f"{request_id}_{stage.value}_{int(time.time() * 1000)}"

        step = ProcessingStep(
            step_id=step_id,
            stage=stage,
            name=step_name,
            status=StepStatus.STARTED,
            start_time=time.time(),
            input_data=input_data or {}
        )

        self.active_requests[request_id].steps.append(step)

        logger.info(f"\n[STEP START] ====== {stage.value.upper()} ======")
        logger.info(f"[STEP ID] {step_id}")
        logger.info(f"[REQUEST ID] {request_id}")
        logger.info(f"[STAGE] {stage.value}")
        logger.info(f"[STEP NAME] {step_name}")
        logger.info(f"[START TIME] {datetime.fromtimestamp(step.start_time).isoformat()}")

        if input_data:
            logger.info(f"[INPUT DATA] 입력 데이터:")
            self._log_data_pretty(input_data)

        return step_id

    def log_step_progress(self,
                         step_id: str,
                         progress_type: str,
                         details: Dict[str, Any],
                         message: str = ""):
        """단계 진행 상황 로깅"""

        step = self._find_step(step_id)
        if not step:
            logger.error(f"[ERROR] 단계를 찾을 수 없음: {step_id}")
            return

        step.status = StepStatus.IN_PROGRESS
        step.processing_details[progress_type] = details

        logger.info(f"[STEP PROGRESS] [{step.stage.value}] {progress_type}")
        if message:
            logger.info(f"[MESSAGE] {message}")

        self._log_data_pretty(details)

    def log_validation_check(self,
                           step_id: str,
                           check_name: str,
                           passed: bool,
                           details: Dict[str, Any] = None,
                           reason: str = ""):
        """검증 체크 로깅"""

        step = self._find_step(step_id)
        if not step:
            return

        if 'validation_checks' not in step.processing_details:
            step.processing_details['validation_checks'] = []

        check_result = {
            'check_name': check_name,
            'passed': passed,
            'timestamp': datetime.now().isoformat(),
            'details': details or {},
            'reason': reason
        }

        step.processing_details['validation_checks'].append(check_result)

        status = "[PASS]" if passed else "[FAIL]"
        logger.info(f"[VALIDATION CHECK] {check_name}: {status}")

        if not passed and reason:
            logger.info(f"[FAILURE REASON] {reason}")

        if details:
            self._log_data_pretty(details)

    def log_ai_interaction(self,
                          step_id: str,
                          interaction_type: str,
                          prompt: str = "",
                          response: str = "",
                          tokens_used: Dict[str, int] = None,
                          model_info: Dict[str, Any] = None):
        """AI 상호작용 로깅"""

        step = self._find_step(step_id)
        if not step:
            return

        if 'ai_interactions' not in step.processing_details:
            step.processing_details['ai_interactions'] = []

        interaction = {
            'type': interaction_type,
            'timestamp': datetime.now().isoformat(),
            'prompt_length': len(prompt),
            'response_length': len(response),
            'tokens_used': tokens_used or {},
            'model_info': model_info or {}
        }

        step.processing_details['ai_interactions'].append(interaction)

        logger.info(f"[AI INTERACTION] {interaction_type}")

        if prompt:
            logger.info("[AI PROMPT] ---프롬프트 시작---")
            logger.info(prompt[:2000] + ("..." if len(prompt) > 2000 else ""))
            logger.info("[AI PROMPT] ---프롬프트 끝---")

        if response:
            logger.info("[AI RESPONSE] ---응답 시작---")
            logger.info(response[:2000] + ("..." if len(response) > 2000 else ""))
            logger.info("[AI RESPONSE] ---응답 끝---")

        if tokens_used:
            logger.info(f"[TOKEN USAGE] 입력: {tokens_used.get('prompt', 0)}, 출력: {tokens_used.get('completion', 0)}, 총합: {tokens_used.get('total', 0)}")

    def log_external_api_call(self,
                             step_id: str,
                             api_name: str,
                             url: str,
                             method: str,
                             request_data: Dict[str, Any] = None,
                             response_data: Dict[str, Any] = None,
                             status_code: int = None,
                             duration: float = None):
        """외부 API 호출 로깅"""

        step = self._find_step(step_id)
        if not step:
            return

        if 'api_calls' not in step.processing_details:
            step.processing_details['api_calls'] = []

        api_call = {
            'api_name': api_name,
            'url': url,
            'method': method,
            'timestamp': datetime.now().isoformat(),
            'status_code': status_code,
            'duration': duration,
            'request_size': len(json.dumps(request_data)) if request_data else 0,
            'response_size': len(json.dumps(response_data)) if response_data else 0
        }

        step.processing_details['api_calls'].append(api_call)

        logger.info(f"[EXTERNAL API] {api_name}")
        logger.info(f"[API URL] {method} {url}")

        if status_code:
            logger.info(f"[STATUS CODE] {status_code}")

        if duration:
            logger.info(f"[API DURATION] {duration:.3f}초")

        if request_data:
            logger.info("[API REQUEST]")
            self._log_data_pretty(request_data, max_depth=2)

        if response_data:
            logger.info("[API RESPONSE]")
            self._log_data_pretty(response_data, max_depth=2)

    def log_error(self,
                 step_id: str,
                 error_type: str,
                 error_message: str,
                 exception: Exception = None,
                 context: Dict[str, Any] = None):
        """오류 로깅"""

        step = self._find_step(step_id)
        if not step:
            return

        error_info = {
            'error_type': error_type,
            'error_message': error_message,
            'timestamp': datetime.now().isoformat(),
            'context': context or {}
        }

        if exception:
            error_info['exception_type'] = type(exception).__name__
            error_info['traceback'] = traceback.format_exc()

        step.errors.append(error_message)

        if 'errors' not in step.processing_details:
            step.processing_details['errors'] = []

        step.processing_details['errors'].append(error_info)

        logger.error(f"[STEP ERROR] [{step.stage.value}] {error_type}")
        logger.error(f"[ERROR MESSAGE] {error_message}")

        if exception:
            logger.error(f"[EXCEPTION TYPE] {type(exception).__name__}")
            logger.error(f"[TRACEBACK]\n{traceback.format_exc()}")

        if context:
            logger.error("[ERROR CONTEXT]")
            self._log_data_pretty(context)

    def complete_step(self,
                     step_id: str,
                     status: StepStatus,
                     output_data: Dict[str, Any] = None,
                     summary: str = ""):
        """단계 완료"""

        step = self._find_step(step_id)
        if not step:
            return

        step.end_time = time.time()
        step.duration = step.end_time - step.start_time
        step.status = status
        step.output_data = output_data or {}

        status_text = f"[{status.value.upper()}]"

        logger.info(f"\n[STEP COMPLETE] ====== {step.stage.value.upper()} {status_text} ======")
        logger.info(f"[STEP ID] {step_id}")
        logger.info(f"[DURATION] {step.duration:.3f}초")

        if summary:
            logger.info(f"[SUMMARY] {summary}")

        if step.errors:
            logger.error(f"[STEP ERRORS] {len(step.errors)}개 오류 발생:")
            for error in step.errors:
                logger.error(f"   - {error}")

        if step.warnings:
            logger.warning(f"[STEP WARNINGS] {len(step.warnings)}개 경고:")
            for warning in step.warnings:
                logger.warning(f"   - {warning}")

        if output_data:
            logger.info("[OUTPUT DATA]")
            self._log_data_pretty(output_data)

        # 성능 요약
        self._log_performance_summary(step)

    def complete_request_processing(self,
                                  request_id: str,
                                  final_result: Dict[str, Any],
                                  overall_status: str = "completed"):
        """요청 처리 완료"""

        if request_id not in self.active_requests:
            logger.error(f"[ERROR] 활성 요청을 찾을 수 없음: {request_id}")
            return

        processing_log = self.active_requests[request_id]
        processing_log.end_time = time.time()
        processing_log.total_duration = processing_log.end_time - processing_log.start_time
        processing_log.final_result = final_result
        processing_log.overall_status = overall_status

        # 완료된 요청으로 이동
        self.completed_requests.append(processing_log)
        del self.active_requests[request_id]

        # 메모리 관리
        if len(self.completed_requests) > self.max_completed_requests:
            self.completed_requests = self.completed_requests[-self.max_completed_requests:]

        # 최종 요약 로깅
        logger.info("\n" + "="*100)
        logger.info(f"[REQUEST COMPLETE] 요청 처리 완료")
        logger.info(f"[REQUEST ID] {request_id}")
        logger.info(f"[OVERALL STATUS] {overall_status}")
        logger.info(f"[TOTAL DURATION] {processing_log.total_duration:.3f}초")
        logger.info(f"[TOTAL STEPS] {len(processing_log.steps)}개 단계")

        # 단계별 요약
        logger.info("[STEPS SUMMARY]")
        for i, step in enumerate(processing_log.steps, 1):
            status_text = f"[{step.status.value.upper()}]"
            logger.info(f"   {i}. {step.stage.value} {status_text} ({step.duration:.3f}초)")

            if step.errors:
                logger.info(f"      오류: {len(step.errors)}개")
            if step.warnings:
                logger.info(f"      경고: {len(step.warnings)}개")

        # 최종 결과
        logger.info("[FINAL RESULT]")
        self._log_data_pretty(final_result)

        # 전체 성능 요약
        self._log_overall_performance_summary(processing_log)

        logger.info("="*100)

    def _find_step(self, step_id: str) -> Optional[ProcessingStep]:
        """단계 찾기"""
        for request_log in self.active_requests.values():
            for step in request_log.steps:
                if step.step_id == step_id:
                    return step
        return None

    def _log_data_pretty(self, data: Any, max_depth: int = 3):
        """데이터를 예쁘게 로깅"""
        try:
            if isinstance(data, (dict, list)):
                json_str = json.dumps(data, ensure_ascii=False, indent=2)
                # 너무 깊은 구조는 제한
                lines = json_str.split('\n')
                if len(lines) > 50:
                    lines = lines[:50] + ['   ... (truncated)']
                logger.info('\n'.join(lines))
            else:
                logger.info(f"   {data}")
        except Exception as e:
            logger.info(f"   데이터 로깅 실패: {e}")

    def _log_performance_summary(self, step: ProcessingStep):
        """단계별 성능 요약"""
        logger.info(f"[PERFORMANCE] 단계 성능 요약:")
        logger.info(f"   처리 시간: {step.duration:.3f}초")

        # AI 상호작용 통계
        ai_interactions = step.processing_details.get('ai_interactions', [])
        if ai_interactions:
            total_tokens = sum(interaction.get('tokens_used', {}).get('total', 0) for interaction in ai_interactions)
            logger.info(f"   AI 호출: {len(ai_interactions)}회")
            logger.info(f"   총 토큰 사용: {total_tokens}")

        # API 호출 통계
        api_calls = step.processing_details.get('api_calls', [])
        if api_calls:
            total_api_time = sum(call.get('duration', 0) for call in api_calls)
            logger.info(f"   외부 API 호출: {len(api_calls)}회")
            logger.info(f"   API 총 시간: {total_api_time:.3f}초")

        # 검증 통계
        validation_checks = step.processing_details.get('validation_checks', [])
        if validation_checks:
            passed_checks = sum(1 for check in validation_checks if check.get('passed', False))
            logger.info(f"   검증 체크: {passed_checks}/{len(validation_checks)} 통과")

    def _log_overall_performance_summary(self, processing_log: RequestProcessingLog):
        """전체 성능 요약"""
        logger.info(f"[OVERALL PERFORMANCE] 전체 성능 요약:")

        # 단계별 시간 분석
        stage_times = {}
        for step in processing_log.steps:
            stage = step.stage.value
            if stage not in stage_times:
                stage_times[stage] = 0
            stage_times[stage] += step.duration or 0

        logger.info("   단계별 처리 시간:")
        for stage, duration in sorted(stage_times.items(), key=lambda x: x[1], reverse=True):
            percentage = (duration / processing_log.total_duration * 100) if processing_log.total_duration > 0 else 0
            logger.info(f"      {stage}: {duration:.3f}초 ({percentage:.1f}%)")

        # 전체 통계
        total_errors = sum(len(step.errors) for step in processing_log.steps)
        total_warnings = sum(len(step.warnings) for step in processing_log.steps)

        logger.info(f"   총 오류: {total_errors}개")
        logger.info(f"   총 경고: {total_warnings}개")
        avg_step_time = (processing_log.total_duration / len(processing_log.steps)) if len(processing_log.steps) > 0 else 0
        logger.info(f"   평균 단계 시간: {avg_step_time:.3f}초")


# 전역 인스턴스
enhanced_step_logger = EnhancedStepLogger()