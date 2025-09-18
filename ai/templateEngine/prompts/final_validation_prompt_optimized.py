"""
최종 검증용 GPT 프롬프트 템플릿 - 고품질 및 성능 최적화

품질 개선사항:
- 문법 오류 및 오타 수정
- 명확하고 구체적인 지시사항
- 구조화된 프롬프트 템플릿
- 예시 기반 학습 강화
- 토큰 효율성 최적화
"""
import json
from typing import Dict, Any, List, Optional
from dataclasses import dataclass


@dataclass
class PromptConfig:
    """프롬프트 설정 클래스"""
    max_rag_docs: int = 5
    max_content_length: int = 200
    include_examples: bool = True
    optimize_tokens: bool = True


class FinalValidationPromptBuilder:
    """고품질 최종 검증 프롬프트 빌더

    개선사항:
    - 명확한 한국어 지시사항
    - 구조화된 출력 스키마
    - 예시 기반 학습 지원
    - 토큰 효율성 최적화
    """

    def __init__(self,
                 template_data: Dict[str, Any],
                 det_report_summary: Dict[str, Any],
                 rag_guidelines: List[Dict[str, Any]],
                 template_pk: Optional[str] = None,
                 config: Optional[PromptConfig] = None):
        self.template_data = template_data
        self.det_report_summary = det_report_summary
        self.rag_guidelines = rag_guidelines
        self.template_pk = template_pk or self._extract_template_id()
        self.config = config or PromptConfig()

    def _extract_template_id(self) -> str:
        """템플릿 ID 추출"""
        return (self.template_data.get('template_pk') or
                self.template_data.get('id') or
                f"TPL_{hash(str(self.template_data)) % 10000:04d}")

    def build(self) -> str:
        """고품질 최종 검증용 프롬프트 생성"""
        # 컴포넌트별로 프롬프트 구성
        system_prompt = self._build_system_prompt()
        template_section = self._build_template_section()
        context_section = self._build_context_section()
        guidelines_section = self._build_guidelines_section()
        schema_section = self._build_schema_section()

        # 예시 포함 여부에 따른 구성
        if self.config.include_examples:
            examples_section = self._build_examples_section()
            return f"""{system_prompt}

{template_section}

{context_section}

{guidelines_section}

{examples_section}

{schema_section}"""
        else:
            return f"""{system_prompt}

{template_section}

{context_section}

{guidelines_section}

{schema_section}"""

    def _build_system_prompt(self) -> str:
        """시스템 프롬프트 구성"""
        return """## 시스템 역할
당신은 카카오 알림톡 최종 검증 전문가입니다.

### 주요 임무
1. 정책 위반 사항을 정확히 식별
2. 위반 정도에 따른 등급 분류 (CRITICAL/MAJOR/MINOR)
3. 실용적인 수정 제안 제공
4. 구조화된 JSON 형식으로 결과 반환

### 검증 기준
- **CRITICAL**: 법적 위험이나 서비스 중단을 야기할 수 있는 위반
- **MAJOR**: 정책에 명백히 위배되는 내용
- **MINOR**: 개선이 권장되는 사항

### 최종 판정 기준
✅ **통과 조건**: CRITICAL 0건 AND MAJOR ≤ 1건
❌ **실패 조건**: CRITICAL ≥ 1건 OR MAJOR ≥ 2건"""

    def _build_template_section(self) -> str:
        """템플릿 섹션 구성"""
        template_content = json.dumps(self.template_data, ensure_ascii=False, indent=2)

        if self.config.optimize_tokens and len(template_content) > 1000:
            # 긴 템플릿의 경우 요약 버전 사용
            simplified_template = {
                'template_pk': self.template_pk,
                'template_text': self.template_data.get('template_text', '')[:500] + '...',
                'category': self.template_data.get('category', ''),
                'variables_count': len(self.template_data.get('variables_detected', {}))
            }
            template_content = json.dumps(simplified_template, ensure_ascii=False, indent=2)

        return f"""## 검증 대상 템플릿
**템플릿 ID**: {self.template_pk}

```json
{template_content}
```"""

    def _build_context_section(self) -> str:
        """컨텍스트 섹션 구성"""
        context_content = json.dumps(self.det_report_summary, ensure_ascii=False, indent=2)

        return f"""## 이전 검증 결과
```json
{context_content}
```"""

    def _build_guidelines_section(self) -> str:
        """가이드라인 섹션 구성"""
        if not self.rag_guidelines:
            return """## 관련 정책 가이드라인
관련 가이드라인이 검색되지 않았습니다. 일반적인 알림톡 정책을 적용하여 검증하세요."""

        guidelines_text = "## 관련 정책 가이드라인\n"

        for i, guideline in enumerate(self.rag_guidelines[:self.config.max_rag_docs]):
            doc_id = f"POL-{i+100:03d}"
            title = guideline.get('title', guideline.get('metadata', {}).get('category', '정책'))
            content = guideline.get('content', '')
            doc_type = guideline.get('metadata', {}).get('type', 'policy')

            # 내용 길이 제한
            if self.config.optimize_tokens and len(content) > self.config.max_content_length:
                content = content[:self.config.max_content_length] + '...'

            guidelines_text += f"""
### [{doc_id}] {title}
- **유형**: {doc_type}
- **내용**: {content}
"""

        return guidelines_text

    def _build_examples_section(self) -> str:
        """예시 섹션 구성"""
        return """## 검증 예시

### 예시 1: CRITICAL 위반 (개인정보 노출)
```json
{
  "passed": false,
  "summary": "개인정보가 직접 노출되어 법적 위험이 있음",
  "violations": [
    {
      "rule_id": "privacy_001",
      "severity": "CRITICAL",
      "evidence": "홍길동님의 주민번호 123456-1234567이 노출됨",
      "policy_ref": "개인정보보호법 제15조",
      "span": [10, 35]
    }
  ],
  "autofix": {
    "enabled": true,
    "patch_body": "고객님의 정보가 안전하게 처리되었습니다",
    "notes": "개인정보를 일반적인 표현으로 대체"
  },
  "policy_refs": ["privacy_001"]
}
```

### 예시 2: MAJOR 위반 (광고 표기 누락)
```json
{
  "passed": false,
  "summary": "마케팅 메시지에 광고 표기가 누락됨",
  "violations": [
    {
      "rule_id": "marketing_001",
      "severity": "MAJOR",
      "evidence": "할인 이벤트 안내에 (광고) 표기 없음",
      "policy_ref": "정보통신망법 제50조",
      "span": [0, 50]
    }
  ],
  "autofix": {
    "enabled": true,
    "patch_body": "(광고) 할인 이벤트 안내",
    "notes": "메시지 앞에 (광고) 표기 추가"
  },
  "policy_refs": ["marketing_001"]
}
```

### 예시 3: 통과 (MINOR 위반만 있음)
```json
{
  "passed": true,
  "summary": "전체적으로 정책에 부합하나 일부 개선 사항 있음",
  "violations": [
    {
      "rule_id": "style_001",
      "severity": "MINOR",
      "evidence": "인사말이 포함되지 않음",
      "policy_ref": "알림톡 작성 가이드",
      "span": [0, 10]
    }
  ],
  "autofix": {
    "enabled": true,
    "patch_body": "안녕하세요. 주문 배송이 완료되었습니다.",
    "notes": "정중한 인사말 추가"
  },
  "policy_refs": ["style_001"]
}
```"""

    def _build_schema_section(self) -> str:
        """출력 스키마 섹션 구성"""
        return """## 출력 형식
**반드시 아래 JSON 스키마에 맞춰 응답하세요. 다른 설명이나 마크다운은 포함하지 마세요.**

```json
{
  "passed": boolean,
  "summary": "검증 결과 요약 (한 문장)",
  "violations": [
    {
      "rule_id": "규칙_식별자",
      "severity": "CRITICAL|MAJOR|MINOR",
      "evidence": "위반 내용의 구체적 증거",
      "policy_ref": "관련 정책 참조",
      "span": [시작위치, 끝위치]
    }
  ],
  "autofix": {
    "enabled": boolean,
    "patch_body": "수정된 템플릿 내용",
    "notes": "수정 사유 및 설명"
  },
  "policy_refs": ["참조된_정책_목록"]
}
```

### 주의사항
1. JSON 형식을 정확히 준수하세요
2. 한국어로 명확하게 작성하세요
3. evidence는 실제 템플릿 내용을 인용하세요
4. span은 문제가 되는 텍스트의 정확한 위치를 지정하세요
5. autofix는 실용적이고 적용 가능한 수정안을 제시하세요

**지금 위 템플릿을 검증하고 JSON 결과를 반환하세요:**"""


