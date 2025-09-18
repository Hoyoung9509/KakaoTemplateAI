"""
고성능 1차 제약 검증기 - ChromaDB 기반 스키마 및 비지니스 로직 검증

성능 최적화:
- 변수 패턴 처리 유틸리티 사용
- 제약사항 및 규칙 엔진 분리
- 중복 코드 제거 및 최적화
- 캐싱으로 반복 연산 최소화
"""
import time
from typing import Dict, Any, List, Tuple, Optional

try:
    from ..models.alimtalk_models import ValidationResult
    from ..services.chromadb_service import ChromaDBService
    from .variable_pattern_utils import VariablePatternProcessor, ConstraintRuleEngine
except ImportError:
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from models.alimtalk_models import ValidationResult
    from services.chromadb_service import ChromaDBService
    from variable_pattern_utils import VariablePatternProcessor, ConstraintRuleEngine


class ConstraintValidator:
    """고성능 ChromaDB 기반 제약 검증기

    성능 개선사항:
    - 변수 처리 유틸리티 활용으로 중복 코드 제거
    - 제약사항 캐싱으로 DB 요청 최소화
    - 비지니스 로직 분리로 유지보수성 향상
    - 성능 메트릭 수집으로 모니터링 강화
    """

    def __init__(self, vector_db_manager: Optional[ChromaDBService] = None, rules_path: Optional[str] = None):
        """
        Args:
            vector_db_manager: 벡터DB 관리자 (ChromaDB 기반 제약 검색)
            rules_path: 기본 규칙 파일 경로 (백업용, 현재 미사용)
        """
        # ChromaDB 연결 (공유 인스턴스 사용 또는 새로 생성)
        self.vector_db = vector_db_manager or ChromaDBService(collection_name="review_guidelines")

        # 유틸리티 인스턴스
        self.variable_processor = VariablePatternProcessor()
        self.rule_engine = ConstraintRuleEngine()

        # 성능 메트릭
        self.validation_metrics = {
            'total_validations': 0,
            'avg_validation_time': 0.0,
            'constraint_cache_hits': 0,
            'constraint_cache_misses': 0
        }

        # 제약사항 캐시 (성능 최적화)
        self._constraints_cache = None
        self._cache_timestamp = None
        self._cache_ttl = 300  # 5분 TTL

    def validate(self, template_data: Dict[str, Any]) -> ValidationResult:
        """
        고성능 ChromaDB 기반 제약 검증 수행

        Args:
            template_data: 검증할 템플릿 데이터

        Returns:
            ValidationResult: 검증 결과
        """
        start_time = time.time()
        self.validation_metrics['total_validations'] += 1

        errors = []
        warnings = []

        try:
            # 1. ChromaDB에서 제약사항 검색 및 검증 (캐시 활용)
            chromadb_errors, chromadb_warnings = self._check_chromadb_constraints(template_data)
            errors.extend(chromadb_errors)
            warnings.extend(chromadb_warnings)

            # 2. 백업 제약사항 검증 (크리티컬한 기본 제약사항)
            backup_errors, backup_warnings = self._check_backup_constraints(template_data)
            errors.extend(backup_errors)
            warnings.extend(backup_warnings)

            is_valid = len(errors) == 0

            # 성능 메트릭 업데이트
            duration = time.time() - start_time
            self._update_performance_metrics(duration)

            return ValidationResult(
                is_valid=is_valid,
                stage="constraint",
                errors=errors,
                warnings=warnings,
                details={
                    "chromadb_constraints_checked": True,
                    "backup_constraints_checked": True,
                    "total_errors": len(errors),
                    "total_warnings": len(warnings),
                    "validation_time": duration,
                    "cache_hit": self._constraints_cache is not None
                }
            )

        except Exception as e:
            return ValidationResult(
                is_valid=False,
                stage="constraint",
                errors=[f"제약 검증 중 오류 발생: {str(e)}"],
                warnings=[],
                details={"exception": str(e)}
            )

    def _check_chromadb_constraints(self, template_data: Dict[str, Any]) -> Tuple[List[str], List[str]]:
        """ChromaDB에서 모든 제약사항을 가져와서 스키마 검증 (캐시 활용)"""
        errors = []
        warnings = []

        try:
            # 템플릿 텍스트에서 변수 추출 (최적화된 방법)
            template_text = template_data.get('template_text', '')
            detected_variables = self._extract_variables_from_template(template_text)

            # 변수 검증 (최적화된 방법)
            variable_errors, variable_warnings = self._validate_variables(template_data, detected_variables)
            errors.extend(variable_errors)
            warnings.extend(variable_warnings)

            # ChromaDB에서 모든 제약사항 가져오기 (캐시 활용)
            all_constraints = self._get_all_constraints_from_db_cached()

            # 각 제약사항에 대해 정확한 스키마 검증
            for constraint in all_constraints:
                metadata = constraint.get('metadata', {})

                # constraint 또는 rule 타입만 처리
                constraint_type = metadata.get('type', '').lower()
                if constraint_type not in ['constraint', 'rule']:
                    continue

                # 스키마 제약사항 검증 (최적화된 규칙 엔진 사용)
                violation = self._check_schema_constraint(
                    template_data,
                    constraint['content'],
                    metadata
                )

                if violation:
                    priority = metadata.get('priority', 'medium')
                    enforcement = metadata.get('enforcement', 'flexible')

                    constraint_msg = f"스키마 제약 위반: {violation}"

                    # 우선순위에 따라 오류/경고 분류
                    if priority in ['critical', 'high'] and enforcement == 'strict':
                        errors.append(constraint_msg)
                    else:
                        warnings.append(constraint_msg)

        except Exception as e:
            warnings.append(f"ChromaDB 제약사항 검증 중 오류: {str(e)}")

        return errors, warnings

    def _extract_variables_from_template(self, template_text: str) -> List[str]:
        """템플릿 텍스트에서 변수 추출 (최적화된 버전)"""
        variables, _ = self.variable_processor.extract_all_variables(template_text)
        return variables

    def _validate_variables(self, template_data: Dict[str, Any], detected_variables: List[str]) -> Tuple[List[str], List[str]]:
        """변수 검증 (최적화된 버전)"""
        errors = []
        warnings = []

        # 템플릿에서 감지된 변수들
        variables_detected = template_data.get('variables_detected', {})

        # 변수명 유효성 검사
        valid_vars, invalid_vars = self.variable_processor.validate_variable_names(tuple(detected_variables))

        # 유효하지 않은 변수명 에러 처리
        for invalid_var in invalid_vars:
            errors.append(f"잘못된 변수명 형식: '{invalid_var}' (한글, 영문, 숫자, 언더스코어만 허용)")

        # 감지된 변수가 있는데 variables_detected가 비어있는 경우
        if detected_variables and not variables_detected:
            errors.append("템플릿에 변수가 포함되어 있지만 변수 정의가 없습니다.")
            for var in valid_vars:  # 유효한 변수만 에러 메시지에 포함
                errors.append(f"변수 '{var}'에 대한 정의가 필요합니다.")

        # 변수 정의는 있지만 템플릿에서 사용되지 않는 경우
        detected_set = set(detected_variables)
        for var_name in variables_detected.keys():
            if var_name not in detected_set:
                warnings.append(f"변수 '{var_name}'가 정의되었지만 템플릿에서 사용되지 않습니다.")

        # 템플릿에서 사용되지만 정의되지 않은 변수 (유효한 변수만)
        defined_set = set(variables_detected.keys())
        for var in valid_vars:
            if var not in defined_set:
                errors.append(f"변수 '{var}'가 템플릿에서 사용되지만 정의되지 않았습니다.")

        # 변수 값 검증 (효율적인 순회)
        max_var_length = self.rule_engine.default_constraints['max_variable_length']
        for var_name, var_value in variables_detected.items():
            var_str = str(var_value).strip()
            if not var_str:
                errors.append(f"변수 '{var_name}'의 값이 비어있습니다.")
            elif len(var_str) > max_var_length:
                warnings.append(f"변수 '{var_name}'의 값이 너무 깁니다 ({max_var_length}자 초과).")

        return errors, warnings

    def _get_all_constraints_from_db_cached(self) -> List[Dict[str, Any]]:
        """ChromaDB에서 모든 제약사항 가져오기 (캐시 적용)"""
        current_time = time.time()

        # 캐시가 유효한지 확인
        if (self._constraints_cache is not None and
            self._cache_timestamp is not None and
            (current_time - self._cache_timestamp) < self._cache_ttl):
            self.validation_metrics['constraint_cache_hits'] += 1
            return self._constraints_cache

        # 캐시 미스 - DB에서 새로 조회
        self.validation_metrics['constraint_cache_misses'] += 1
        try:
            results = self.vector_db.get_all_documents()
            constraints = []

            for doc in results:
                if doc.get('metadata', {}).get('type') in ['constraint', 'rule']:
                    constraints.append(doc)

            # 캐시 업데이트
            self._constraints_cache = constraints
            self._cache_timestamp = current_time

            return constraints
        except Exception as e:
            print(f"ChromaDB에서 제약사항 조회 중 오류: {e}")
            return []

    def _check_schema_constraint(self, template_data: Dict[str, Any], constraint_content: str, metadata: Dict[str, Any]) -> Optional[str]:
        """스키마 제약사항 검증 (최적화된 버전)"""
        try:
            # 룰 엔진을 사용한 고성능 검증
            is_valid, violation_message = self.rule_engine.validate_against_constraint(
                template_data, constraint_content, metadata
            )

            return None if is_valid else violation_message

        except Exception as e:
            return f"스키마 검증 중 오류: {str(e)}"

    def _check_backup_constraints(self, template_data: Dict[str, Any]) -> Tuple[List[str], List[str]]:
        """백업 제약사항 검증 (최적화된 버전)"""
        errors = []
        warnings = []

        try:
            template_text = template_data.get('template_text', '')

            # 기본 제약사항 검증
            if not template_text or not template_text.strip():
                errors.append("템플릿 내용이 비어있습니다.")
                return errors, warnings

            # 규칙 엔진을 사용한 검증
            # 길이 제한 검증
            max_length = self.rule_engine.default_constraints['max_template_length']
            if len(template_text) > max_length:
                warnings.append(f"템플릿 내용이 너무 깁니다 ({max_length}자 초과).")

            # 필수 키워드 검증
            required_greetings = self.rule_engine.default_constraints['required_greetings']
            if not any(greeting in template_text for greeting in required_greetings):
                warnings.append("인사말이 포함되지 않았습니다.")

            # 금지어 검증
            forbidden_words = self.rule_engine.default_constraints['forbidden_words']
            category = template_data.get('category', '')
            if 'transaction' not in category.lower():
                for word in forbidden_words:
                    if word in template_text:
                        warnings.append(f"금지어 '{word}'가 포함되어 있습니다.")

            # 변수 형식 검증 (유틸리티 사용)
            variables, _ = self.variable_processor.extract_all_variables(template_text)
            valid_vars, invalid_vars = self.variable_processor.validate_variable_names(tuple(variables))

            for invalid_var in invalid_vars:
                errors.append(f"잘못된 변수 형식: {invalid_var}")

        except Exception as e:
            warnings.append(f"백업 제약사항 검증 중 오류: {str(e)}")

        return errors, warnings

    def _update_performance_metrics(self, duration: float):
        """성능 메트릭 업데이트"""
        total = self.validation_metrics['total_validations']
        current_avg = self.validation_metrics['avg_validation_time']

        # 이동 평균 계산
        self.validation_metrics['avg_validation_time'] = (
            (current_avg * (total - 1) + duration) / total
        )

    def get_performance_metrics(self) -> Dict[str, Any]:
        """성능 메트릭 조회"""
        total_requests = (self.validation_metrics['constraint_cache_hits'] +
                         self.validation_metrics['constraint_cache_misses'])

        cache_hit_rate = (
            self.validation_metrics['constraint_cache_hits'] / max(total_requests, 1) * 100
        )

        return {
            **self.validation_metrics,
            'cache_hit_rate': cache_hit_rate,
            'total_cache_requests': total_requests
        }

    def clear_cache(self):
        """캐시 강제 초기화"""
        self._constraints_cache = None
        self._cache_timestamp = None