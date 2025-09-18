"""
검증 실패 분석기
- 검증 실패 시 구체적인 원인 분석
- 실패 패턴 탐지 및 분류
- 자동 수정 제안 생성
- 실패 통계 및 트렌드 분석
"""
import json
import time
import re
from typing import Dict, Any, List, Optional, Union, Tuple
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger("validation_failure_analyzer")


class FailureType(Enum):
    """실패 유형"""
    SYNTAX_ERROR = "syntax_error"           # 문법 오류
    CONSTRAINT_VIOLATION = "constraint_violation"  # 제약 조건 위반
    POLICY_VIOLATION = "policy_violation"   # 정책 위반
    SEMANTIC_ERROR = "semantic_error"       # 의미적 오류
    FORMAT_ERROR = "format_error"           # 형식 오류
    LENGTH_ERROR = "length_error"           # 길이 오류
    VARIABLE_ERROR = "variable_error"       # 변수 오류
    CONTENT_ERROR = "content_error"         # 컨텐츠 오류
    SYSTEM_ERROR = "system_error"           # 시스템 오류


class FailureSeverity(Enum):
    """실패 심각도"""
    CRITICAL = "critical"   # 치명적 - 서비스 중단 위험
    HIGH = "high"          # 높음 - 사용자 경험 심각한 영향
    MEDIUM = "medium"      # 보통 - 기능적 문제
    LOW = "low"           # 낮음 - 미미한 문제
    INFO = "info"         # 정보 - 개선 권장사항


@dataclass
class FailureDetail:
    """실패 상세 정보"""
    failure_id: str
    request_id: str
    validation_stage: str
    failure_type: FailureType
    severity: FailureSeverity
    timestamp: float

    # 실패 내용
    error_message: str
    error_code: Optional[str] = None

    # 컨텍스트
    template_content: str = ""
    user_input: str = ""
    rejected_variables: List[str] = None

    # 분석 결과
    root_cause: str = ""
    failure_pattern: str = ""
    similar_failures: List[str] = None

    # 수정 제안
    suggested_fixes: List[Dict[str, Any]] = None
    auto_fixable: bool = False

    # 메타데이터
    validation_rules: List[str] = None
    context_data: Dict[str, Any] = None

    def __post_init__(self):
        if self.rejected_variables is None:
            self.rejected_variables = []
        if self.similar_failures is None:
            self.similar_failures = []
        if self.suggested_fixes is None:
            self.suggested_fixes = []
        if self.validation_rules is None:
            self.validation_rules = []
        if self.context_data is None:
            self.context_data = {}


