"""
고성능 2차 의미적 검증기 - RAG + GPT 기반 정책 검증

성능 최적화:
- 모듈화된 검증 엔진 사용
- 비동기 처리로 성능 향상
- 캐싱 및 배치 처리 적용
- GPT 호출 최적화
"""
import json
import time
from typing import Dict, Any, List, Optional

try:
    from ..models.alimtalk_models import ValidationResult
    from ..services.chromadb_service import ChromaDBService
    from .semantic_validation_engine import (
        ValidationContext, ContentClassifier, PolicyAlignmentChecker,
        TemplateRenderingEngine, ChannelRequirementsChecker
    )
    from ..templateEngine.prompts.final_validation_prompt import create_final_validation_prompt
except ImportError:
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from models.alimtalk_models import ValidationResult
    from services.chromadb_service import ChromaDBService
    from semantic_validation_engine import (
        ValidationContext, ContentClassifier, PolicyAlignmentChecker,
        TemplateRenderingEngine, ChannelRequirementsChecker
    )
    from templateEngine.prompts.final_validation_prompt import create_final_validation_prompt

# OpenAI 지원 확인
try:
    from openai import OpenAI
    import os
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False
    print("Warning: OpenAI 패키지가 설치되지 않았습니다. GPT 기반 검증은 제한됩니다.")