def create_final_validation_prompt(
    template_data: Dict[str, Any],
    det_report_summary: Dict[str, Any],
    rag_guidelines: List[Dict[str, Any]],
    template_pk: Optional[str] = None,
    config: Optional[PromptConfig] = None
) -> str:
    """
    고품질 최종 검증용 프롬프트 생성 (기존 함수 호환성 유지)

    Args:
        template_data: 검증할 템플릿 데이터
        det_report_summary: 2차 검증 결과 요약
        rag_guidelines: RAG에서 가져온 가이드라인 목록
        template_pk: 템플릿 Primary Key
        config: 프롬프트 설정

    Returns:
        str: 완성된 프롬프트
    """
    builder = FinalValidationPromptBuilder(
        template_data, det_report_summary, rag_guidelines, template_pk, config
    )
    return builder.build()


class PromptOptimizer:
    """프롬프트 최적화 도구"""

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """토큰 수 추정 (대략적)"""
        # 한국어의 경우 대략적으로 문자 수 * 1.5
        return int(len(text) * 1.2)

    @staticmethod
    def optimize_for_tokens(
        template_data: Dict[str, Any],
        det_report_summary: Dict[str, Any],
        rag_guidelines: List[Dict[str, Any]],
        max_tokens: int = 3000
    ) -> PromptConfig:
        """토큰 제한에 맞춘 설정 최적화"""

        # 기본 프롬프트 토큰 수 추정
        base_tokens = 1500  # 시스템 프롬프트 + 스키마

        # 템플릿 데이터 토큰 수
        template_tokens = PromptOptimizer.estimate_tokens(json.dumps(template_data, ensure_ascii=False))

        # 가이드라인 토큰 수
        guidelines_tokens = sum(
            PromptOptimizer.estimate_tokens(g.get('content', ''))
            for g in rag_guidelines
        )

        available_tokens = max_tokens - base_tokens - template_tokens

        # 설정 최적화
        config = PromptConfig()

        if available_tokens < 500:
            # 토큰이 매우 부족한 경우
            config.max_rag_docs = 2
            config.max_content_length = 100
            config.include_examples = False
            config.optimize_tokens = True
        elif available_tokens < 1000:
            # 토큰이 부족한 경우
            config.max_rag_docs = 3
            config.max_content_length = 150
            config.include_examples = False
            config.optimize_tokens = True
        else:
            # 충분한 토큰이 있는 경우
            config.max_rag_docs = 5
            config.max_content_length = 200
            config.include_examples = True
            config.optimize_tokens = False

        return config


