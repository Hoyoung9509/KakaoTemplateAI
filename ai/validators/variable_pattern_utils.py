"""
변수 패턴 처리 유틸리티 - 성능 최적화 및 표준화
"""
import re
from typing import List, Set, Dict, Tuple
from functools import lru_cache


class VariablePatternProcessor:
    """고성능 변수 패턴 처리기

    성능 최적화:
    - 컴파일된 정규표현식 재사용
    - LRU 캐시로 중복 패턴 처리 최적화
    - 단일 패스로 모든 변수 형식 감지
    """

    # 컴파일된 정규표현식 (모듈 레벨에서 한 번만 컴파일)
    VARIABLE_PATTERNS = {
        'single_brace': re.compile(r'(?<!\{)\{([^}]+)\}(?!\})'),  # {변수명}
        'hash_brace': re.compile(r'#\{([^}]+)\}'),               # #{변수명}
        'double_brace': re.compile(r'\{\{([^}]+)\}\}'),          # {{변수명}}
        'all_variables': re.compile(r'(?:#?\{\{?[^}]+\}?\})'),   # 모든 변수 패턴
    }

    # 유효한 변수명 패턴 (한글, 영문, 숫자, 언더스코어)
    VALID_VARIABLE_NAME = re.compile(r'^[가-힣a-zA-Z0-9_]+$')

    @classmethod
    @lru_cache(maxsize=128)
    def extract_all_variables(cls, text: str) -> Tuple[List[str], Dict[str, List[str]]]:
        """
        텍스트에서 모든 변수를 한 번에 추출 (캐시 적용)

        Args:
            text: 분석할 텍스트

        Returns:
            Tuple[전체 변수 리스트, 패턴별 변수 딕셔너리]
        """
        if not text:
            return [], {}

        all_variables = []
        variables_by_pattern = {
            'single_brace': [],
            'hash_brace': [],
            'double_brace': []
        }

        # 각 패턴별로 변수 추출
        for pattern_name, pattern in cls.VARIABLE_PATTERNS.items():
            if pattern_name == 'all_variables':
                continue

            matches = pattern.findall(text)
            if matches:
                variables_by_pattern[pattern_name] = matches
                all_variables.extend(matches)

        # 중복 제거하되 순서 유지
        unique_variables = []
        seen = set()
        for var in all_variables:
            if var not in seen:
                unique_variables.append(var)
                seen.add(var)

        return unique_variables, variables_by_pattern

    @classmethod
    @lru_cache(maxsize=128)
    def validate_variable_names(cls, variables: Tuple[str, ...]) -> Tuple[List[str], List[str]]:
        """
        변수명 유효성 검사 (캐시 적용)

        Args:
            variables: 검사할 변수명 튜플

        Returns:
            Tuple[유효한 변수 리스트, 유효하지 않은 변수 리스트]
        """
        valid_vars = []
        invalid_vars = []

        for var in variables:
            var_clean = var.strip()
            if cls.VALID_VARIABLE_NAME.match(var_clean):
                valid_vars.append(var_clean)
            else:
                invalid_vars.append(var_clean)

        return valid_vars, invalid_vars

    @classmethod
    def convert_to_standard_format(cls, text: str, target_format: str = 'double_brace') -> str:
        """
        변수를 표준 형식으로 변환

        Args:
            text: 변환할 텍스트
            target_format: 목표 형식 ('single_brace', 'hash_brace', 'double_brace')

        Returns:
            변환된 텍스트
        """
        if target_format == 'double_brace':
            # #{변수명} -> {{변수명}}
            text = cls.VARIABLE_PATTERNS['hash_brace'].sub(r'{{\1}}', text)
            # {변수명} -> {{변수명}} (이미 {{변수명}} 형태가 아닌 경우만)
            text = cls.VARIABLE_PATTERNS['single_brace'].sub(r'{{\1}}', text)

        elif target_format == 'hash_brace':
            # {{변수명}} -> #{변수명}
            text = cls.VARIABLE_PATTERNS['double_brace'].sub(r'#{\1}', text)
            # {변수명} -> #{변수명}
            text = cls.VARIABLE_PATTERNS['single_brace'].sub(r'#{\1}', text)

        elif target_format == 'single_brace':
            # {{변수명}} -> {변수명}
            text = cls.VARIABLE_PATTERNS['double_brace'].sub(r'{\1}', text)
            # #{변수명} -> {변수명}
            text = cls.VARIABLE_PATTERNS['hash_brace'].sub(r'{\1}', text)

        return text

    @classmethod
    def get_variable_statistics(cls, text: str) -> Dict[str, any]:
        """
        변수 사용 통계 생성

        Args:
            text: 분석할 텍스트

        Returns:
            변수 통계 정보
        """
        variables, variables_by_pattern = cls.extract_all_variables(text)
        valid_vars, invalid_vars = cls.validate_variable_names(tuple(variables))

        return {
            'total_variables': len(variables),
            'unique_variables': len(set(variables)),
            'valid_variables': len(valid_vars),
            'invalid_variables': len(invalid_vars),
            'patterns_used': {
                pattern: len(vars_list)
                for pattern, vars_list in variables_by_pattern.items()
                if vars_list
            },
            'variable_list': variables,
            'invalid_variable_list': invalid_vars
        }


