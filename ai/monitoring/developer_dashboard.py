"""
개발자를 위한 상세 로그 대시보드

실시간으로 검증 과정의 모든 단계를 상세히 확인할 수 있는 대시보드:
- 세션별 상세 로그 추적
- 단계별 처리 과정 시각화
- 실시간 로그 스트리밍
- 오류 및 성능 분석
"""
import sys
import os
import asyncio
import uvicorn
from fastapi import FastAPI, WebSocket, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import json
from datetime import datetime
from typing import Dict, Any, List
import threading
import time

# 현재 디렉토리를 Python 경로에 추가
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, current_dir)
sys.path.insert(0, parent_dir)

from detailed_logger import detailed_logger
from integrated_validation_monitor import IntegratedValidationPipeline

app = FastAPI(title="개발자 상세 로그 대시보드", version="1.0.0")

# 템플릿 설정
templates = Jinja2Templates(directory=os.path.join(current_dir, "templates"))

# 검증 파이프라인 인스턴스
validation_pipeline = IntegratedValidationPipeline()

# WebSocket 연결 관리
websocket_connections: List[WebSocket] = []

# 실시간 로그 버퍼
log_buffer: List[Dict[str, Any]] = []
max_log_buffer_size = 1000


@app.get("/", response_class=HTMLResponse)
async def developer_dashboard_home(request: Request):
    """개발자 대시보드 메인 페이지"""
    return templates.TemplateResponse("developer_dashboard.html", {"request": request})


@app.get("/api/sessions")
async def get_all_sessions():
    """모든 검증 세션 목록 조회"""
    try:
        sessions_summary = detailed_logger.get_all_sessions_summary()
        return {
            "timestamp": datetime.now().isoformat(),
            "status": "success",
            "data": sessions_summary
        }
    except Exception as e:
        return {
            "timestamp": datetime.now().isoformat(),
            "status": "error",
            "error": str(e)
        }


@app.get("/api/sessions/{session_id}")
async def get_session_detail(session_id: str):
    """특정 세션의 상세 정보 조회"""
    try:
        session_detail = detailed_logger.get_session_summary(session_id)
        if not session_detail:
            raise HTTPException(status_code=404, detail="Session not found")

        return {
            "timestamp": datetime.now().isoformat(),
            "status": "success",
            "data": session_detail
        }
    except HTTPException:
        raise
    except Exception as e:
        return {
            "timestamp": datetime.now().isoformat(),
            "status": "error",
            "error": str(e)
        }


@app.get("/api/logs/recent")
async def get_recent_logs(limit: int = 100):
    """최근 로그 조회"""
    try:
        recent_logs = log_buffer[-limit:] if log_buffer else []
        return {
            "timestamp": datetime.now().isoformat(),
            "status": "success",
            "data": recent_logs,
            "total_logs": len(log_buffer)
        }
    except Exception as e:
        return {
            "timestamp": datetime.now().isoformat(),
            "status": "error",
            "error": str(e)
        }


@app.post("/api/test/validate")
async def test_validation_with_logging(template_data: dict):
    """테스트 검증 실행 (상세 로깅 포함)"""
    try:
        # 백그라운드에서 검증 실행
        result = validation_pipeline.validate(template_data)

        return {
            "timestamp": datetime.now().isoformat(),
            "status": "success",
            "data": {
                "session_id": result["session_id"],
                "final_result": result["final_result"],
                "processing_summary": {
                    "total_steps": len(result.get("pre_validation", {}).get("steps", [])),
                    "overall_success": result["final_result"]["is_valid"],
                    "quality_score": result["final_result"].get("quality_score", 0)
                }
            }
        }
    except Exception as e:
        return {
            "timestamp": datetime.now().isoformat(),
            "status": "error",
            "error": str(e)
        }


@app.websocket("/ws/logs")
async def websocket_logs(websocket: WebSocket):
    """실시간 로그 WebSocket 엔드포인트"""
    await websocket.accept()
    websocket_connections.append(websocket)

    try:
        # 초기 데이터 전송
        initial_data = {
            "type": "initial",
            "sessions_summary": detailed_logger.get_all_sessions_summary(),
            "recent_logs": log_buffer[-50:] if log_buffer else []
        }
        await websocket.send_text(json.dumps(initial_data, ensure_ascii=False))

        # 연결 유지
        while True:
            await asyncio.sleep(1)

    except Exception as e:
        print(f"WebSocket 연결 오류: {e}")
    finally:
        if websocket in websocket_connections:
            websocket_connections.remove(websocket)
        await websocket.close()


async def broadcast_log_update(log_data: Dict[str, Any]):
    """모든 WebSocket 연결에 로그 업데이트 브로드캐스트"""
    if not websocket_connections:
        return

    message = {
        "type": "log_update",
        "timestamp": datetime.now().isoformat(),
        "data": log_data
    }

    disconnected = []
    for websocket in websocket_connections:
        try:
            await websocket.send_text(json.dumps(message, ensure_ascii=False))
        except Exception:
            disconnected.append(websocket)

    # 끊어진 연결 제거
    for ws in disconnected:
        websocket_connections.remove(ws)