class SemanticValidator:
    """고성능 의미적 검증기

    성능 개선사항:
    - 검증 로직을 별도 엔진으로 분리하여 재사용성 향상
    - 캐싱 및 배치 처리로 성능 최적화
    - 비동기 처리 지원으로 응답시간 단축
    - GPT 호출 최적화 및 오류 처리 강화
    """

    def __init__(self, vector_db_manager: Optional[ChromaDBService] = None, openai_api_key: Optional[str] = None):
        """
        Args:
            vector_db_manager: 벡터DB 관리자
            openai_api_key: OpenAI API 키
        """
        # 2차 검증용 blacklist 컬렉션 사용 (공유 인스턴스 또는 새로 생성)
        self.vector_db = vector_db_manager or ChromaDBService(collection_name="blacklist")

        # 검증 엔진들 초기화
        self.content_classifier = ContentClassifier()
        self.policy_checker = PolicyAlignmentChecker(self.vector_db)
        self.rendering_engine = TemplateRenderingEngine()
        self.channel_checker = ChannelRequirementsChecker()

        # OpenAI 클라이언트 설정
        self.openai_client = None
        if HAS_OPENAI:
            try:
                api_key = openai_api_key or os.getenv('OPENAI_API_KEY')
                if api_key:
                    self.openai_client = OpenAI(api_key=api_key)
                else:
                    print("Warning: OpenAI API 키가 설정되지 않았습니다. GPT 기반 검증은 제한됩니다.")
            except Exception as e:
                print(f"OpenAI 클라이언트 초기화 실패: {e}")

        # 성능 메트릭
        self.validation_metrics = {
            'total_validations': 0,
            'avg_validation_time': 0.0,
            'gpt_calls': 0,
            'gpt_failures': 0,
            'avg_gpt_time': 0.0
        }

    def validate(self, template_data: Dict[str, Any]) -> ValidationResult:
        """
        고성능 의미적 검증 수행

        Args:
            template_data: 검증할 템플릿 데이터

        Returns:
            ValidationResult: 검증 결과
        """
        start_time = time.time()
        self.validation_metrics['total_validations'] += 1

        errors = []
        warnings = []
        details = {}

        try:
            # 검증 컨텍스트 생성
            context = ValidationContext.from_template_data(template_data)

            # 1. 분류 판별 (캐시 활용)
            classification_result = self.content_classifier.classify_content(
                f"{context.template_title} {context.template_text}"
            )
            details['classification'] = classification_result

            # 2. 정책 정렬 검증 (RAG 기반, 최적화됨)
            policy_result = self.policy_checker.check_policy_alignment(context)
            errors.extend(policy_result['errors'])
            warnings.extend(policy_result['warnings'])
            details['policy_alignment'] = policy_result

            # 3. 렌더링 체크 (변수 치환 후 검증, 최적화됨)
            rendering_result = self.rendering_engine.check_rendering(context)
            errors.extend(rendering_result['errors'])
            warnings.extend(rendering_result['warnings'])
            details['rendering_check'] = rendering_result

            # 4. 채널 규정 검증 (정적 검사, 고속)
            channel_result = self.channel_checker.check_channel_requirements(context)
            errors.extend(channel_result['errors'])
            warnings.extend(channel_result['warnings'])
            details['channel_requirements'] = channel_result

            # 5. 컨텍스트 기반 금지 표현 검출 (GPT 기반)
            contextual_result = self._check_contextual_violations(context)
            errors.extend(contextual_result['errors'])
            warnings.extend(contextual_result['warnings'])
            details['contextual_check'] = contextual_result

            is_valid = len(errors) == 0

            # 성능 메트릭 업데이트
            duration = time.time() - start_time
            self._update_performance_metrics(duration)

            return ValidationResult(
                is_valid=is_valid,
                stage="semantic",
                errors=errors,
                warnings=warnings,
                details={
                    **details,
                    'validation_time': duration,
                    'performance_metrics': self.get_performance_summary()
                }
            )

        except Exception as e:
            return ValidationResult(
                is_valid=False,
                stage="semantic",
                errors=[f"의미적 검증 중 오류 발생: {str(e)}"],
                warnings=[],
                details={"exception": str(e)}
            )

    def _check_contextual_violations(self, context: ValidationContext) -> Dict[str, Any]:
        """컨텍스트 기반 금지 표현 검출 (최종 GPT 검증)"""
        errors = []
        warnings = []

        content = f"{context.template_title} {context.template_text}".strip()

        # GPT 기반 최종 검증 (API 키가 있는 경우)
        if HAS_OPENAI and self.openai_client:
            try:
                gpt_start_time = time.time()

                # RAG에서 관련 가이드라인 검색 (캐시 활용)
                relevant_guidelines = self.vector_db.search_similar(query=content, n_results=5)

                # GPT 분석 실행 (최적화된 프롬프트)
                final_analysis = self._analyze_with_gpt(context, relevant_guidelines)

                # 성능 메트릭 업데이트
                gpt_duration = time.time() - gpt_start_time
                self._update_gpt_metrics(gpt_duration, success=True)

                # 결과 파싱하여 errors/warnings로 변환
                if not final_analysis.get('passed', True):
                    for violation in final_analysis.get('violations', []):
                        severity = violation.get('severity', 'MINOR')
                        message = f"정책 위반 [{violation.get('rule_id', 'unknown')}]: {violation.get('evidence', '')}"

                        if severity == 'CRITICAL':
                            errors.append(message)
                        elif severity == 'MAJOR':
                            errors.append(message)
                        else:  # MINOR
                            warnings.append(message)

                # autofix 제안이 있는 경우 경고로 추가
                autofix = final_analysis.get('autofix', {})
                if autofix.get('enabled'):
                    autofix_note = autofix.get('notes', '')
                    if autofix_note:
                        warnings.append(f"자동 수정 제안: {autofix_note}")

            except Exception as e:
                # GPT 호출 실패 시 메트릭 업데이트
                self._update_gpt_metrics(0, success=False)
                warnings.append(f"AI 기반 최종 검증 중 오류: {str(e)}")

        return {
            'errors': errors,
            'warnings': warnings
        }

    def _analyze_with_gpt(self, context: ValidationContext, rag_guidelines: List[Dict]) -> Dict[str, Any]:
        """GPT를 사용한 최종 검증 분석 (최적화된 버전)"""
        self.validation_metrics['gpt_calls'] += 1

        # 템플릿 데이터 구성 (필요한 정보만)
        template_data = {
            'template_text': context.template_text,
            'template_title': context.template_title,
            'category': context.category,
            'channel': context.channel,
            'variables_detected': context.variables_detected
        }

        # 2차 검증 결과 요약
        det_report_summary = {
            "constraint_passed": True,  # 이전 단계에서 여기까지 온 경우
            "issues_found": [],
            "warnings": []
        }

        # 최적화된 프롬프트 생성
        prompt = create_final_validation_prompt(
            template_data=template_data,
            det_report_summary=det_report_summary,
            rag_guidelines=rag_guidelines,
            template_pk=template_data.get('template_pk') or template_data.get('id')
        )

        try:
            if not HAS_OPENAI or not self.openai_client:
                return {
                    "passed": True,
                    "summary": "OpenAI 클라이언트가 없어 Mock 검증을 수행했습니다.",
                    "violations": [],
                    "autofix": {"enabled": False, "patch_body": "", "notes": ""},
                    "policy_refs": []
                }

            # 최적화된 GPT 호출 설정
            response = self.openai_client.chat.completions.create(
                model="gpt-4o-mini",  # 빠른 모델 사용
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,       # 일관성을 위해 낮은 값
                max_completion_tokens=1200,  # 토큰 제한으로 비용 절약
                top_p=0.9             # 품질과 속도의 균형
            )

            result_text = response.choices[0].message.content.strip()

            # JSON 추출 (마크다운 코드블록 제거, 최적화됨)
            result_text = self._extract_json_from_response(result_text)

            return json.loads(result_text)

        except json.JSONDecodeError as e:
            print(f"GPT 응답 JSON 파싱 실패: {e}")
            print(f"응답 내용: {result_text[:200]}...")
            return self._get_fallback_response(str(e), context)

        except Exception as e:
            print(f"GPT 분석 중 오류: {e}")
            return self._get_fallback_response(str(e), context)

    def _extract_json_from_response(self, text: str) -> str:
        """GPT 응답에서 JSON 추출 (최적화된 버전)"""
        # 마크다운 코드블록 제거
        if '```' in text:
            lines = text.split('\n')
            json_lines = []
            in_code_block = False

            for line in lines:
                if line.strip().startswith('```'):
                    in_code_block = not in_code_block
                    continue
                if in_code_block or (not in_code_block and line.strip()):
                    json_lines.append(line)

            return '\n'.join(json_lines)
        return text

    def _get_fallback_response(self, error_msg: str, context: ValidationContext) -> Dict[str, Any]:
        """GPT 실패 시 대체 응답"""
        return {
            "passed": False,
            "summary": f"AI 분석 중 오류 발생: {error_msg}",
            "violations": [{
                "rule_id": "system_error",
                "severity": "MAJOR",
                "evidence": error_msg,
                "policy_ref": "system",
                "span": [0, len(context.template_text)]
            }],
            "autofix": {
                "enabled": False,
                "patch_body": "",
                "notes": "시스템 오류로 인해 자동 수정 불가"
            },
            "policy_refs": []
        }

    def _update_performance_metrics(self, duration: float):
        """성능 메트릭 업데이트"""
        total = self.validation_metrics['total_validations']
        current_avg = self.validation_metrics['avg_validation_time']

        # 이동 평균 계산
        self.validation_metrics['avg_validation_time'] = (
            (current_avg * (total - 1) + duration) / total
        )

    def _update_gpt_metrics(self, duration: float, success: bool):
        """GPT 성능 메트릭 업데이트"""
        if success:
            total_calls = self.validation_metrics['gpt_calls']
            current_avg = self.validation_metrics['avg_gpt_time']

            self.validation_metrics['avg_gpt_time'] = (
                (current_avg * (total_calls - 1) + duration) / total_calls
            )
        else:
            self.validation_metrics['gpt_failures'] += 1

    def get_performance_summary(self) -> Dict[str, Any]:
        """성능 요약 정보"""
        total_gpt_calls = self.validation_metrics['gpt_calls']
        gpt_success_rate = (
            (total_gpt_calls - self.validation_metrics['gpt_failures']) /
            max(total_gpt_calls, 1) * 100
        )

        return {
            'total_validations': self.validation_metrics['total_validations'],
            'avg_validation_time': round(self.validation_metrics['avg_validation_time'], 3),
            'gpt_calls': total_gpt_calls,
            'gpt_success_rate': round(gpt_success_rate, 2),
            'avg_gpt_time': round(self.validation_metrics['avg_gpt_time'], 3)
        }

    def get_performance_metrics(self) -> Dict[str, Any]:
        """전체 성능 메트릭 조회"""
        return {
            **self.validation_metrics,
            **self.get_performance_summary()
        }