class ConstraintRuleEngine:
    """제약 조건 규칙 엔진 - 성능 최적화된 규칙 처리"""

    def __init__(self):
        # 컴파일된 규칙 패턴들
        self.rule_patterns = {
            'length_limit': re.compile(r'max[_\s]*length[:\s]*(\d+)', re.IGNORECASE),
            'variable_limit': re.compile(r'max[_\s]*variables[:\s]*(\d+)', re.IGNORECASE),
            'forbidden_words': re.compile(r'forbidden[_\s]*words[:\s]*\[(.*?)\]', re.IGNORECASE),
            'required_keywords': re.compile(r'required[_\s]*keywords[:\s]*\[(.*?)\]', re.IGNORECASE),
        }

        # 기본 제약사항 (하드코딩된 값들을 여기서 관리)
        self.default_constraints = {
            'max_template_length': 1000,
            'max_variables': 10,
            'max_variable_length': 100,
            'forbidden_words': ['광고', '홍보', '마케팅'],
            'required_greetings': ['안녕하세요', '안녕'],
        }

    def extract_constraint_values(self, constraint_content: str) -> Dict[str, any]:
        """제약사항 내용에서 구체적인 값들 추출"""
        values = {}

        # 길이 제한 추출
        length_match = self.rule_patterns['length_limit'].search(constraint_content)
        if length_match:
            values['max_length'] = int(length_match.group(1))

        # 변수 개수 제한 추출
        var_match = self.rule_patterns['variable_limit'].search(constraint_content)
        if var_match:
            values['max_variables'] = int(var_match.group(1))

        # 금지어 추출
        forbidden_match = self.rule_patterns['forbidden_words'].search(constraint_content)
        if forbidden_match:
            words = [w.strip().strip('\'"') for w in forbidden_match.group(1).split(',')]
            values['forbidden_words'] = words

        # 필수 키워드 추출
        required_match = self.rule_patterns['required_keywords'].search(constraint_content)
        if required_match:
            keywords = [k.strip().strip('\'"') for k in required_match.group(1).split(',')]
            values['required_keywords'] = keywords

        return values

    def validate_against_constraint(self, template_data: Dict[str, any],
                                  constraint_content: str,
                                  constraint_metadata: Dict[str, any]) -> Tuple[bool, str]:
        """
        단일 제약사항에 대한 검증

        Returns:
            Tuple[is_valid, violation_message]
        """
        constraint_values = self.extract_constraint_values(constraint_content)
        template_text = template_data.get('template_text', '')

        # 길이 제한 검증
        max_length = constraint_values.get('max_length', self.default_constraints['max_template_length'])
        if len(template_text) > max_length:
            return False, f"템플릿 길이가 제한을 초과했습니다 ({len(template_text)} > {max_length}자)"

        # 변수 개수 제한 검증
        variables, _ = VariablePatternProcessor.extract_all_variables(template_text)
        max_vars = constraint_values.get('max_variables', self.default_constraints['max_variables'])
        if len(variables) > max_vars:
            return False, f"변수 개수가 제한을 초과했습니다 ({len(variables)} > {max_vars}개)"

        # 금지어 검증
        forbidden_words = constraint_values.get('forbidden_words', self.default_constraints['forbidden_words'])
        category = template_data.get('category', '')
        if 'transaction' not in category.lower():  # 거래성이 아닌 경우만 검사
            for word in forbidden_words:
                if word in template_text:
                    return False, f"금지어 '{word}'가 포함되어 있습니다"

        # 필수 키워드 검증
        required_keywords = constraint_values.get('required_keywords', self.default_constraints['required_greetings'])
        if required_keywords and not any(keyword in template_text for keyword in required_keywords):
            return False, f"필수 키워드 중 하나가 포함되어야 합니다: {', '.join(required_keywords)}"

        return True, ""