def start_validation_simulator():
    """검증 시뮬레이터 시작 (데모용)"""
    import random

    test_templates = [
        {
            "template_text": "안녕하세요 #{customer_name}님, 주문이 완료되었습니다.",
            "user_input": "거래성 알림톡 템플릿을 만들어주세요",
            "category": "transaction"
        },
        {
            "template_text": "🎉 특별 할인 이벤트! #{discount_rate}% 할인 혜택을 놓치지 마세요!",
            "user_input": "마케팅 이벤트 알림톡을 만들어주세요",
            "category": "marketing"
        },
        {
            "template_text": "배송이 시작되었습니다. 운송장번호: #{tracking_number}",
            "user_input": "배송 알림 템플릿을 만들어주세요",
            "category": "notification"
        },
        {
            "template_text": "#{customer_name}님의 개인정보: 주민번호 #{ssn}, 전화번호 #{phone}",
            "user_input": "개인정보가 포함된 템플릿",
            "category": "test_violation"
        }
    ]

    def run_simulation():
        while True:
            try:
                # 랜덤 템플릿 선택
                template_data = random.choice(test_templates)

                # 검증 실행
                result = validation_pipeline.validate(template_data)

                # 시뮬레이션 로그 추가
                simulation_log = {
                    "timestamp": datetime.now().isoformat(),
                    "session_id": result["session_id"],
                    "template_text": template_data["template_text"][:50] + "...",
                    "final_result": result["final_result"]["is_valid"],
                    "quality_score": result["final_result"].get("quality_score", 0),
                    "processing_time": sum(
                        step.get("processing_time", 0)
                        for step in [
                            result.get("pre_validation", {}),
                            result.get("constraint_result", {}),
                            result.get("semantic_result", {}),
                            result.get("gpt_result", {})
                        ]
                    )
                }

                # 로그 버퍼에 추가
                log_buffer.append(simulation_log)
                if len(log_buffer) > max_log_buffer_size:
                    log_buffer.pop(0)

                # WebSocket으로 브로드캐스트 (비동기)
                asyncio.create_task(broadcast_log_update(simulation_log))

                # 다음 시뮬레이션까지 대기
                time.sleep(random.uniform(10, 30))

            except Exception as e:
                print(f"시뮬레이션 오류: {e}")
                time.sleep(5)

    # 백그라운드 스레드에서 실행
    simulation_thread = threading.Thread(target=run_simulation, daemon=True)
    simulation_thread.start()


@app.on_event("startup")
async def startup_event():
    """애플리케이션 시작 시 초기화"""
    print("개발자 상세 로그 대시보드가 시작되었습니다.")
    print("대시보드 URL: http://localhost:8002")

    # 검증 시뮬레이터 시작
    start_validation_simulator()


@app.on_event("shutdown")
async def shutdown_event():
    """애플리케이션 종료 시 정리"""
    print("개발자 대시보드가 종료됩니다.")


# 정적 파일 제공
from fastapi.staticfiles import StaticFiles
app.mount("/static", StaticFiles(directory=os.path.join(current_dir)), name="static")

@app.get("/test")
async def test_page():
    """간단한 테스트 페이지"""
    with open(os.path.join(current_dir, "simple_test.html"), "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.get("/api/performance/summary")
async def get_performance_summary():
    """성능 요약 정보"""
    sessions_summary = detailed_logger.get_all_sessions_summary()

    if not sessions_summary["recent_completed_sessions"]:
        return {
            "timestamp": datetime.now().isoformat(),
            "status": "success",
            "data": {
                "total_sessions": 0,
                "avg_processing_time": 0,
                "success_rate": 100,
                "common_errors": []
            }
        }

    # 성능 통계 계산
    completed_sessions = sessions_summary["recent_completed_sessions"]
    total_sessions = len(completed_sessions)
    successful_sessions = sum(1 for s in completed_sessions if s["success"])
    success_rate = (successful_sessions / total_sessions * 100) if total_sessions > 0 else 100

    # 평균 처리 시간 계산
    total_time = sum(s["duration"] for s in completed_sessions)
    avg_processing_time = total_time / total_sessions if total_sessions > 0 else 0

    return {
        "timestamp": datetime.now().isoformat(),
        "status": "success",
        "data": {
            "total_sessions": total_sessions,
            "avg_processing_time": round(avg_processing_time, 3),
            "success_rate": round(success_rate, 2),
            "active_sessions": sessions_summary["active_sessions"],
            "total_all_time": sessions_summary["total_sessions"]
        }
    }


if __name__ == "__main__":
    print("개발자 상세 로그 대시보드 시작 중...")
    print("대시보드 URL: http://localhost:8002")
    print("실시간 로그: http://localhost:8002/ws/logs")
    print("API 문서: http://localhost:8002/docs")

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8002,
        reload=False,
        log_level="info"
    )