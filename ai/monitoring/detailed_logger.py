"""
개발자를 위한 상세 단계별 로깅 시스템

실제 검증 과정의 모든 단계를 상세히 로깅:
1. 입력 데이터 분석
2. 1차 제약 검증 과정
3. 2차 의미적 검증 과정
4. GPT 프롬프트 & 응답 분석
5. 최종 결과 생성 과정
"""
import json
import time
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
import logging
import sys
from pathlib import Path

# 로깅 설정
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s | %(name)s | %(levelname)s | %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('validation_detailed.log', encoding='utf-8')
    ]
)


@dataclass
class ValidationStep:
    """검증 단계별 상세 정보"""
    step_name: str
    step_number: int
    start_time: float
    end_time: Optional[float] = None
    status: str = "running"  # running, completed, failed
    input_data: Optional[Dict[str, Any]] = None
    output_data: Optional[Dict[str, Any]] = None
    processing_details: Optional[Dict[str, Any]] = None
    errors: List[str] = None
    warnings: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []

    @property
    def duration(self) -> float:
        if self.end_time:
            return self.end_time - self.start_time
        return time.time() - self.start_time

    def complete(self, output_data: Dict[str, Any], status: str = "completed"):
        self.end_time = time.time()
        self.output_data = output_data
        self.status = status

    def fail(self, error_message: str):
        self.end_time = time.time()
        self.status = "failed"
        self.errors.append(error_message)


@dataclass
class ValidationSession:
    """전체 검증 세션 정보"""
    session_id: str
    template_text: str
    user_input: str
    start_time: float
    end_time: Optional[float] = None
    steps: List[ValidationStep] = None
    final_result: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        if self.steps is None:
            self.steps = []
        if self.metadata is None:
            self.metadata = {}

    @property
    def total_duration(self) -> float:
        if self.end_time:
            return self.end_time - self.start_time
        return time.time() - self.start_time

    def add_step(self, step: ValidationStep):
        self.steps.append(step)

    def get_step(self, step_name: str) -> Optional[ValidationStep]:
        for step in self.steps:
            if step.step_name == step_name:
                return step
        return None

    def complete(self, final_result: Dict[str, Any]):
        self.end_time = time.time()
        self.final_result = final_result


