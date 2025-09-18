"""
검증 단계별 상세 로깅 시스템
각 검증 단계에서 상세한 로그를 기록하고 추적합니다.
"""
import json
import time
from typing import Dict, Any, List, Optional, Union
from functools import wraps
from contextlib import contextmanager

from .monitoring_service import monitoring_service, ValidationStage
import logging

logger = logging.getLogger(__name__)

class ValidationLogger:
    """검증 로깅 클래스"""

    def __init__(self, trace_id: str):
        self.trace_id = trace_id
        self.current_step_id: Optional[str] = None

    @contextmanager
    def validation_step(self,
                       stage: ValidationStage,
                       validator_name: str,
                       input_data: Dict[str, Any] = None):
        """검증 단계 컨텍스트 매니저"""

        step_id = monitoring_service.start_validation_step(
            trace_id=self.trace_id,
            stage=stage,
            validator_name=validator_name,
            input_data=input_data or {}
        )

        self.current_step_id = step_id

        try:
            logger.info(f"🔍 검증 시작 - {stage.value} 단계, Validator: {validator_name}")
            yield self

        except Exception as e:
            logger.error(f"❌ 검증 실패 - {stage.value} 단계, Error: {str(e)}")
            monitoring_service.complete_validation_step(
                step_id=step_id,
                success=False,
                error_details=str(e)
            )
            raise

        finally:
            self.current_step_id = None

    def log_validation_success(self,
                             output_data: Dict[str, Any] = None,
                             message: str = ""):
        """검증 성공 로그"""
        if not self.current_step_id:
            logger.warning("⚠️ 활성 검증 단계가 없습니다.")
            return

        logger.info(f"✅ 검증 성공 - {message}")

        monitoring_service.complete_validation_step(
            step_id=self.current_step_id,
            success=True,
            output_data=output_data or {}
        )

    def log_validation_failure(self,
                             rejected_variables: List[str] = None,
                             validation_errors: List[Dict[str, Any]] = None,
                             error_details: str = "",
                             output_data: Dict[str, Any] = None):
        """검증 실패 로그"""
        if not self.current_step_id:
            logger.warning("⚠️ 활성 검증 단계가 없습니다.")
            return

        rejected_vars = rejected_variables or []
        errors = validation_errors or []

        logger.warning(f"❌ 검증 실패 - 반려 변수: {rejected_vars}, 오류: {error_details}")

        monitoring_service.complete_validation_step(
            step_id=self.current_step_id,
            success=False,
            output_data=output_data or {},
            error_details=error_details,
            rejected_variables=rejected_vars,
            validation_errors=errors
        )

    def log_step_detail(self, detail_type: str, data: Any, message: str = ""):
        """단계별 상세 로그"""
        logger.info(f"📋 {detail_type} - {message}: {data}")


def validation_monitor(stage: ValidationStage,
                      validator_name: str,
                      extract_input: callable = None,
                      extract_output: callable = None):
    """검증 모니터링 데코레이터"""

    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            # trace_id 찾기
            trace_id = None

            # 첫 번째 인수가 Request인 경우
            if args and hasattr(args[0], 'state') and hasattr(args[0].state, 'trace_id'):
                trace_id = args[0].state.trace_id

            # kwargs에서 trace_id 찾기
            if not trace_id:
                trace_id = kwargs.get('trace_id')

            # self가 있는 경우 (메서드)
            if not trace_id and args and hasattr(args[0], 'trace_id'):
                trace_id = args[0].trace_id

            if not trace_id:
                logger.warning(f"⚠️ trace_id를 찾을 수 없어 모니터링을 건너뜁니다. - {validator_name}")
                return await func(*args, **kwargs)

            # 입력 데이터 추출
            input_data = {}
            if extract_input:
                try:
                    input_data = extract_input(*args, **kwargs)
                except Exception as e:
                    logger.warning(f"입력 데이터 추출 실패: {e}")

            validation_logger = ValidationLogger(trace_id)

            with validation_logger.validation_step(stage, validator_name, input_data):
                try:
                    result = await func(*args, **kwargs)

                    # 출력 데이터 추출
                    output_data = {}
                    if extract_output:
                        try:
                            output_data = extract_output(result)
                        except Exception as e:
                            logger.warning(f"출력 데이터 추출 실패: {e}")

                    # 성공/실패 판단
                    if isinstance(result, dict):
                        is_success = result.get('success', True) or result.get('is_valid', True)

                        if is_success:
                            validation_logger.log_validation_success(output_data)
                        else:
                            validation_logger.log_validation_failure(
                                rejected_variables=result.get('rejected_variables', []),
                                validation_errors=result.get('validation_errors', []),
                                error_details=result.get('error_message', ''),
                                output_data=output_data
                            )
                    else:
                        # 기본적으로 성공으로 간주
                        validation_logger.log_validation_success(output_data)

                    return result

                except Exception as e:
                    validation_logger.log_validation_failure(
                        error_details=str(e),
                        output_data={}
                    )
                    raise

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            # 동기 함수용 래퍼 (유사한 로직)
            trace_id = None

            if args and hasattr(args[0], 'state') and hasattr(args[0].state, 'trace_id'):
                trace_id = args[0].state.trace_id

            if not trace_id:
                trace_id = kwargs.get('trace_id')

            if not trace_id and args and hasattr(args[0], 'trace_id'):
                trace_id = args[0].trace_id

            if not trace_id:
                logger.warning(f"⚠️ trace_id를 찾을 수 없어 모니터링을 건너뜁니다. - {validator_name}")
                return func(*args, **kwargs)

            input_data = {}
            if extract_input:
                try:
                    input_data = extract_input(*args, **kwargs)
                except Exception as e:
                    logger.warning(f"입력 데이터 추출 실패: {e}")

            validation_logger = ValidationLogger(trace_id)

            with validation_logger.validation_step(stage, validator_name, input_data):
                try:
                    result = func(*args, **kwargs)

                    output_data = {}
                    if extract_output:
                        try:
                            output_data = extract_output(result)
                        except Exception as e:
                            logger.warning(f"출력 데이터 추출 실패: {e}")

                    if isinstance(result, dict):
                        is_success = result.get('success', True) or result.get('is_valid', True)

                        if is_success:
                            validation_logger.log_validation_success(output_data)
                        else:
                            validation_logger.log_validation_failure(
                                rejected_variables=result.get('rejected_variables', []),
                                validation_errors=result.get('validation_errors', []),
                                error_details=result.get('error_message', ''),
                                output_data=output_data
                            )
                    else:
                        validation_logger.log_validation_success(output_data)

                    return result

                except Exception as e:
                    validation_logger.log_validation_failure(
                        error_details=str(e),
                        output_data={}
                    )
                    raise

        # 함수가 코루틴인지 확인
        if hasattr(func, '__code__') and func.__code__.co_flags & 0x80:
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


