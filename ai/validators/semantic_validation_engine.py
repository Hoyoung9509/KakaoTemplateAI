"""
의미적 검증 엔진 - 고성능 RAG 기반 정책 검증 시스템

성능 최적화:
- 검증 로직 모듈화 및 재사용성 향상
- 캐싱 및 배치 처리로 성능 최적화
- 템플릿 렌더링 엔진 분리
- GPT 분석 로직 최적화
"""
import asyncio
import json
import time
from typing import Dict, Any, List, Optional, Tuple
from functools import lru_cache
from dataclasses import dataclass
from jinja2 import Template

try:
    from ..models.alimtalk_models import CategoryType
    from ..services.chromadb_service import ChromaDBService
    from .variable_pattern_utils import VariablePatternProcessor
except ImportError:
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from models.alimtalk_models import CategoryType
    from services.chromadb_service import ChromaDBService
    from variable_pattern_utils import VariablePatternProcessor


@dataclass
class ValidationContext:
    """검증 컨텍스트 - 검증에 필요한 모든 정보를 담는 구조체"""
    template_text: str
    template_title: str
    category: str
    channel: str
    variables_detected: Dict[str, Any]
    buttons: List[Dict[str, Any]]

    @classmethod
    def from_template_data(cls, template_data: Dict[str, Any]) -> 'ValidationContext':
        """템플릿 데이터로부터 검증 컨텍스트 생성"""
        return cls(
            template_text=template_data.get('template_text', ''),
            template_title=template_data.get('template_title', template_data.get('title', '')),
            category=template_data.get('category', ''),
            channel=template_data.get('channel', ''),
            variables_detected=template_data.get('variables_detected', {}),
            buttons=template_data.get('buttons', [])
        )


class ContentClassifier:
    """컨텐츠 분류기 - 고성능 메시지 유형 분류"""

    # 클래스 레벨 상수로 성능 최적화
    TRANSACTION_KEYWORDS = frozenset([
        '주문', '결제', '배송', '구매', '거래', '승인', '완료', '확인',
        '발송', '도착', '픽업', '예약', '취소', '환불', '교환'
    ])

    MARKETING_KEYWORDS = frozenset([
        '할인', '이벤트', '프로모션', '특가', '세일', '쿠폰',
        '무료', '혜택', '선착순', '당첨', '기회', '마지막'
    ])

    @classmethod
    @lru_cache(maxsize=256)
    def classify_content(cls, content: str) -> Dict[str, Any]:
        """컨텐츠 분류 (캐시 적용)"""
        content_lower = content.lower()

        # 효율적인 키워드 매칭
        transaction_score = sum(1 for keyword in cls.TRANSACTION_KEYWORDS if keyword in content_lower)
        marketing_score = sum(1 for keyword in cls.MARKETING_KEYWORDS if keyword in content_lower)

        total_score = transaction_score + marketing_score + 1  # 0으로 나누기 방지

        # 분류 결정 로직 최적화
        if transaction_score > marketing_score and transaction_score > 0:
            predicted_category = CategoryType.TRANSACTION
            confidence = transaction_score / total_score
        elif marketing_score > transaction_score and marketing_score > 0:
            predicted_category = CategoryType.MARKETING
            confidence = marketing_score / total_score
        elif transaction_score == marketing_score and transaction_score > 0:
            predicted_category = CategoryType.MIXED
            confidence = 0.5
        else:
            predicted_category = CategoryType.REVIEW
            confidence = 0.0

        return {
            'predicted_category': predicted_category.value,
            'confidence': confidence,
            'transaction_score': transaction_score,
            'marketing_score': marketing_score,
            'needs_manual_review': confidence < 0.7
        }