class ValidationFailureAnalyzer:
    """검증 실패 분석기"""

    def __init__(self):
        self.failure_history: List[FailureDetail] = []
        self.failure_patterns: Dict[str, int] = {}
        self.common_issues: Dict[str, List[str]] = {}
        self.max_history_size = 10000

        # 규칙별 실패 패턴 정의
        self.failure_pattern_rules = {
            "length_exceeded": {
                "pattern": r"길이.*초과|length.*exceeded|too long",
                "type": FailureType.LENGTH_ERROR,
                "severity": FailureSeverity.MEDIUM,
                "common_cause": "템플릿 텍스트가 허용된 길이를 초과했습니다"
            },
            "variable_format": {
                "pattern": r"변수.*형식|variable.*format|invalid.*variable",
                "type": FailureType.VARIABLE_ERROR,
                "severity": FailureSeverity.HIGH,
                "common_cause": "변수명이 올바른 형식을 따르지 않습니다"
            },
            "prohibited_content": {
                "pattern": r"금지.*단어|prohibited.*word|forbidden.*content",
                "type": FailureType.CONTENT_ERROR,
                "severity": FailureSeverity.CRITICAL,
                "common_cause": "금지된 단어나 내용이 포함되어 있습니다"
            },
            "policy_violation": {
                "pattern": r"정책.*위반|policy.*violation",
                "type": FailureType.POLICY_VIOLATION,
                "severity": FailureSeverity.HIGH,
                "common_cause": "알림톡 정책을 위반하는 내용입니다"
            },
            "syntax_error": {
                "pattern": r"문법.*오류|syntax.*error|parse.*error",
                "type": FailureType.SYNTAX_ERROR,
                "severity": FailureSeverity.MEDIUM,
                "common_cause": "템플릿 문법에 오류가 있습니다"
            }
        }

    def analyze_validation_failure(self,
                                 request_id: str,
                                 validation_stage: str,
                                 error_message: str,
                                 template_content: str = "",
                                 user_input: str = "",
                                 rejected_variables: List[str] = None,
                                 validation_rules: List[str] = None,
                                 context_data: Dict[str, Any] = None) -> FailureDetail:
        """검증 실패 분석"""

        failure_id = f"{request_id}_{validation_stage}_{int(time.time() * 1000)}"

        # 실패 유형 및 심각도 분석
        failure_type, severity = self._analyze_failure_type(error_message)

        # 근본 원인 분석
        root_cause = self._analyze_root_cause(
            error_message, template_content, user_input, rejected_variables
        )

        # 실패 패턴 식별
        failure_pattern = self._identify_failure_pattern(error_message, template_content)

        # 유사한 과거 실패 찾기
        similar_failures = self._find_similar_failures(failure_pattern, template_content)

        # 수정 제안 생성
        suggested_fixes, auto_fixable = self._generate_fix_suggestions(
            failure_type, error_message, template_content, rejected_variables
        )

        failure_detail = FailureDetail(
            failure_id=failure_id,
            request_id=request_id,
            validation_stage=validation_stage,
            failure_type=failure_type,
            severity=severity,
            timestamp=time.time(),
            error_message=error_message,
            template_content=template_content,
            user_input=user_input,
            rejected_variables=rejected_variables or [],
            root_cause=root_cause,
            failure_pattern=failure_pattern,
            similar_failures=similar_failures,
            suggested_fixes=suggested_fixes,
            auto_fixable=auto_fixable,
            validation_rules=validation_rules or [],
            context_data=context_data or {}
        )

        # 실패 기록 저장
        self.failure_history.append(failure_detail)
        self._update_failure_patterns(failure_pattern)

        # 메모리 관리
        if len(self.failure_history) > self.max_history_size:
            self.failure_history = self.failure_history[-self.max_history_size:]

        # 상세 실패 로깅
        self._log_failure_analysis(failure_detail)

        return failure_detail

    def _analyze_failure_type(self, error_message: str) -> Tuple[FailureType, FailureSeverity]:
        """실패 유형 및 심각도 분석"""

        error_lower = error_message.lower()

        # 패턴 매칭으로 실패 유형 식별
        for pattern_name, rule in self.failure_pattern_rules.items():
            if re.search(rule["pattern"], error_lower):
                return rule["type"], rule["severity"]

        # 기본값
        return FailureType.SYSTEM_ERROR, FailureSeverity.MEDIUM

    def _analyze_root_cause(self,
                           error_message: str,
                           template_content: str,
                           user_input: str,
                           rejected_variables: List[str] = None) -> str:
        """근본 원인 분석"""

        causes = []

        # 템플릿 분석
        if template_content:
            # 변수 분석
            variables = re.findall(r'#\{([^}]+)\}', template_content)
            if variables:
                # 변수명 검증
                invalid_vars = [var for var in variables if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', var)]
                if invalid_vars:
                    causes.append(f"잘못된 변수명 형식: {', '.join(invalid_vars)}")

                # 중복 변수 검사
                var_counts = {}
                for var in variables:
                    var_counts[var] = var_counts.get(var, 0) + 1
                duplicates = [var for var, count in var_counts.items() if count > 1]
                if duplicates:
                    causes.append(f"중복된 변수: {', '.join(duplicates)}")

            # 길이 검사
            if len(template_content) > 1000:
                causes.append(f"템플릿 길이 초과: {len(template_content)}/1000자")

            # 금지어 검사
            prohibited_words = ["도박", "대출", "투자", "성인"]
            found_prohibited = [word for word in prohibited_words if word in template_content]
            if found_prohibited:
                causes.append(f"금지어 발견: {', '.join(found_prohibited)}")

        # 반려된 변수 분석
        if rejected_variables:
            causes.append(f"반려된 변수들: {', '.join(rejected_variables)}")

            # 반려 패턴 분석
            for var in rejected_variables:
                if any(keyword in var.lower() for keyword in ['password', 'secret', 'key']):
                    causes.append(f"보안 관련 변수명 사용: {var}")
                elif any(keyword in var.lower() for keyword in ['ssn', 'jumin', '주민']):
                    causes.append(f"개인정보 관련 변수명 사용: {var}")

        # 사용자 입력 분석
        if user_input:
            if len(user_input) < 5:
                causes.append("사용자 입력이 너무 짧습니다")
            elif "광고" in user_input and "거래" in error_message.lower():
                causes.append("거래성 템플릿에 광고성 표현 요청")

        return "; ".join(causes) if causes else "원인을 특정할 수 없습니다"

    def _identify_failure_pattern(self, error_message: str, template_content: str) -> str:
        """실패 패턴 식별"""

        patterns = []

        # 오류 메시지 기반 패턴
        for pattern_name, rule in self.failure_pattern_rules.items():
            if re.search(rule["pattern"], error_message.lower()):
                patterns.append(pattern_name)

        # 템플릿 내용 기반 패턴
        if template_content:
            # 변수 패턴
            var_count = len(re.findall(r'#\{[^}]+\}', template_content))
            if var_count == 0:
                patterns.append("no_variables")
            elif var_count > 10:
                patterns.append("too_many_variables")

            # 텍스트 패턴
            if len(template_content) > 500:
                patterns.append("long_template")
            elif len(template_content) < 10:
                patterns.append("short_template")

            # 특수 문자 패턴
            special_chars = re.findall(r'[^a-zA-Z0-9가-힣\s#{}]', template_content)
            if len(special_chars) > 5:
                patterns.append("many_special_chars")

        return "_".join(patterns) if patterns else "unknown_pattern"

    def _find_similar_failures(self, failure_pattern: str, template_content: str) -> List[str]:
        """유사한 과거 실패 찾기"""

        similar = []

        for past_failure in self.failure_history[-100:]:  # 최근 100개만 검사
            similarity_score = 0

            # 패턴 유사도
            if past_failure.failure_pattern == failure_pattern:
                similarity_score += 3

            # 템플릿 유사도 (간단한 키워드 비교)
            if template_content and past_failure.template_content:
                common_words = set(template_content.split()) & set(past_failure.template_content.split())
                if len(common_words) > 2:
                    similarity_score += 2

            # 반려 변수 유사도
            if hasattr(past_failure, 'rejected_variables') and past_failure.rejected_variables:
                similarity_score += 1

            if similarity_score >= 3:
                similar.append(past_failure.failure_id)

        return similar[:5]  # 최대 5개까지

    def _generate_fix_suggestions(self,
                                failure_type: FailureType,
                                error_message: str,
                                template_content: str,
                                rejected_variables: List[str] = None) -> Tuple[List[Dict[str, Any]], bool]:
        """수정 제안 생성"""

        suggestions = []
        auto_fixable = False

        if failure_type == FailureType.LENGTH_ERROR:
            suggestions.append({
                "type": "text_reduction",
                "description": "템플릿 길이를 줄여주세요",
                "action": "텍스트를 간결하게 수정하거나 불필요한 부분을 제거하세요",
                "confidence": 0.9
            })
            auto_fixable = True

        elif failure_type == FailureType.VARIABLE_ERROR:
            if rejected_variables:
                for var in rejected_variables:
                    # 변수명 수정 제안
                    if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', var):
                        suggested_name = re.sub(r'[^a-zA-Z0-9_]', '_', var)
                        if not suggested_name[0].isalpha() and suggested_name[0] != '_':
                            suggested_name = 'var_' + suggested_name

                        suggestions.append({
                            "type": "variable_rename",
                            "description": f"변수명 '{var}'를 '{suggested_name}'로 변경",
                            "action": f"#{{{var}}}를 #{{{suggested_name}}}로 바꾸세요",
                            "confidence": 0.8,
                            "original": var,
                            "suggested": suggested_name
                        })
                        auto_fixable = True

        elif failure_type == FailureType.CONTENT_ERROR:
            suggestions.append({
                "type": "content_removal",
                "description": "금지된 내용을 제거하세요",
                "action": "금지어나 부적절한 표현을 다른 단어로 대체하세요",
                "confidence": 0.7
            })

        elif failure_type == FailureType.POLICY_VIOLATION:
            suggestions.append({
                "type": "policy_compliance",
                "description": "알림톡 정책에 맞게 수정하세요",
                "action": "광고성 표현을 제거하고 정보성 내용으로 변경하세요",
                "confidence": 0.6
            })

        elif failure_type == FailureType.SYNTAX_ERROR:
            # 문법 오류 자동 수정 시도
            if template_content:
                # 변수 문법 수정
                fixed_template = re.sub(r'\{([^}]+)\}', r'#{\1}', template_content)
                if fixed_template != template_content:
                    suggestions.append({
                        "type": "syntax_fix",
                        "description": "변수 문법을 수정했습니다",
                        "action": f"'{template_content}' → '{fixed_template}'",
                        "confidence": 0.9,
                        "fixed_template": fixed_template
                    })
                    auto_fixable = True

        # 일반적인 개선 제안
        if template_content:
            if not template_content.strip():
                suggestions.append({
                    "type": "add_content",
                    "description": "템플릿 내용을 추가하세요",
                    "action": "의미있는 텍스트와 변수를 포함하세요",
                    "confidence": 1.0
                })

        return suggestions, auto_fixable

    def _update_failure_patterns(self, failure_pattern: str):
        """실패 패턴 통계 업데이트"""
        self.failure_patterns[failure_pattern] = self.failure_patterns.get(failure_pattern, 0) + 1

    def _log_failure_analysis(self, failure_detail: FailureDetail):
        """실패 분석 결과 로깅"""

        logger.error("\n" + "="*100)
        logger.error("[VALIDATION FAILURE ANALYSIS] 검증 실패 상세 분석")
        logger.error(f"[FAILURE ID] {failure_detail.failure_id}")
        logger.error(f"[REQUEST ID] {failure_detail.request_id}")
        logger.error(f"[VALIDATION STAGE] {failure_detail.validation_stage}")
        logger.error(f"[FAILURE TYPE] {failure_detail.failure_type.value}")
        logger.error(f"[SEVERITY] {failure_detail.severity.value}")
        logger.error(f"[TIMESTAMP] {datetime.fromtimestamp(failure_detail.timestamp).isoformat()}")

        logger.error("[ERROR MESSAGE]")
        logger.error(f"   {failure_detail.error_message}")

        if failure_detail.template_content:
            logger.error("[TEMPLATE CONTENT]")
            logger.error(f"   {failure_detail.template_content}")

        if failure_detail.user_input:
            logger.error("[USER INPUT]")
            logger.error(f"   {failure_detail.user_input}")

        if failure_detail.rejected_variables:
            logger.error(f"[REJECTED VARIABLES] {len(failure_detail.rejected_variables)}개")
            for var in failure_detail.rejected_variables:
                logger.error(f"   - {var}")

        logger.error("[ROOT CAUSE ANALYSIS]")
        logger.error(f"   {failure_detail.root_cause}")

        logger.error(f"[FAILURE PATTERN] {failure_detail.failure_pattern}")

        if failure_detail.similar_failures:
            logger.error(f"[SIMILAR PAST FAILURES] {len(failure_detail.similar_failures)}개 발견")
            for similar_id in failure_detail.similar_failures:
                logger.error(f"   - {similar_id}")

        if failure_detail.suggested_fixes:
            logger.error(f"[SUGGESTED FIXES] {len(failure_detail.suggested_fixes)}개 제안")
            for i, fix in enumerate(failure_detail.suggested_fixes, 1):
                logger.error(f"   {i}. {fix['description']} (신뢰도: {fix['confidence']:.1%})")
                logger.error(f"      액션: {fix['action']}")

            if failure_detail.auto_fixable:
                logger.error("[AUTO-FIXABLE] 이 문제는 자동으로 수정할 수 있습니다")

        if failure_detail.validation_rules:
            logger.error(f"[APPLIED RULES] {len(failure_detail.validation_rules)}개 규칙 적용됨")
            for rule in failure_detail.validation_rules:
                logger.error(f"   - {rule}")

        logger.error("="*100)

    def get_failure_statistics(self) -> Dict[str, Any]:
        """실패 통계 반환"""

        if not self.failure_history:
            return {"total_failures": 0}

        # 기본 통계
        total_failures = len(self.failure_history)

        # 유형별 통계
        type_stats = {}
        for failure in self.failure_history:
            failure_type = failure.failure_type.value
            type_stats[failure_type] = type_stats.get(failure_type, 0) + 1

        # 심각도별 통계
        severity_stats = {}
        for failure in self.failure_history:
            severity = failure.severity.value
            severity_stats[severity] = severity_stats.get(severity, 0) + 1

        # 최근 24시간 실패
        recent_failures = [
            f for f in self.failure_history
            if time.time() - f.timestamp < 86400
        ]

        # 자동 수정 가능한 실패
        auto_fixable_count = sum(1 for f in self.failure_history if f.auto_fixable)

        return {
            "total_failures": total_failures,
            "recent_24h": len(recent_failures),
            "auto_fixable": auto_fixable_count,
            "auto_fixable_rate": auto_fixable_count / total_failures * 100 if total_failures > 0 else 0,
            "failure_types": type_stats,
            "severity_distribution": severity_stats,
            "common_patterns": dict(sorted(self.failure_patterns.items(), key=lambda x: x[1], reverse=True)[:10]),
            "average_suggestions_per_failure": sum(len(f.suggested_fixes) for f in self.failure_history) / total_failures if total_failures > 0 else 0
        }

    def get_failure_trends(self, hours: int = 24) -> Dict[str, Any]:
        """실패 트렌드 분석"""

        cutoff_time = time.time() - (hours * 3600)
        recent_failures = [f for f in self.failure_history if f.timestamp >= cutoff_time]

        if not recent_failures:
            return {"period_hours": hours, "failures": []}

        # 시간별 그룹핑
        hourly_data = {}
        for failure in recent_failures:
            hour = int(failure.timestamp // 3600) * 3600
            if hour not in hourly_data:
                hourly_data[hour] = {
                    "timestamp": hour,
                    "count": 0,
                    "types": {},
                    "severities": {}
                }

            hourly_data[hour]["count"] += 1
            failure_type = failure.failure_type.value
            severity = failure.severity.value

            hourly_data[hour]["types"][failure_type] = hourly_data[hour]["types"].get(failure_type, 0) + 1
            hourly_data[hour]["severities"][severity] = hourly_data[hour]["severities"].get(severity, 0) + 1

        return {
            "period_hours": hours,
            "total_failures": len(recent_failures),
            "hourly_data": list(hourly_data.values()),
            "peak_hour": max(hourly_data.values(), key=lambda x: x["count"])["timestamp"] if hourly_data else None
        }


# 전역 인스턴스
validation_failure_analyzer = ValidationFailureAnalyzer()