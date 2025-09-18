"""
상세 콘솔 로거 - 모든 단계별 JSON 데이터를 콘솔과 웹에 출력
"""
import logging
import sys
import json
from datetime import datetime
from typing import List
import asyncio

# 콘솔 로거 설정
console_logger = logging.getLogger("detailed_console")
console_logger.setLevel(logging.DEBUG)

# 콘솔 핸들러 생성
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.DEBUG)

# 포맷터 생성 (상세한 형식)
formatter = logging.Formatter(
    '[%(asctime)s] [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
console_handler.setFormatter(formatter)

# 핸들러 추가
if not console_logger.handlers:
    console_logger.addHandler(console_handler)

# WebSocket 연결 리스트 (웹으로 로그 전송용)
websocket_connections: List = []

def add_websocket_connection(websocket):
    """WebSocket 연결 추가"""
    websocket_connections.append(websocket)

def remove_websocket_connection(websocket):
    """WebSocket 연결 제거"""
    if websocket in websocket_connections:
        websocket_connections.remove(websocket)

async def send_to_websockets(message: str, level: str = "INFO"):
    """WebSocket으로 로그 메시지 전송"""
    if not websocket_connections:
        return

    websocket_data = {
        "type": "detailed_log",
        "level": level,
        "message": message,
        "timestamp": datetime.now().isoformat()
    }

    # 연결이 끊어진 WebSocket 제거
    disconnected = []
    for ws in websocket_connections:
        try:
            await ws.send_text(json.dumps(websocket_data))
        except:
            disconnected.append(ws)

    for ws in disconnected:
        remove_websocket_connection(ws)

def log_request_start(request_id: str, user_input: str, request_type: str):
    """요청 시작 로그"""
    message = f"[REQUEST START] 새로운 요청 처리 시작\n[REQUEST ID] {request_id}\n[USER INPUT] {user_input}\n[REQUEST TYPE] {request_type}\n[TIMESTAMP] {datetime.now().isoformat()}"

    console_logger.info("="*100)
    console_logger.info(f"[REQUEST START] 새로운 요청 처리 시작")
    console_logger.info(f"[REQUEST ID] {request_id}")
    console_logger.info(f"[USER INPUT] {user_input}")
    console_logger.info(f"[REQUEST TYPE] {request_type}")
    console_logger.info(f"[TIMESTAMP] {datetime.now().isoformat()}")
    console_logger.info("="*100)

    # WebSocket으로 전송
    try:
        asyncio.create_task(send_to_websockets(message, "INFO"))
    except:
        pass

def log_step_start(request_id: str, stage: str, step_name: str, input_data: dict):
    """단계 시작 로그"""
    message = f"[STEP START] ====== {stage.upper()} ======\n[REQUEST ID] {request_id}\n[STAGE] {stage}\n[STEP NAME] {step_name}\n[START TIME] {datetime.now().isoformat()}"

    if input_data:
        message += f"\n\n[INPUT DATA] 입력 데이터:\n{json.dumps(input_data, ensure_ascii=False, indent=2)}"

    console_logger.info(f"\n[STEP START] ====== {stage.upper()} ======")
    console_logger.info(f"[REQUEST ID] {request_id}")
    console_logger.info(f"[STAGE] {stage}")
    console_logger.info(f"[STEP NAME] {step_name}")
    console_logger.info(f"[START TIME] {datetime.now().isoformat()}")

    if input_data:
        console_logger.info("[INPUT DATA] 입력 데이터:")
        console_logger.info(json.dumps(input_data, ensure_ascii=False, indent=2))

    # WebSocket으로 전송
    try:
        asyncio.create_task(send_to_websockets(message, "INFO"))
    except:
        pass

def log_step_progress(request_id: str, stage: str, progress_type: str, data: dict):
    """단계 진행 로그"""
    message = f"[STEP PROGRESS] [{stage}] {progress_type}"
    if data:
        message += f"\n\n[DATA] {progress_type} 데이터:\n{json.dumps(data, ensure_ascii=False, indent=2)}"

    console_logger.info(f"[STEP PROGRESS] [{stage}] {progress_type}")
    if data:
        console_logger.info(f"[DATA] {progress_type} 데이터:")
        console_logger.info(json.dumps(data, ensure_ascii=False, indent=2))

    # WebSocket으로 전송
    try:
        asyncio.create_task(send_to_websockets(message, "PROGRESS"))
    except:
        pass

def log_step_complete(request_id: str, stage: str, status: str, output_data: dict, duration: float):
    """단계 완료 로그"""
    message = f"[STEP COMPLETE] ====== {stage.upper()} {status} ======\n[REQUEST ID] {request_id}\n[STATUS] {status}\n[DURATION] {duration:.3f}초"

    if output_data:
        message += f"\n\n[OUTPUT DATA] 출력 데이터:\n{json.dumps(output_data, ensure_ascii=False, indent=2)}"

    console_logger.info(f"\n[STEP COMPLETE] ====== {stage.upper()} {status} ======")
    console_logger.info(f"[REQUEST ID] {request_id}")
    console_logger.info(f"[STATUS] {status}")
    console_logger.info(f"[DURATION] {duration:.3f}초")

    if output_data:
        console_logger.info("[OUTPUT DATA] 출력 데이터:")
        console_logger.info(json.dumps(output_data, ensure_ascii=False, indent=2))

    # WebSocket으로 전송
    try:
        level = "SUCCESS" if status in ["COMPLETED", "PASSED"] else "ERROR"
        asyncio.create_task(send_to_websockets(message, level))
    except:
        pass

def log_ai_interaction(request_id: str, prompt: str, response: str, tokens: dict):
    """AI 상호작용 로그"""
    message = f"[AI INTERACTION] AI 모델과 상호작용\n[REQUEST ID] {request_id}\n\n[AI PROMPT] ---프롬프트 시작---\n{prompt}\n[AI PROMPT] ---프롬프트 끝---\n\n[AI RESPONSE] ---응답 시작---\n{response}\n[AI RESPONSE] ---응답 끝---"

    if tokens:
        message += f"\n\n[TOKEN USAGE] 토큰 사용량:\n{json.dumps(tokens, ensure_ascii=False, indent=2)}"

    console_logger.info(f"[AI INTERACTION] AI 모델과 상호작용")
    console_logger.info(f"[REQUEST ID] {request_id}")

    console_logger.info("[AI PROMPT] ---프롬프트 시작---")
    console_logger.info(prompt)
    console_logger.info("[AI PROMPT] ---프롬프트 끝---")

    console_logger.info("[AI RESPONSE] ---응답 시작---")
    console_logger.info(response)
    console_logger.info("[AI RESPONSE] ---응답 끝---")

    if tokens:
        console_logger.info("[TOKEN USAGE] 토큰 사용량:")
        console_logger.info(json.dumps(tokens, ensure_ascii=False, indent=2))

    # WebSocket으로 전송
    try:
        asyncio.create_task(send_to_websockets(message, "INFO"))
    except:
        pass

def log_validation_check(request_id: str, check_name: str, passed: bool, details: dict):
    """검증 체크 로그"""
    status = "[PASS]" if passed else "[FAIL]"
    message = f"[VALIDATION CHECK] {check_name}: {status}"

    if details:
        message += f"\n\n[CHECK DETAILS] 검증 세부사항:\n{json.dumps(details, ensure_ascii=False, indent=2)}"

    console_logger.info(f"[VALIDATION CHECK] {check_name}: {status}")

    if details:
        console_logger.info("[CHECK DETAILS] 검증 세부사항:")
        console_logger.info(json.dumps(details, ensure_ascii=False, indent=2))

    # WebSocket으로 전송
    try:
        asyncio.create_task(send_to_websockets(message, "PASS" if passed else "FAIL"))
    except:
        pass

def log_data_transformation(request_id: str, transform_type: str, input_data: dict, output_data: dict):
    """데이터 변환 로그"""
    console_logger.info(f"[DATA TRANSFORMATION] {transform_type}")
    console_logger.info(f"[REQUEST ID] {request_id}")

    console_logger.info("[INPUT DATA] 변환 전 데이터:")
    console_logger.info(json.dumps(input_data, ensure_ascii=False, indent=2))

    console_logger.info("[OUTPUT DATA] 변환 후 데이터:")
    console_logger.info(json.dumps(output_data, ensure_ascii=False, indent=2))

def log_service_call(request_id: str, source: str, target: str, method: str, endpoint: str,
                    request_data: dict, response_data: dict, status_code: int, duration: float):
    """서비스 호출 로그"""
    console_logger.info(f"[SERVICE CALL] {source} → {target}")
    console_logger.info(f"[REQUEST ID] {request_id}")
    console_logger.info(f"[METHOD] {method}")
    console_logger.info(f"[ENDPOINT] {endpoint}")
    console_logger.info(f"[STATUS CODE] {status_code}")
    console_logger.info(f"[DURATION] {duration:.3f}초")

    if request_data:
        console_logger.info("[REQUEST DATA] 요청 데이터:")
        console_logger.info(json.dumps(request_data, ensure_ascii=False, indent=2))

    if response_data:
        console_logger.info("[RESPONSE DATA] 응답 데이터:")
        console_logger.info(json.dumps(response_data, ensure_ascii=False, indent=2))

def log_validation_failure(request_id: str, stage: str, error_message: str, template_content: str,
                          rejected_variables: list, root_cause: str, suggested_fixes: list):
    """검증 실패 로그"""
    console_logger.error("\n" + "="*100)
    console_logger.error("[VALIDATION FAILURE ANALYSIS] 검증 실패 상세 분석")
    console_logger.error(f"[REQUEST ID] {request_id}")
    console_logger.error(f"[STAGE] {stage}")
    console_logger.error(f"[ERROR MESSAGE] {error_message}")

    if template_content:
        console_logger.error(f"[TEMPLATE CONTENT] {template_content}")

    if rejected_variables:
        console_logger.error(f"[REJECTED VARIABLES] {len(rejected_variables)}개 변수 반려:")
        for var in rejected_variables:
            console_logger.error(f"   - {var}")

    console_logger.error(f"[ROOT CAUSE] {root_cause}")

    if suggested_fixes:
        console_logger.error(f"[SUGGESTED FIXES] {len(suggested_fixes)}개 수정 제안:")
        for i, fix in enumerate(suggested_fixes, 1):
            console_logger.error(f"   {i}. {fix.get('description', 'Unknown')}")
            console_logger.error(f"      액션: {fix.get('action', 'No action')}")
            console_logger.error(f"      신뢰도: {fix.get('confidence', 0):.1%}")

    console_logger.error("="*100)

def log_request_complete(request_id: str, status: str, total_duration: float, final_result: dict):
    """요청 완료 로그"""
    console_logger.info("\n" + "="*100)
    console_logger.info("[REQUEST COMPLETE] 요청 처리 완료")
    console_logger.info(f"[REQUEST ID] {request_id}")
    console_logger.info(f"[STATUS] {status}")
    console_logger.info(f"[TOTAL DURATION] {total_duration:.3f}초")

    if final_result:
        console_logger.info("[FINAL RESULT] 최종 결과:")
        console_logger.info(json.dumps(final_result, ensure_ascii=False, indent=2))

    console_logger.info("="*100)