class PolicyAlignmentChecker:
    """정책 정렬 검사기 - RAG 기반 가이드라인 검증"""

    def __init__(self, vector_db: ChromaDBService):
        self.vector_db = vector_db
        self.guideline_cache = {}
        self.cache_ttl = 600  # 10분 TTL

    def check_policy_alignment(self, context: ValidationContext) -> Dict[str, Any]:
        """정책 정렬 검증 (최적화된 RAG)"""
        errors = []
        warnings = []

        content = f"{context.template_title} {context.template_text}".strip()

        # 관련 가이드라인 검색 (캐시 활용)
        relevant_guidelines = self._get_relevant_guidelines(content)

        alignment_score = 0
        violated_guidelines = []

        for guideline in relevant_guidelines:
            if guideline['similarity'] > 0.7:  # 높은 유사도만 검사
                violation_check = self._check_guideline_violation(
                    context, guideline['content'], guideline['metadata']
                )

                if violation_check['violated']:
                    violated_guidelines.append({
                        'guideline': guideline['content'][:100] + '...',  # 요약
                        'reason': violation_check['reason'],
                        'severity': guideline['metadata'].get('priority', 'medium')
                    })
                else:
                    alignment_score += guideline['similarity']

        # 위반 사항을 오류/경고로 분류
        for violation in violated_guidelines:
            severity = violation['severity']
            message = f"가이드라인 위반: {violation['reason']}"

            if severity in ['critical', 'high']:
                errors.append(message)
            else:
                warnings.append(message)

        return {
            'errors': errors,
            'warnings': warnings,
            'alignment_score': alignment_score / len(relevant_guidelines) if relevant_guidelines else 0,
            'relevant_guidelines_count': len(relevant_guidelines),
            'violated_guidelines': violated_guidelines
        }

    @lru_cache(maxsize=64)
    def _get_relevant_guidelines(self, content: str) -> List[Dict[str, Any]]:
        """관련 가이드라인 검색 (캐시 적용)"""
        try:
            return self.vector_db.search_similar(query=content, n_results=10)
        except Exception as e:
            print(f"가이드라인 검색 실패: {e}")
            return []

    def _check_guideline_violation(self, context: ValidationContext, guideline: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """개별 가이드라인 위반 검사 (최적화된 버전)"""
        category = metadata.get('category', 'general')

        # 카테고리별 특화 검사 (함수 포인터 사용으로 성능 최적화)
        checker_map = {
            'length': self._check_length_violation,
            'content': self._check_content_violation,
            'marketing': self._check_marketing_violation,
            'privacy': self._check_privacy_violation,
            'financial': self._check_financial_violation,
            'medical': self._check_medical_violation,
        }

        checker = checker_map.get(category)
        if checker:
            return checker(context, guideline)
        else:
            return {'violated': False, 'reason': ''}

    def _check_length_violation(self, context: ValidationContext, guideline: str) -> Dict[str, Any]:
        """길이 관련 가이드라인 검사"""
        if '1000자' in guideline and len(context.template_text) > 1000:
            return {
                'violated': True,
                'reason': f'본문이 1000자를 초과했습니다 (현재: {len(context.template_text)}자)'
            }
        return {'violated': False, 'reason': ''}

    def _check_content_violation(self, context: ValidationContext, guideline: str) -> Dict[str, Any]:
        """내용 관련 가이드라인 검사"""
        if '거래성' in guideline and '마케팅 용어' in guideline:
            marketing_terms = ['할인', '이벤트', '프로모션', '특가']
            found_terms = [term for term in marketing_terms if term in context.template_text]
            if found_terms:
                return {
                    'violated': True,
                    'reason': f'거래성 알림톡에 마케팅 용어가 포함되어 있습니다: {", ".join(found_terms)}'
                }
        return {'violated': False, 'reason': ''}

    def _check_marketing_violation(self, context: ValidationContext, guideline: str) -> Dict[str, Any]:
        """마케팅 관련 가이드라인 검사"""
        if '광고' in guideline:
            content = context.template_text
            if '(광고)' not in content and '광고' not in content:
                return {
                    'violated': True,
                    'reason': '마케팅 알림톡에 광고 표기가 없습니다'
                }
        return {'violated': False, 'reason': ''}

    def _check_privacy_violation(self, context: ValidationContext, guideline: str) -> Dict[str, Any]:
        """개인정보 관련 가이드라인 검사 (정규식 캐시 활용)"""
        import re

        # 컴파일된 정규식 캐시
        if not hasattr(self, '_privacy_patterns'):
            self._privacy_patterns = [
                re.compile(r'\d{6}-\d{7}'),       # 주민번호
                re.compile(r'\d{4}-\d{4}-\d{4}-\d{4}'),  # 카드번호
                re.compile(r'\d{3}-\d{2,3}-\d{6}'),      # 계좌번호
            ]

        for pattern in self._privacy_patterns:
            if pattern.search(context.template_text):
                return {
                    'violated': True,
                    'reason': '개인정보가 포함된 것으로 의심됩니다'
                }
        return {'violated': False, 'reason': ''}

    def _check_financial_violation(self, context: ValidationContext, guideline: str) -> Dict[str, Any]:
        """금융 관련 가이드라인 검사"""
        risky_terms = ['100% 보장', '무조건', '반드시', '확실한 수익']
        found_terms = [term for term in risky_terms if term in context.template_text]
        if found_terms:
            return {
                'violated': True,
                'reason': f'금융 관련 과장 표현이 포함되어 있습니다: {", ".join(found_terms)}'
            }
        return {'violated': False, 'reason': ''}

    def _check_medical_violation(self, context: ValidationContext, guideline: str) -> Dict[str, Any]:
        """의료 관련 가이드라인 검사"""
        medical_claims = ['치료', '완치', '100% 효과', '즉시 개선']
        found_claims = [claim for claim in medical_claims if claim in context.template_text]
        if found_claims:
            return {
                'violated': True,
                'reason': f'의료 관련 단정적 표현이 포함되어 있습니다: {", ".join(found_claims)}'
            }
        return {'violated': False, 'reason': ''}


class TemplateRenderingEngine:
    """템플릿 렌더링 엔진 - 변수 치환 및 검증"""

    def __init__(self):
        self.variable_processor = VariablePatternProcessor()
        # URL 유효성 검사 정규식 컴파일
        import re
        self.url_pattern = re.compile(
            r'^https?://'  # http:// or https://
            r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
            r'localhost|'  # localhost...
            r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
            r'(?::\d+)?'  # optional port
            r'(?:/?|[/?]\S+)$', re.IGNORECASE)

    def check_rendering(self, context: ValidationContext) -> Dict[str, Any]:
        """렌더링 체크 (변수 치환 후 검증)"""
        errors = []
        warnings = []

        try:
            # 템플릿 렌더링 수행
            rendered_template = self._render_template(context)

            # 치환 후 길이 검사
            if 'template_text' in rendered_template:
                rendered_text = rendered_template['template_text']
                if len(rendered_text) > 1000:
                    errors.append(f"변수 치환 후 본문이 1000자를 초과합니다 (현재: {len(rendered_text)}자)")

                # 치환되지 않은 변수 확인
                unresolved_vars = self._find_unresolved_variables(rendered_text)
                for var in unresolved_vars:
                    errors.append(f"변수 '{var}'가 치환되지 않았습니다.")

            # 변수 값 검증 (최적화된 순회)
            for var_name, var_value in context.variables_detected.items():
                var_str = str(var_value).strip()
                if not var_str:
                    errors.append(f"변수 '{var_name}'의 값이 비어있습니다.")
                elif len(var_str) > 200:
                    warnings.append(f"변수 '{var_name}'의 값이 너무 깁니다 (200자 초과).")
                elif self._contains_sensitive_info(var_str):
                    errors.append(f"변수 '{var_name}'에 민감한 정보가 포함되어 있습니다.")

            # 치환 후 URL 유효성 검사
            if 'buttons' in rendered_template and rendered_template['buttons']:
                for i, button in enumerate(rendered_template['buttons']):
                    for url_field in ['url_mobile', 'url_pc']:
                        if url_field in button and button[url_field]:
                            if not self._is_valid_url(button[url_field]):
                                errors.append(f"버튼 {i+1}의 {url_field}이 유효하지 않습니다: {button[url_field]}")

            return {
                'errors': errors,
                'warnings': warnings,
                'rendered_template': rendered_template
            }

        except Exception as e:
            return {
                'errors': [f"템플릿 렌더링 중 오류: {str(e)}"],
                'warnings': [],
                'rendered_template': None
            }

    def _render_template(self, context: ValidationContext) -> Dict[str, Any]:
        """변수 치환을 통한 템플릿 렌더링 (최적화된 버전)"""
        variables = context.variables_detected
        rendered = {
            'template_text': context.template_text,
            'template_title': context.template_title,
            'buttons': context.buttons.copy() if context.buttons else []
        }

        # 표준 형식으로 변환 후 렌더링
        def convert_and_render(text: str) -> str:
            if not text:
                return text
            # 표준 Jinja2 형식으로 변환
            standardized = self.variable_processor.convert_to_standard_format(text, 'double_brace')
            template = Template(standardized)
            return template.render(**variables)

        # 각 필드 렌더링
        rendered['template_text'] = convert_and_render(context.template_text)
        rendered['template_title'] = convert_and_render(context.template_title)

        # 버튼 URL 렌더링
        for button in rendered['buttons']:
            for url_field in ['url_mobile', 'url_pc']:
                if url_field in button and button[url_field]:
                    button[url_field] = convert_and_render(button[url_field])

        return rendered

    def _find_unresolved_variables(self, text: str) -> List[str]:
        """치환되지 않은 변수 찾기 (최적화된 버전)"""
        variables, _ = self.variable_processor.extract_all_variables(text)
        return variables

    def _is_valid_url(self, url: str) -> bool:
        """URL 유효성 검사 (컴파일된 정규식 사용)"""
        return self.url_pattern.match(url) is not None

    @lru_cache(maxsize=128)
    def _contains_sensitive_info(self, text: str) -> bool:
        """민감한 정보 포함 여부 검사 (캐시 적용)"""
        import re

        # 컴파일된 정규식 캐시
        if not hasattr(self, '_sensitive_patterns'):
            self._sensitive_patterns = [
                re.compile(r'\d{3}-\d{4}-\d{4}'),    # 전화번호
                re.compile(r'\d{6}-\d{7}'),          # 주민등록번호
                re.compile(r'\d{4}-\d{2}-\d{2}'),    # 생년월일
                re.compile(r'[가-힣]{2,4}님'),       # 개인명
                re.compile(r'[가-힣]{2,4}고객'),     # 고객명
            ]

        for pattern in self._sensitive_patterns:
            if pattern.search(text):
                return True

        return False


class ChannelRequirementsChecker:
    """채널 규정 검사기 - 알림톡/친구톡 규정 준수 검증"""

    @staticmethod
    def check_channel_requirements(context: ValidationContext) -> Dict[str, Any]:
        """채널 규정에 따른 필수 태그/고지문 확인"""
        errors = []
        warnings = []

        # 마케팅 알림톡 광고 표기 검사
        if context.category == 'marketing' or context.channel == 'friendtalk':
            if '(광고)' not in context.template_text and '광고' not in context.template_text:
                errors.append("마케팅성 메시지에는 '(광고)' 표기가 필요합니다")

        # 수신거부 안내 검사 (마케팅의 경우)
        if context.category == 'marketing':
            unsubscribe_patterns = ['수신거부', '거부', '080']
            if not any(pattern in context.template_text for pattern in unsubscribe_patterns):
                warnings.append("마케팅 메시지에는 수신거부 안내를 포함하는 것을 권장합니다")

        return {
            'errors': errors,
            'warnings': warnings
        }