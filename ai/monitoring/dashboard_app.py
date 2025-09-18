"""
실시간 모니터링 대시보드 - FastAPI 웹 인터페이스

단계별로 쉽게 알아볼 수 있는 모니터링 대시보드
- 검증 파이프라인 5단계 실시간 추적
- 성능 메트릭 시각화
- 오류 현황 모니터링
- 시스템 상태 확인
"""
from fastapi import FastAPI, WebSocket, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import json
import asyncio
from datetime import datetime
from typing import Dict, Any, List
import uvicorn

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from .metrics_collector import MetricsCollector
except ImportError:
    from metrics_collector import MetricsCollector


app = FastAPI(title="검증 파이프라인 모니터링 대시보드", version="1.0.0")

# 메트릭 수집기 전역 인스턴스
metrics_collector = MetricsCollector()

# 템플릿 설정
templates = Jinja2Templates(directory="monitoring/templates")


@app.get("/", response_class=HTMLResponse)
async def dashboard_home(request: Request):
    """메인 대시보드 페이지"""
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/api/health")
async def health_check():
    """시스템 상태 확인"""
    try:
        system_health = metrics_collector.get_system_health()
        return {
            "status": "healthy" if system_health["overall_health"] == "healthy" else "degraded",
            "timestamp": datetime.now().isoformat(),
            "details": system_health
        }
    except Exception as e:
        return {
            "status": "error",
            "timestamp": datetime.now().isoformat(),
            "error": str(e)
        }


@app.get("/api/metrics/current")
async def get_current_metrics():
    """현재 메트릭 데이터 조회"""
    try:
        current_stats = metrics_collector.get_current_session_stats()
        performance_metrics = metrics_collector.get_performance_metrics()
        error_summary = metrics_collector.get_error_summary()

        return {
            "timestamp": datetime.now().isoformat(),
            "session_stats": current_stats,
            "performance": performance_metrics,
            "errors": error_summary,
            "status": "success"
        }
    except Exception as e:
        return {
            "timestamp": datetime.now().isoformat(),
            "status": "error",
            "error": str(e)
        }


@app.get("/api/metrics/stages")
async def get_stage_metrics():
    """단계별 메트릭 조회"""
    try:
        stage_metrics = {}
        stages = ["pre_validation", "constraint_validation", "semantic_validation", "gpt_analysis", "final_result"]

        for stage in stages:
            stage_data = metrics_collector.get_stage_metrics(stage)
            stage_metrics[stage] = {
                "name": get_stage_korean_name(stage),
                "metrics": stage_data,
                "status": get_stage_status(stage_data)
            }

        return {
            "timestamp": datetime.now().isoformat(),
            "stages": stage_metrics,
            "status": "success"
        }
    except Exception as e:
        return {
            "timestamp": datetime.now().isoformat(),
            "status": "error",
            "error": str(e)
        }


@app.get("/api/metrics/history")
async def get_metrics_history(minutes: int = 30):
    """메트릭 이력 조회"""
    try:
        # 실제 구현에서는 데이터베이스나 로그에서 이력을 가져옵니다
        # 여기서는 현재 데이터로 시뮬레이션합니다
        current_time = datetime.now()
        history_data = []

        # 지난 30분간의 데이터 시뮬레이션
        for i in range(minutes):
            timestamp = current_time.replace(minute=current_time.minute - i)
            performance = metrics_collector.get_performance_metrics()

            history_data.append({
                "timestamp": timestamp.isoformat(),
                "total_validations": performance.get("total_validations", 0),
                "avg_total_time": performance.get("avg_total_time", 0),
                "success_rate": performance.get("success_rate", 100),
                "error_rate": 100 - performance.get("success_rate", 100)
            })

        return {
            "timestamp": current_time.isoformat(),
            "data": list(reversed(history_data)),
            "status": "success"
        }
    except Exception as e:
        return {
            "timestamp": datetime.now().isoformat(),
            "status": "error",
            "error": str(e)
        }


@app.websocket("/ws/metrics")
async def websocket_metrics(websocket: WebSocket):
    """실시간 메트릭 WebSocket 엔드포인트"""
    await websocket.accept()

    try:
        while True:
            # 현재 메트릭 데이터 수집
            current_metrics = {
                "timestamp": datetime.now().isoformat(),
                "session_stats": metrics_collector.get_current_session_stats(),
                "performance": metrics_collector.get_performance_metrics(),
                "errors": metrics_collector.get_error_summary(),
                "system_health": metrics_collector.get_system_health()
            }

            # 단계별 메트릭 추가
            stages = ["pre_validation", "constraint_validation", "semantic_validation", "gpt_analysis", "final_result"]
            stage_metrics = {}

            for stage in stages:
                stage_data = metrics_collector.get_stage_metrics(stage)
                stage_metrics[stage] = {
                    "name": get_stage_korean_name(stage),
                    "metrics": stage_data,
                    "status": get_stage_status(stage_data)
                }

            current_metrics["stages"] = stage_metrics

            # 클라이언트로 데이터 전송
            await websocket.send_text(json.dumps(current_metrics, ensure_ascii=False))

            # 1초마다 업데이트
            await asyncio.sleep(1)

    except Exception as e:
        print(f"WebSocket 연결 오류: {e}")
    finally:
        await websocket.close()


def get_stage_korean_name(stage: str) -> str:
    """단계명을 한국어로 변환"""
    stage_names = {
        "pre_validation": "사전 검증",
        "constraint_validation": "제약 검증",
        "semantic_validation": "의미적 검증",
        "gpt_analysis": "AI 분석",
        "final_result": "최종 결과"
    }
    return stage_names.get(stage, stage)


def get_stage_status(stage_data: Dict[str, Any]) -> str:
    """단계별 상태 판정"""
    if not stage_data:
        return "unknown"

    error_rate = stage_data.get("error_rate", 0)
    avg_time = stage_data.get("avg_processing_time", 0)

    if error_rate > 10:  # 10% 이상 오류율
        return "error"
    elif error_rate > 5:  # 5% 이상 오류율
        return "warning"
    elif avg_time > 5:  # 5초 이상 처리 시간
        return "slow"
    else:
        return "healthy"


@app.on_event("startup")
async def startup_event():
    """애플리케이션 시작 시 초기화"""
    print("모니터링 대시보드가 시작되었습니다.")
    print("대시보드 URL: http://localhost:8000")

    # 메트릭 수집기 초기화
    try:
        metrics_collector.reset_session()
        print("메트릭 수집기가 초기화되었습니다.")
    except Exception as e:
        print(f"메트릭 수집기 초기화 실패: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """애플리케이션 종료 시 정리"""
    print("모니터링 대시보드가 종료됩니다.")

    # 수집된 메트릭 정리
    try:
        session_summary = metrics_collector.get_session_summary()
        print(f"세션 요약: {session_summary}")
    except Exception as e:
        print(f"세션 정리 중 오류: {e}")


# 개발 모드 실행
if __name__ == "__main__":
    print("개발 모드로 대시보드를 시작합니다...")
    uvicorn.run(
        "dashboard_app:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level="info"
    )