class DetailedValidationLogger:
    """상세 검증 로깅 시스템"""

    def __init__(self):
        self.logger = logging.getLogger("ValidationLogger")
        self.active_sessions: Dict[str, ValidationSession] = {}
        self.completed_sessions: List[ValidationSession] = []
        self.max_completed_sessions = 100  # 메모리 관리

    def start_validation_session(self, template_text: str, user_input: str) -> str:
        """검증 세션 시작"""
        session_id = str(uuid.uuid4())[:8]
        session = ValidationSession(
            session_id=session_id,
            template_text=template_text,
            user_input=user_input,
            start_time=time.time()
        )

        self.active_sessions[session_id] = session

        self.logger.info("="*80)
        self.logger.info(f"[VALIDATION START] 새로운 검증 세션 시작 | ID: {session_id}")
        self.logger.info(f"[INPUT TEMPLATE] 입력 템플릿: {template_text}")
        self.logger.info(f"[USER INPUT] 사용자 입력: {user_input}")
        self.logger.info("="*80)

        return session_id

    def start_step(self, session_id: str, step_name: str, step_number: int, input_data: Dict[str, Any]) -> bool:
        """검증 단계 시작"""
        if session_id not in self.active_sessions:
            self.logger.error(f"❌ 세션 {session_id}를 찾을 수 없습니다")
            return False

        session = self.active_sessions[session_id]
        step = ValidationStep(
            step_name=step_name,
            step_number=step_number,
            start_time=time.time(),
            input_data=input_data
        )

        session.add_step(step)

        self.logger.info(f"\n[STEP START] [{session_id}] STEP {step_number}: {step_name} 시작")
        self.logger.info(f"[INPUT DATA] 입력 데이터:")
        self._log_json_pretty(input_data)

        return True

    def log_step_detail(self, session_id: str, step_name: str, detail_type: str, data: Any):
        """단계별 상세 처리 과정 로깅"""
        if session_id not in self.active_sessions:
            return

        session = self.active_sessions[session_id]
        step = session.get_step(step_name)
        if not step:
            return

        if step.processing_details is None:
            step.processing_details = {}

        step.processing_details[detail_type] = data

        self.logger.info(f"[STEP DETAIL] [{session_id}] {step_name} - {detail_type}:")

        if isinstance(data, (dict, list)):
            self._log_json_pretty(data)
        else:
            self.logger.info(f"   {data}")

    def complete_step(self, session_id: str, step_name: str, output_data: Dict[str, Any],
                     status: str = "completed", errors: List[str] = None, warnings: List[str] = None):
        """검증 단계 완료"""
        if session_id not in self.active_sessions:
            return

        session = self.active_sessions[session_id]
        step = session.get_step(step_name)
        if not step:
            return

        step.complete(output_data, status)
        if errors:
            step.errors.extend(errors)
        if warnings:
            step.warnings.extend(warnings)

        status_text = "[COMPLETED]" if status == "completed" else "[FAILED]" if status == "failed" else "[WARNING]"

        self.logger.info(f"\n{status_text} [{session_id}] STEP {step.step_number}: {step_name} {status}")
        self.logger.info(f"[DURATION] 처리 시간: {step.duration:.3f}초")

        if errors:
            self.logger.error(f"[ERRORS] 오류:")
            for error in errors:
                self.logger.error(f"   - {error}")

        if warnings:
            self.logger.warning(f"[WARNINGS] 경고:")
            for warning in warnings:
                self.logger.warning(f"   - {warning}")

        self.logger.info(f"[OUTPUT DATA] 출력 데이터:")
        self._log_json_pretty(output_data)

        if step.processing_details:
            self.logger.info(f"[PROCESSING DETAILS] 처리 세부사항:")
            self._log_json_pretty(step.processing_details)

    def log_constraint_validation_detail(self, session_id: str, rule_checks: Dict[str, Any],
                                       pattern_matches: Dict[str, Any], variable_analysis: Dict[str, Any]):
        """1차 제약 검증 상세 로깅"""
        self.logger.info(f"[CONSTRAINT VALIDATION] [{session_id}] 제약 검증 상세 분석:")

        self.logger.info("[RULE CHECKS] 규칙 검사 결과:")
        for rule_name, result in rule_checks.items():
            status = "[PASS]" if result.get('passed', False) else "[FAIL]"
            self.logger.info(f"   {rule_name}: {status}")
            if not result.get('passed', False) and 'message' in result:
                self.logger.info(f"      사유: {result['message']}")

        self.logger.info("[PATTERN MATCHING] 패턴 매칭 결과:")
        for pattern_type, matches in pattern_matches.items():
            if isinstance(matches, list):
                self.logger.info(f"   {pattern_type}: {len(matches)}개 발견")
                for match in matches[:3]:  # 처음 3개만 표시
                    self.logger.info(f"      - {match}")
            else:
                # For numeric values like korean_chars, english_chars
                self.logger.info(f"   {pattern_type}: {matches}개")

        self.logger.info("[VARIABLE ANALYSIS] 변수 분석:")
        self._log_json_pretty(variable_analysis)

    def log_semantic_validation_detail(self, session_id: str, rag_search_result: Dict[str, Any],
                                     policy_matches: List[Dict[str, Any]], content_classification: Dict[str, Any]):
        """2차 의미적 검증 상세 로깅"""
        self.logger.info(f"[SEMANTIC VALIDATION] [{session_id}] 의미적 검증 상세 분석:")

        self.logger.info("[RAG SEARCH] RAG 검색 결과:")
        self.logger.info(f"   검색 쿼리: {rag_search_result.get('query', 'N/A')}")
        self.logger.info(f"   찾은 정책: {len(rag_search_result.get('documents', []))}개")

        for i, doc in enumerate(rag_search_result.get('documents', [])[:3]):
            self.logger.info(f"   정책 {i+1}: {doc.get('title', 'Unknown')}")
            self.logger.info(f"      유사도: {doc.get('similarity', 0):.3f}")
            self.logger.info(f"      내용: {doc.get('content', '')[:100]}...")

        self.logger.info("[POLICY MATCHING] 정책 매칭 결과:")
        for policy in policy_matches:
            status = "[COMPLIANT]" if policy.get('compliant', True) else "[VIOLATION]"
            self.logger.info(f"   {policy.get('policy_id', 'Unknown')}: {status}")
            if not policy.get('compliant', True):
                self.logger.info(f"      위반 사유: {policy.get('violation_reason', 'N/A')}")

        self.logger.info("[CONTENT CLASSIFICATION] 컨텐츠 분류:")
        self._log_json_pretty(content_classification)

    def log_gpt_analysis_detail(self, session_id: str, prompt: str, gpt_response: str,
                              parsing_result: Dict[str, Any], token_usage: Dict[str, int]):
        """GPT 분석 상세 로깅"""
        self.logger.info(f"[GPT ANALYSIS] [{session_id}] GPT 분석 상세:")

        self.logger.info("[GPT PROMPT] GPT 프롬프트:")
        self.logger.info("---프롬프트 시작---")
        self.logger.info(prompt[:1000] + ("..." if len(prompt) > 1000 else ""))
        self.logger.info("---프롬프트 끝---")

        self.logger.info("[GPT RESPONSE] GPT 원본 응답:")
        self.logger.info("---응답 시작---")
        self.logger.info(gpt_response)
        self.logger.info("---응답 끝---")

        self.logger.info("[RESPONSE PARSING] 응답 파싱 결과:")
        self._log_json_pretty(parsing_result)

        self.logger.info(f"[TOKEN USAGE] 토큰 사용량:")
        self.logger.info(f"   입력 토큰: {token_usage.get('prompt_tokens', 0)}")
        self.logger.info(f"   출력 토큰: {token_usage.get('completion_tokens', 0)}")
        self.logger.info(f"   총 토큰: {token_usage.get('total_tokens', 0)}")

    def complete_validation_session(self, session_id: str, final_result: Dict[str, Any]):
        """검증 세션 완료"""
        if session_id not in self.active_sessions:
            return

        session = self.active_sessions[session_id]
        session.complete(final_result)

        # 완료된 세션으로 이동
        self.completed_sessions.append(session)
        del self.active_sessions[session_id]

        # 메모리 관리
        if len(self.completed_sessions) > self.max_completed_sessions:
            self.completed_sessions.pop(0)

        # 최종 요약 로깅
        self.logger.info("\n" + "="*80)
        self.logger.info(f"[VALIDATION COMPLETE] 검증 세션 완료 | ID: {session_id}")
        self.logger.info(f"[TOTAL DURATION] 총 처리 시간: {session.total_duration:.3f}초")
        self.logger.info(f"[TOTAL STEPS] 처리 단계 수: {len(session.steps)}")

        # 단계별 요약
        for step in session.steps:
            status_text = "[COMPLETED]" if step.status == "completed" else "[FAILED]" if step.status == "failed" else "[WARNING]"
            self.logger.info(f"   {status_text} STEP {step.step_number}: {step.step_name} ({step.duration:.3f}초)")

        # 최종 결과
        final_status = "[VALIDATION PASSED]" if final_result.get('is_valid', False) else "[VALIDATION FAILED]"
        self.logger.info(f"[FINAL RESULT] 최종 결과: {final_status}")

        if 'errors' in final_result and final_result['errors']:
            self.logger.info(f"[FINAL ERRORS] 최종 오류:")
            for error in final_result['errors']:
                self.logger.info(f"   - {error}")

        if 'warnings' in final_result and final_result['warnings']:
            self.logger.info(f"[FINAL WARNINGS] 최종 경고:")
            for warning in final_result['warnings']:
                self.logger.info(f"   - {warning}")

        self.logger.info("="*80)

    def _log_json_pretty(self, data: Any):
        """JSON 데이터를 예쁘게 로깅"""
        try:
            if isinstance(data, (dict, list)):
                json_str = json.dumps(data, ensure_ascii=False, indent=2)
                for line in json_str.split('\n'):
                    self.logger.info(f"   {line}")
            else:
                self.logger.info(f"   {data}")
        except Exception as e:
            self.logger.info(f"   [로깅 오류: {e}] {str(data)[:200]}")

    def get_session_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        """세션 요약 정보 조회"""
        # 활성 세션에서 찾기
        if session_id in self.active_sessions:
            session = self.active_sessions[session_id]
        else:
            # 완료된 세션에서 찾기
            session = None
            for completed_session in self.completed_sessions:
                if completed_session.session_id == session_id:
                    session = completed_session
                    break

        if not session:
            return None

        return {
            "session_id": session.session_id,
            "template_text": session.template_text,
            "user_input": session.user_input,
            "start_time": datetime.fromtimestamp(session.start_time).isoformat(),
            "end_time": datetime.fromtimestamp(session.end_time).isoformat() if session.end_time else None,
            "total_duration": session.total_duration,
            "steps": [
                {
                    "step_name": step.step_name,
                    "step_number": step.step_number,
                    "status": step.status,
                    "duration": step.duration,
                    "errors": step.errors,
                    "warnings": step.warnings
                }
                for step in session.steps
            ],
            "final_result": session.final_result
        }

    def get_all_sessions_summary(self) -> Dict[str, Any]:
        """모든 세션 요약"""
        active_sessions = list(self.active_sessions.values())

        return {
            "active_sessions": len(active_sessions),
            "completed_sessions": len(self.completed_sessions),
            "total_sessions": len(active_sessions) + len(self.completed_sessions),
            "active_session_ids": [s.session_id for s in active_sessions],
            "recent_completed_sessions": [
                {
                    "session_id": s.session_id,
                    "duration": s.total_duration,
                    "success": s.final_result.get('is_valid', False) if s.final_result else False,
                    "completed_at": datetime.fromtimestamp(s.end_time).isoformat() if s.end_time else None
                }
                for s in self.completed_sessions[-10:]  # 최근 10개
            ]
        }