def get_optimized_prompt(
    template_data: Dict[str, Any],
    det_report_summary: Dict[str, Any],
    rag_guidelines: List[Dict[str, Any]],
    template_pk: Optional[str] = None,
    max_tokens: int = 3000
) -> str:
    """토큰 제한을 고려한 최적화된 프롬프트 생성"""

    config = PromptOptimizer.optimize_for_tokens(
        template_data, det_report_summary, rag_guidelines, max_tokens
    )

    return create_final_validation_prompt(
        template_data, det_report_summary, rag_guidelines, template_pk, config
    )


if __name__ == "__main__":
    # 테스트 및 예시
    test_template = {
        "template_pk": "TPL_TEST_001",
        "template_text": "안녕하세요 #{customer_name}님, 주문이 완료되었습니다.",
        "category": "transaction",
        "variables_detected": {"customer_name": "홍길동"}
    }

    test_det_report = {
        "constraint_passed": True,
        "issues_found": [],
        "warnings": []
    }

    test_guidelines = [
        {
            "content": "거래성 알림톡은 광고성 표현을 포함해서는 안됩니다.",
            "title": "거래성 알림톡 가이드",
            "metadata": {"category": "transaction", "type": "policy"}
        }
    ]

    # 일반 프롬프트
    prompt = create_final_validation_prompt(
        test_template, test_det_report, test_guidelines
    )

    print("=== 일반 프롬프트 ===")
    print(f"길이: {len(prompt)} 문자")
    print(f"추정 토큰: {PromptOptimizer.estimate_tokens(prompt)}")

    # 최적화된 프롬프트
    optimized_prompt = get_optimized_prompt(
        test_template, test_det_report, test_guidelines, max_tokens=2000
    )

    print("\n=== 최적화된 프롬프트 ===")
    print(f"길이: {len(optimized_prompt)} 문자")
    print(f"추정 토큰: {PromptOptimizer.estimate_tokens(optimized_prompt)}")