"""
실제 검증 파이프라인과 통합된 상세 모니터링 시스템

기존 검증 파이프라인에 상세 로깅을 통합하여
개발자가 모든 단계를 실시간으로 추적할 수 있도록 함
"""
import sys
import os
import time
import json
from typing import Dict, Any, List, Optional

# 현재 디렉토리를 Python 경로에 추가
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, current_dir)
sys.path.insert(0, parent_dir)

from detailed_logger import detailed_logger

# 모킹된 검증 파이프라인 (실제 파이프라인과 같은 구조)
class IntegratedValidationPipeline:
    """상세 로깅이 통합된 검증 파이프라인"""

    def __init__(self):
        self.logger = detailed_logger

    def validate(self, template_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        전체 검증 프로세스 실행 (상세 로깅 포함)

        실제 검증 과정:
        1. 사전 검증 (입력 데이터 분석)
        2. 1차 제약 검증 (문법, 규칙 검사)
        3. 2차 의미적 검증 (RAG + 정책 검증)
        4. GPT 최종 분석
        5. 결과 생성
        """
        # 검증 세션 시작
        session_id = self.logger.start_validation_session(
            template_text=template_data.get('template_text', ''),
            user_input=template_data.get('user_input', '')
        )

        try:
            # 1단계: 사전 검증
            pre_validation_result = self._run_pre_validation(session_id, template_data)

            # 2단계: 제약 검증
            constraint_result = self._run_constraint_validation(session_id, pre_validation_result)

            # 3단계: 의미적 검증
            semantic_result = self._run_semantic_validation(session_id, constraint_result)

            # 4단계: GPT 최종 분석
            gpt_result = self._run_gpt_analysis(session_id, semantic_result)

            # 5단계: 최종 결과 생성
            final_result = self._generate_final_result(session_id, gpt_result)

            # 검증 세션 완료
            self.logger.complete_validation_session(session_id, final_result)

            return {
                "session_id": session_id,
                "final_result": final_result,
                "pre_validation": pre_validation_result,
                "constraint_result": constraint_result,
                "semantic_result": semantic_result,
                "gpt_result": gpt_result
            }

        except Exception as e:
            # 오류 발생 시 로깅
            self.logger.complete_validation_session(session_id, {
                "is_valid": False,
                "errors": [f"검증 중 오류 발생: {str(e)}"],
                "exception": str(e)
            })
            raise

    def _run_pre_validation(self, session_id: str, template_data: Dict[str, Any]) -> Dict[str, Any]:
        """1단계: 사전 검증 및 입력 데이터 분석"""
        start_time = time.time()

        self.logger.start_step(session_id, "pre_validation", 1, template_data)

        # 실제 검증 로직 시뮬레이션
        template_text = template_data.get('template_text', '')
        user_input = template_data.get('user_input', '')

        # 입력 데이터 분석
        self.logger.log_step_detail(session_id, "pre_validation", "input_analysis", {
            "template_length": len(template_text),
            "user_input_length": len(user_input),
            "character_encoding": "UTF-8",
            "special_characters": [c for c in template_text if not c.isalnum() and not c.isspace()],
            "line_count": template_text.count('\\n') + 1
        })

        # 변수 패턴 감지
        import re
        variable_patterns = {
            'hash_brace': re.findall(r'#\{([^}]+)\}', template_text),
            'double_brace': re.findall(r'\{\{([^}]+)\}\}', template_text),
            'single_brace': re.findall(r'\{([^}]+)\}', template_text)
        }

        detected_variables = []
        for pattern_type, variables in variable_patterns.items():
            detected_variables.extend(variables)

        self.logger.log_step_detail(session_id, "pre_validation", "variable_detection", {
            "patterns_found": variable_patterns,
            "total_variables": len(detected_variables),
            "unique_variables": list(set(detected_variables)),
            "pattern_types_used": [k for k, v in variable_patterns.items() if v]
        })

        # 카테고리 예측
        category_keywords = {
            'transaction': ['주문', '결제', '배송', '완료', '확인'],
            'marketing': ['할인', '이벤트', '특가', '혜택', '프로모션'],
            'notification': ['알림', '공지', '안내', '변경', '업데이트']
        }

        predicted_category = "mixed"
        category_scores = {}

        for category, keywords in category_keywords.items():
            score = sum(1 for keyword in keywords if keyword in template_text)
            category_scores[category] = score

        if category_scores:
            predicted_category = max(category_scores, key=category_scores.get)

        self.logger.log_step_detail(session_id, "pre_validation", "category_prediction", {
            "keyword_analysis": category_scores,
            "predicted_category": predicted_category,
            "confidence": max(category_scores.values()) / len(category_keywords.get(predicted_category, [1]))
        })

        # 기본 검증 체크
        validation_checks = {
            "not_empty": bool(template_text.strip()),
            "within_length_limit": len(template_text) <= 1000,
            "has_valid_encoding": True,  # UTF-8 인코딩 체크
            "no_prohibited_chars": not any(char in template_text for char in ['<', '>', '&']),
            "variables_properly_formatted": len(detected_variables) > 0
        }

        self.logger.log_step_detail(session_id, "pre_validation", "basic_validation", validation_checks)

        # 결과 생성
        result = {
            "is_valid": all(validation_checks.values()),
            "template_text": template_text,
            "normalized_template": template_text.strip(),
            "detected_variables": detected_variables,
            "predicted_category": predicted_category,
            "validation_checks": validation_checks,
            "processing_time": time.time() - start_time
        }

        errors = []
        warnings = []

        if not validation_checks["not_empty"]:
            errors.append("템플릿 텍스트가 비어있습니다")
        if not validation_checks["within_length_limit"]:
            errors.append("템플릿 길이가 제한을 초과했습니다")
        if not validation_checks["variables_properly_formatted"]:
            warnings.append("변수가 감지되지 않았습니다")

        self.logger.complete_step(session_id, "pre_validation", result,
                                errors=errors, warnings=warnings)

        return result

    def _run_constraint_validation(self, session_id: str, pre_result: Dict[str, Any]) -> Dict[str, Any]:
        """2단계: 제약 검증 (문법, 규칙 검사)"""
        start_time = time.time()

        input_data = {
            "template_text": pre_result.get("normalized_template", ""),
            "detected_variables": pre_result.get("detected_variables", []),
            "category": pre_result.get("predicted_category", "mixed")
        }

        self.logger.start_step(session_id, "constraint_validation", 2, input_data)

        template_text = input_data["template_text"]
        variables = input_data["detected_variables"]
        category = input_data["category"]

        # 규칙 기반 검증
        rule_checks = {}

        # 1. 길이 제한 검사
        rule_checks["length_limit"] = {
            "rule": "템플릿 길이는 1000자 이하여야 함",
            "passed": len(template_text) <= 1000,
            "current_length": len(template_text),
            "limit": 1000
        }

        # 2. 변수 형식 검사
        import re
        valid_variable_pattern = re.compile(r'^[a-zA-Z_][a-zA-Z0-9_]*$')
        invalid_variables = [var for var in variables if not valid_variable_pattern.match(var)]

        rule_checks["variable_format"] = {
            "rule": "변수명은 영문자와 숫자, 언더스코어만 사용 가능",
            "passed": len(invalid_variables) == 0,
            "invalid_variables": invalid_variables,
            "total_variables": len(variables)
        }

        # 3. 금지어 검사
        prohibited_words = ["도박", "대출", "투자", "성인", "마약"]
        found_prohibited = [word for word in prohibited_words if word in template_text]

        rule_checks["prohibited_words"] = {
            "rule": "금지어가 포함되지 않아야 함",
            "passed": len(found_prohibited) == 0,
            "found_words": found_prohibited,
            "checked_words": prohibited_words
        }

        # 4. 카테고리별 규칙 검사
        if category == "transaction":
            # 거래성 메시지 규칙
            required_elements = ["고객", "주문", "완료"]  # 예시
            has_required = [elem for elem in required_elements if elem in template_text]

            rule_checks["transaction_elements"] = {
                "rule": "거래성 메시지에 필요한 요소 포함",
                "passed": len(has_required) >= 1,
                "required_elements": required_elements,
                "found_elements": has_required
            }

        self.logger.log_constraint_validation_detail(session_id, rule_checks,
            pattern_matches={
                "variables": variables,
                "special_chars": list(set(re.findall(r'[^a-zA-Z0-9가-힣\\s]', template_text))),
                "korean_chars": len(re.findall(r'[가-힣]', template_text)),
                "english_chars": len(re.findall(r'[a-zA-Z]', template_text))
            },
            variable_analysis={
                "total_variables": len(variables),
                "unique_variables": len(set(variables)),
                "variable_types": {
                    "customer_info": [v for v in variables if "customer" in v or "name" in v],
                    "order_info": [v for v in variables if "order" in v or "product" in v],
                    "date_info": [v for v in variables if "date" in v or "time" in v]
                }
            }
        )

        # 패턴 매칭 검사
        pattern_analysis = self._analyze_patterns(template_text)
        self.logger.log_step_detail(session_id, "constraint_validation", "pattern_analysis", pattern_analysis)

        # 구조 분석
        structure_analysis = self._analyze_structure(template_text)
        self.logger.log_step_detail(session_id, "constraint_validation", "structure_analysis", structure_analysis)

        # 결과 생성
        all_rules_passed = all(check["passed"] for check in rule_checks.values())

        result = {
            "is_valid": all_rules_passed,
            "rule_checks": rule_checks,
            "pattern_analysis": pattern_analysis,
            "structure_analysis": structure_analysis,
            "processing_time": time.time() - start_time
        }

        errors = []
        warnings = []

        for rule_name, check in rule_checks.items():
            if not check["passed"]:
                errors.append(f"{rule_name}: {check['rule']}")

        self.logger.complete_step(session_id, "constraint_validation", result,
                                errors=errors, warnings=warnings)

        return result

    def _run_semantic_validation(self, session_id: str, constraint_result: Dict[str, Any]) -> Dict[str, Any]:
        """3단계: 의미적 검증 (RAG + 정책 검증)"""
        start_time = time.time()

        input_data = {
            "template_text": constraint_result.get("template_text", ""),
            "is_constraint_valid": constraint_result.get("is_valid", False),
            "detected_patterns": constraint_result.get("pattern_analysis", {})
        }

        self.logger.start_step(session_id, "semantic_validation", 3, input_data)

        template_text = input_data["template_text"]

        # RAG 검색 시뮬레이션
        rag_search_result = self._simulate_rag_search(template_text)
        self.logger.log_step_detail(session_id, "semantic_validation", "rag_search", rag_search_result)

        # 정책 매칭 분석
        policy_matches = self._analyze_policy_compliance(template_text, rag_search_result)
        self.logger.log_step_detail(session_id, "semantic_validation", "policy_matching", policy_matches)

        # 컨텐츠 분류
        content_classification = self._classify_content_semantic(template_text)
        self.logger.log_step_detail(session_id, "semantic_validation", "content_classification", content_classification)

        # 상세 로깅
        self.logger.log_semantic_validation_detail(session_id, rag_search_result, policy_matches, content_classification)

        # 의미적 일관성 검사
        semantic_consistency = self._check_semantic_consistency(template_text)
        self.logger.log_step_detail(session_id, "semantic_validation", "semantic_consistency", semantic_consistency)

        # 결과 생성
        policy_violations = [p for p in policy_matches if not p.get("compliant", True)]

        result = {
            "is_valid": len(policy_violations) == 0,
            "rag_search_result": rag_search_result,
            "policy_matches": policy_matches,
            "content_classification": content_classification,
            "semantic_consistency": semantic_consistency,
            "policy_violations": policy_violations,
            "processing_time": time.time() - start_time
        }

        errors = []
        warnings = []

        for violation in policy_violations:
            if violation.get("severity", "medium") == "high":
                errors.append(f"정책 위반: {violation.get('violation_reason', 'Unknown')}")
            else:
                warnings.append(f"정책 주의: {violation.get('violation_reason', 'Unknown')}")

        self.logger.complete_step(session_id, "semantic_validation", result,
                                errors=errors, warnings=warnings)

        return result

    def _run_gpt_analysis(self, session_id: str, semantic_result: Dict[str, Any]) -> Dict[str, Any]:
        """4단계: GPT 최종 분석"""
        start_time = time.time()

        input_data = {
            "template_text": semantic_result.get("template_text", ""),
            "semantic_analysis": semantic_result,
            "policy_context": semantic_result.get("rag_search_result", {})
        }

        self.logger.start_step(session_id, "gpt_analysis", 4, input_data)

        # GPT 프롬프트 생성
        prompt = self._generate_gpt_prompt(input_data)
        self.logger.log_step_detail(session_id, "gpt_analysis", "prompt_generation", {
            "prompt_length": len(prompt),
            "estimated_tokens": len(prompt.split()) * 1.3,  # 대략적인 토큰 추정
            "prompt_structure": {
                "system_instruction": "포함됨",
                "template_content": "포함됨",
                "policy_context": "포함됨",
                "output_format": "포함됨"
            }
        })

        # GPT 응답 시뮬레이션
        gpt_response = self._simulate_gpt_response(prompt)
        self.logger.log_step_detail(session_id, "gpt_analysis", "gpt_response", {
            "response_length": len(gpt_response),
            "response_type": "JSON" if gpt_response.strip().startswith('{') else "TEXT",
            "processing_time": time.time() - start_time
        })

        # 응답 파싱
        parsing_result = self._parse_gpt_response(gpt_response)

        # 토큰 사용량 시뮬레이션
        token_usage = {
            "prompt_tokens": len(prompt.split()) * 1.3,
            "completion_tokens": len(gpt_response.split()) * 1.3,
            "total_tokens": (len(prompt) + len(gpt_response)) * 1.3 / len((prompt + gpt_response).split())
        }

        # 상세 로깅
        self.logger.log_gpt_analysis_detail(session_id, prompt, gpt_response, parsing_result,
                                          {k: int(v) for k, v in token_usage.items()})

        # 결과 생성
        result = {
            "is_valid": parsing_result.get("passed", False),
            "gpt_prompt": prompt,
            "gpt_response": gpt_response,
            "parsing_result": parsing_result,
            "token_usage": token_usage,
            "processing_time": time.time() - start_time
        }

        errors = []
        warnings = []

        if not parsing_result.get("passed", False):
            for violation in parsing_result.get("violations", []):
                if violation.get("severity") in ["CRITICAL", "MAJOR"]:
                    errors.append(f"GPT 분석: {violation.get('evidence', 'Unknown violation')}")
                else:
                    warnings.append(f"GPT 주의: {violation.get('evidence', 'Unknown issue')}")

        self.logger.complete_step(session_id, "gpt_analysis", result,
                                errors=errors, warnings=warnings)

        return result

    def _generate_final_result(self, session_id: str, gpt_result: Dict[str, Any]) -> Dict[str, Any]:
        """5단계: 최종 결과 생성"""
        start_time = time.time()

        self.logger.start_step(session_id, "final_result", 5, {
            "gpt_analysis": gpt_result.get("parsing_result", {}),
            "all_validations_complete": True
        })

        # 최종 판정 로직
        gpt_passed = gpt_result.get("is_valid", False)
        gpt_violations = gpt_result.get("parsing_result", {}).get("violations", [])

        # 심각도별 위반 분류
        critical_violations = [v for v in gpt_violations if v.get("severity") == "CRITICAL"]
        major_violations = [v for v in gpt_violations if v.get("severity") == "MAJOR"]
        minor_violations = [v for v in gpt_violations if v.get("severity") == "MINOR"]

        # 최종 판정 기준
        final_passed = len(critical_violations) == 0 and len(major_violations) <= 1

        self.logger.log_step_detail(session_id, "final_result", "final_decision_logic", {
            "gpt_passed": gpt_passed,
            "critical_violations": len(critical_violations),
            "major_violations": len(major_violations),
            "minor_violations": len(minor_violations),
            "decision_criteria": "CRITICAL=0 AND MAJOR<=1",
            "final_decision": final_passed
        })

        # 자동 수정 제안 분석
        autofix_suggestions = self._generate_autofix_suggestions(gpt_violations)
        self.logger.log_step_detail(session_id, "final_result", "autofix_analysis", autofix_suggestions)

        # 품질 점수 계산
        quality_score = self._calculate_quality_score(gpt_violations)
        self.logger.log_step_detail(session_id, "final_result", "quality_assessment", quality_score)

        # 최종 결과 생성
        result = {
            "is_valid": final_passed,
            "quality_score": quality_score["total_score"],
            "violations": {
                "critical": critical_violations,
                "major": major_violations,
                "minor": minor_violations
            },
            "autofix_suggestions": autofix_suggestions,
            "summary": self._generate_summary(final_passed, gpt_violations),
            "processing_time": time.time() - start_time
        }

        errors = [v.get("evidence", "") for v in critical_violations + major_violations]
        warnings = [v.get("evidence", "") for v in minor_violations]

        self.logger.complete_step(session_id, "final_result", result,
                                errors=errors, warnings=warnings)

        return result

    # 헬퍼 메서드들
    def _analyze_patterns(self, text: str) -> Dict[str, Any]:
        """패턴 분석"""
        import re
        return {
            "sentence_count": len(re.split(r'[.!?]+', text)),
            "word_count": len(text.split()),
            "punctuation_usage": {
                "periods": text.count('.'),
                "exclamations": text.count('!'),
                "questions": text.count('?'),
                "commas": text.count(',')
            },
            "formatting_patterns": {
                "has_greeting": any(greeting in text for greeting in ["안녕", "반갑", "환영"]),
                "has_closing": any(closing in text for closing in ["감사", "고맙", "문의"]),
                "has_action_words": any(action in text for action in ["클릭", "확인", "접속", "방문"])
            }
        }

    def _analyze_structure(self, text: str) -> Dict[str, Any]:
        """구조 분석"""
        lines = text.split('\\n')
        return {
            "line_count": len(lines),
            "avg_line_length": sum(len(line) for line in lines) / len(lines) if lines else 0,
            "empty_lines": sum(1 for line in lines if not line.strip()),
            "structure_type": "single_block" if len(lines) <= 3 else "multi_block",
            "paragraph_breaks": text.count('\\n\\n')
        }

    def _simulate_rag_search(self, template_text: str) -> Dict[str, Any]:
        """RAG 검색 시뮬레이션"""
        # 실제 구현에서는 ChromaDB를 사용
        mock_policies = [
            {
                "id": "POL_001",
                "title": "거래성 알림톡 가이드라인",
                "content": "거래성 알림톡은 광고성 표현을 포함해서는 안 됩니다.",
                "similarity": 0.85,
                "category": "transaction"
            },
            {
                "id": "POL_002",
                "title": "개인정보 보호 정책",
                "content": "고객의 개인정보는 암호화하여 표시해야 합니다.",
                "similarity": 0.72,
                "category": "privacy"
            }
        ]

        return {
            "query": template_text[:50] + "..." if len(template_text) > 50 else template_text,
            "total_searched": 500,
            "documents_found": len(mock_policies),
            "documents": mock_policies,
            "search_time": 0.15
        }

    def _analyze_policy_compliance(self, template_text: str, rag_result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """정책 준수 분석"""
        policies = rag_result.get("documents", [])
        compliance_results = []

        for policy in policies:
            # 간단한 규칙 기반 체크
            is_compliant = True
            violation_reason = None

            if "광고" in template_text and policy["category"] == "transaction":
                is_compliant = False
                violation_reason = "거래성 메시지에 광고성 표현 포함"

            compliance_results.append({
                "policy_id": policy["id"],
                "policy_title": policy["title"],
                "compliant": is_compliant,
                "violation_reason": violation_reason,
                "severity": "high" if not is_compliant else "low",
                "similarity_score": policy["similarity"]
            })

        return compliance_results

    def _classify_content_semantic(self, template_text: str) -> Dict[str, Any]:
        """의미적 컨텐츠 분류"""
        # 의도 분석
        intent_keywords = {
            "informational": ["안내", "알림", "공지", "확인"],
            "promotional": ["할인", "이벤트", "특가", "혜택"],
            "transactional": ["주문", "결제", "배송", "완료"],
            "support": ["문의", "지원", "도움", "상담"]
        }

        intent_scores = {}
        for intent, keywords in intent_keywords.items():
            score = sum(1 for keyword in keywords if keyword in template_text)
            intent_scores[intent] = score

        primary_intent = max(intent_scores, key=intent_scores.get) if intent_scores else "unknown"

        return {
            "primary_intent": primary_intent,
            "intent_scores": intent_scores,
            "confidence": max(intent_scores.values()) / sum(intent_scores.values()) if sum(intent_scores.values()) > 0 else 0,
            "secondary_intents": sorted(intent_scores.items(), key=lambda x: x[1], reverse=True)[1:3]
        }

    def _check_semantic_consistency(self, template_text: str) -> Dict[str, Any]:
        """의미적 일관성 검사"""
        return {
            "tone_consistency": {
                "formal_elements": sum(1 for elem in ["습니다", "세요", "께서"] if elem in template_text),
                "informal_elements": sum(1 for elem in ["해요", "이야", "야"] if elem in template_text),
                "is_consistent": True  # 간단한 체크
            },
            "message_clarity": {
                "sentence_complexity": "simple" if len(template_text.split()) < 20 else "complex",
                "readability_score": 85,  # 모킹된 점수
                "ambiguous_terms": []
            },
            "context_appropriateness": {
                "business_appropriate": True,
                "target_audience": "general",
                "cultural_sensitivity": "appropriate"
            }
        }

    def _generate_gpt_prompt(self, input_data: Dict[str, Any]) -> str:
        """GPT 프롬프트 생성"""
        template_text = input_data.get("template_text", "")
        semantic_analysis = input_data.get("semantic_analysis", {})

        return f"""
## 시스템 역할
당신은 카카오 알림톡 최종 검증 전문가입니다.

## 검증 대상 템플릿
{template_text}

## 이전 분석 결과
{json.dumps(semantic_analysis, ensure_ascii=False, indent=2)}

## 검증 기준
- CRITICAL: 법적 위험이나 서비스 중단을 야기할 수 있는 위반
- MAJOR: 정책에 명백히 위배되는 내용
- MINOR: 개선이 권장되는 사항

## 출력 형식
반드시 아래 JSON 형식으로 응답하세요:
{{
  "passed": boolean,
  "summary": "검증 결과 요약",
  "violations": [
    {{
      "rule_id": "규칙_식별자",
      "severity": "CRITICAL|MAJOR|MINOR",
      "evidence": "위반 내용의 구체적 증거",
      "policy_ref": "관련 정책 참조"
    }}
  ]
}}
"""

    def _simulate_gpt_response(self, prompt: str) -> str:
        """GPT 응답 시뮬레이션"""
        # 실제 구현에서는 OpenAI API 호출
        return """{
  "passed": true,
  "summary": "전체적으로 정책에 부합하나 일부 개선 사항 있음",
  "violations": [
    {
      "rule_id": "style_001",
      "severity": "MINOR",
      "evidence": "더 정중한 인사말이 권장됨",
      "policy_ref": "알림톡 작성 가이드"
    }
  ]
}"""

    def _parse_gpt_response(self, response: str) -> Dict[str, Any]:
        """GPT 응답 파싱"""
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            return {
                "passed": False,
                "summary": "GPT 응답 파싱 실패",
                "violations": [{
                    "rule_id": "parsing_error",
                    "severity": "MAJOR",
                    "evidence": "JSON 파싱 불가",
                    "policy_ref": "system"
                }]
            }

    def _generate_autofix_suggestions(self, violations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """자동 수정 제안 생성"""
        if not violations:
            return {"enabled": False, "suggestions": []}

        suggestions = []
        for violation in violations:
            if violation.get("severity") == "MINOR":
                suggestions.append({
                    "type": "text_replacement",
                    "description": f"{violation.get('rule_id', 'unknown')} 개선",
                    "confidence": 0.8
                })

        return {
            "enabled": len(suggestions) > 0,
            "suggestions": suggestions,
            "auto_applicable": len([s for s in suggestions if s["confidence"] > 0.7])
        }

    def _calculate_quality_score(self, violations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """품질 점수 계산"""
        base_score = 100

        for violation in violations:
            severity = violation.get("severity", "MINOR")
            if severity == "CRITICAL":
                base_score -= 30
            elif severity == "MAJOR":
                base_score -= 15
            elif severity == "MINOR":
                base_score -= 5

        return {
            "total_score": max(0, base_score),
            "deduction_breakdown": {
                "critical": len([v for v in violations if v.get("severity") == "CRITICAL"]) * 30,
                "major": len([v for v in violations if v.get("severity") == "MAJOR"]) * 15,
                "minor": len([v for v in violations if v.get("severity") == "MINOR"]) * 5
            },
            "grade": "A" if base_score >= 90 else "B" if base_score >= 80 else "C" if base_score >= 70 else "D"
        }

    def _generate_summary(self, passed: bool, violations: List[Dict[str, Any]]) -> str:
        """결과 요약 생성"""
        if passed and not violations:
            return "모든 검증을 성공적으로 통과했습니다."
        elif passed:
            return f"검증을 통과했으나 {len(violations)}개의 개선 사항이 있습니다."
        else:
            critical_count = len([v for v in violations if v.get("severity") == "CRITICAL"])
            major_count = len([v for v in violations if v.get("severity") == "MAJOR"])
            return f"검증 실패: CRITICAL {critical_count}개, MAJOR {major_count}개 위반"


# 사용 예시
def run_validation_example():
    """검증 예시 실행"""
    pipeline = IntegratedValidationPipeline()

    # 테스트 템플릿 데이터
    test_data = {
        "template_text": "안녕하세요 #{customer_name}님, 주문이 완료되었습니다.",
        "user_input": "거래성 알림톡 템플릿을 만들어주세요",
        "category": "transaction"
    }

    print("🔍 상세 검증 프로세스 시작...")
    result = pipeline.validate(test_data)
    print(f"✅ 검증 완료 - 세션 ID: {result['session_id']}")

    return result


if __name__ == "__main__":
    run_validation_example()