# 전역 로거 인스턴스
detailed_logger = DetailedValidationLogger()


# 사용 예시
def example_usage():
    """사용 예시"""
    # 검증 세션 시작
    session_id = detailed_logger.start_validation_session(
        template_text="안녕하세요 #{customer_name}님, 주문이 완료되었습니다.",
        user_input="거래성 알림톡 템플릿을 만들어주세요"
    )

    # 1단계: 사전 검증
    detailed_logger.start_step(session_id, "pre_validation", 1, {
        "template_text": "안녕하세요 #{customer_name}님, 주문이 완료되었습니다.",
        "user_input": "거래성 알림톡 템플릿을 만들어주세요"
    })

    detailed_logger.log_step_detail(session_id, "pre_validation", "input_validation", {
        "text_length": 35,
        "variable_count": 1,
        "detected_variables": ["customer_name"]
    })

    detailed_logger.complete_step(session_id, "pre_validation", {
        "is_valid": True,
        "normalized_text": "안녕하세요 #{customer_name}님, 주문이 완료되었습니다.",
        "detected_category": "transaction"
    })

    # 2단계: 제약 검증
    detailed_logger.start_step(session_id, "constraint_validation", 2, {
        "template_text": "안녕하세요 #{customer_name}님, 주문이 완료되었습니다.",
        "category": "transaction"
    })

    detailed_logger.log_constraint_validation_detail(session_id,
        rule_checks={
            "length_check": {"passed": True, "message": "길이 제한 통과"},
            "variable_format": {"passed": True, "message": "변수 형식 올바름"},
            "prohibited_words": {"passed": True, "message": "금지어 없음"}
        },
        pattern_matches={
            "variables": ["#{customer_name}"],
            "special_chars": ["#", "{", "}"]
        },
        variable_analysis={
            "total_variables": 1,
            "valid_variables": 1,
            "invalid_variables": 0
        }
    )

    # ... 더 많은 단계들

    # 최종 완료
    detailed_logger.complete_validation_session(session_id, {
        "is_valid": True,
        "final_template": "안녕하세요 #{customer_name}님, 주문이 완료되었습니다.",
        "errors": [],
        "warnings": []
    })


if __name__ == "__main__":
    example_usage()