# 기본 추출 함수들
def extract_template_input(*args, **kwargs) -> Dict[str, Any]:
    """템플릿 검증 입력 데이터 추출"""
    data = {}
    if args:
        if hasattr(args[0], 'body'):  # FastAPI Request
            try:
                import json
                body_str = args[0].body.decode()
                data = json.loads(body_str)
            except:
                pass
        elif isinstance(args[0], dict):  # 직접 딕셔너리
            data = args[0]

    # kwargs에서도 추출
    data.update(kwargs)

    return {
        "template_content": data.get("template", {}).get("body", "")[:100],
        "variables": data.get("template", {}).get("variables", []),
        "channel": data.get("template", {}).get("channel", ""),
        "category": data.get("template", {}).get("category", "")
    }

def extract_validation_output(result: Any) -> Dict[str, Any]:
    """검증 결과 출력 데이터 추출"""
    if isinstance(result, dict):
        return {
            "is_valid": result.get("success", True) or result.get("is_valid", True),
            "rejected_count": len(result.get("rejected_variables", [])),
            "error_count": len(result.get("validation_errors", [])),
            "stage": result.get("stage", "unknown")
        }
    return {}


# 특정 검증기들을 위한 전용 데코레이터
def constraint_validation_monitor(validator_name: str):
    """1차 제약 검증 모니터링"""
    return validation_monitor(
        stage=ValidationStage.CONSTRAINT,
        validator_name=validator_name,
        extract_input=extract_template_input,
        extract_output=extract_validation_output
    )

def semantic_validation_monitor(validator_name: str):
    """2차 의미적 검증 모니터링"""
    return validation_monitor(
        stage=ValidationStage.SEMANTIC,
        validator_name=validator_name,
        extract_input=extract_template_input,
        extract_output=extract_validation_output
    )

def final_validation_monitor(validator_name: str):
    """최종 검증 모니터링"""
    return validation_monitor(
        stage=ValidationStage.FINAL,
        validator_name=validator_name,
        extract_input=extract_template_input,
        extract_output=extract_validation_output
    )


class ValidationContext:
    """검증 컨텍스트 관리자"""

    def __init__(self, trace_id: str):
        self.trace_id = trace_id
        self.logger = ValidationLogger(trace_id)

    def log_constraint_check(self, constraint_name: str, passed: bool, details: str = ""):
        """제약 조건 검사 로그"""
        status = "통과" if passed else "실패"
        self.logger.log_step_detail("제약검사", {
            "constraint": constraint_name,
            "status": status,
            "details": details
        })

    def log_policy_check(self, policy_name: str, passed: bool, reason: str = ""):
        """정책 검사 로그"""
        status = "준수" if passed else "위반"
        self.logger.log_step_detail("정책검사", {
            "policy": policy_name,
            "status": status,
            "reason": reason
        })

    def log_variable_analysis(self, variable_name: str, analysis_result: Dict[str, Any]):
        """변수 분석 로그"""
        self.logger.log_step_detail("변수분석", {
            "variable": variable_name,
            "result": analysis_result
        })

    def log_external_api_call(self, api_name: str, duration_ms: float, success: bool):
        """외부 API 호출 로그"""
        self.logger.log_step_detail("API호출", {
            "api": api_name,
            "duration_ms": duration_ms,
            "success": success
        })