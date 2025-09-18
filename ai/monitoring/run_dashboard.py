"""
모니터링 대시보드 독립 실행기

의존성 문제를 해결한 단순 버전
"""
import sys
import os
import asyncio
import uvicorn
from fastapi import FastAPI, WebSocket, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import json
from datetime import datetime
from typing import Dict, Any, List
import random
import time

# 현재 디렉토리를 Python 경로에 추가
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, current_dir)
sys.path.insert(0, parent_dir)

app = FastAPI(title="검증 파이프라인 모니터링 대시보드", version="1.0.0")

# 템플릿 설정
templates = Jinja2Templates(directory=os.path.join(current_dir, "templates"))

# 임시 메트릭 데이터 저장소
metrics_data = {
    "session_stats": {
        "total_validations": 0,
        "successful_validations": 0,
        "failed_validations": 0,
        "error_rate": 0.0,
        "active_sessions": 0
    },
    "performance": {
        "avg_total_time": 0.0,
        "success_rate": 100.0,
        "min_total_time": 0.0,
        "max_total_time": 0.0
    },
    "errors": {
        "constraint_errors": 0,
        "semantic_errors": 0,
        "gpt_errors": 0,
        "system_errors": 0
    },
    "system_health": {
        "overall_health": "healthy",
        "memory_usage": 45.2,
        "cpu_usage": 12.5
    }
}

# 단계별 메트릭 데이터
stage_metrics = {
    "pre_validation": {
        "name": "사전 검증",
        "total_processed": 0,
        "avg_processing_time": 0.0,
        "error_rate": 0.0,
        "error_count": 0,
        "status": "healthy"
    },
    "constraint_validation": {
        "name": "제약 검증",
        "total_processed": 0,
        "avg_processing_time": 0.0,
        "error_rate": 0.0,
        "error_count": 0,
        "status": "healthy"
    },
    "semantic_validation": {
        "name": "의미적 검증",
        "total_processed": 0,
        "avg_processing_time": 0.0,
        "error_rate": 0.0,
        "error_count": 0,
        "status": "healthy"
    },
    "gpt_analysis": {
        "name": "AI 분석",
        "total_processed": 0,
        "avg_processing_time": 0.0,
        "error_rate": 0.0,
        "error_count": 0,
        "status": "healthy"
    },
    "final_result": {
        "name": "최종 결과",
        "total_processed": 0,
        "avg_processing_time": 0.0,
        "error_rate": 0.0,
        "error_count": 0,
        "status": "healthy"
    }
}


@app.get("/", response_class=HTMLResponse)
async def dashboard_home(request: Request):
    """메인 대시보드 페이지"""
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/api/health")
async def health_check():
    """시스템 상태 확인"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "details": metrics_data["system_health"]
    }


@app.get("/api/metrics/current")
async def get_current_metrics():
    """현재 메트릭 데이터 조회"""
    return {
        "timestamp": datetime.now().isoformat(),
        "session_stats": metrics_data["session_stats"],
        "performance": metrics_data["performance"],
        "errors": metrics_data["errors"],
        "status": "success"
    }


@app.get("/api/metrics/stages")
async def get_stage_metrics():
    """단계별 메트릭 조회"""
    stages_with_status = {}
    for stage_key, stage_data in stage_metrics.items():
        stages_with_status[stage_key] = {
            "name": stage_data["name"],
            "metrics": stage_data,
            "status": get_stage_status(stage_data)
        }

    return {
        "timestamp": datetime.now().isoformat(),
        "stages": stages_with_status,
        "status": "success"
    }


def get_stage_status(stage_data: Dict[str, Any]) -> str:
    """단계별 상태 판정"""
    error_rate = stage_data.get("error_rate", 0)
    avg_time = stage_data.get("avg_processing_time", 0)

    if error_rate > 10:
        return "error"
    elif error_rate > 5:
        return "warning"
    elif avg_time > 5:
        return "slow"
    else:
        return "healthy"


@app.websocket("/ws/metrics")
async def websocket_metrics(websocket: WebSocket):
    """실시간 메트릭 WebSocket 엔드포인트"""
    await websocket.accept()

    try:
        while True:
            # 현재 메트릭 데이터 수집
            current_metrics = {
                "timestamp": datetime.now().isoformat(),
                "session_stats": metrics_data["session_stats"],
                "performance": metrics_data["performance"],
                "errors": metrics_data["errors"],
                "system_health": metrics_data["system_health"]
            }

            # 단계별 메트릭 추가
            stages_with_status = {}
            for stage_key, stage_data in stage_metrics.items():
                stages_with_status[stage_key] = {
                    "name": stage_data["name"],
                    "metrics": stage_data,
                    "status": get_stage_status(stage_data)
                }

            current_metrics["stages"] = stages_with_status

            # 클라이언트로 데이터 전송
            await websocket.send_text(json.dumps(current_metrics, ensure_ascii=False))

            # 1초마다 업데이트
            await asyncio.sleep(1)

    except Exception as e:
        print(f"WebSocket 연결 오류: {e}")
    finally:
        await websocket.close()


async def simulate_metrics():
    """메트릭 시뮬레이션 (데모용)"""
    while True:
        try:
            # 검증 수 증가
            metrics_data["session_stats"]["total_validations"] += 1

            # 성공/실패 시뮬레이션 (95% 성공률)
            is_success = random.random() > 0.05

            if is_success:
                metrics_data["session_stats"]["successful_validations"] += 1
            else:
                metrics_data["session_stats"]["failed_validations"] += 1

                # 랜덤 오류 추가
                error_types = ["constraint_errors", "semantic_errors", "gpt_errors", "system_errors"]
                error_type = random.choice(error_types)
                metrics_data["errors"][error_type] += 1

            # 성공률 계산
            total = metrics_data["session_stats"]["total_validations"]
            success = metrics_data["session_stats"]["successful_validations"]
            metrics_data["performance"]["success_rate"] = (success / max(total, 1)) * 100

            # 오류율 계산
            failed = metrics_data["session_stats"]["failed_validations"]
            metrics_data["session_stats"]["error_rate"] = (failed / max(total, 1)) * 100

            # 처리 시간 시뮬레이션
            base_time = random.uniform(0.8, 2.5)
            # 10% 확률로 높은 지연
            if random.random() < 0.1:
                base_time = random.uniform(8.0, 15.0)

            metrics_data["performance"]["avg_total_time"] = base_time
            metrics_data["performance"]["min_total_time"] = min(base_time * 0.7, metrics_data["performance"]["min_total_time"] or base_time)
            metrics_data["performance"]["max_total_time"] = max(base_time * 1.3, metrics_data["performance"]["max_total_time"])

            # 단계별 메트릭 업데이트
            stage_times = {
                "pre_validation": random.uniform(0.1, 0.3),
                "constraint_validation": random.uniform(0.3, 0.8),
                "semantic_validation": random.uniform(0.5, 1.2),
                "gpt_analysis": random.uniform(1.0, 3.0),
                "final_result": random.uniform(0.1, 0.2)
            }

            for stage_key, stage_time in stage_times.items():
                stage_metrics[stage_key]["total_processed"] = total
                stage_metrics[stage_key]["avg_processing_time"] = stage_time

                # 단계별 오류율 시뮬레이션
                if stage_key == "gpt_analysis":
                    stage_metrics[stage_key]["error_rate"] = random.uniform(5, 15)  # GPT는 오류율이 높음
                else:
                    stage_metrics[stage_key]["error_rate"] = random.uniform(0, 5)

                stage_metrics[stage_key]["error_count"] = int(total * stage_metrics[stage_key]["error_rate"] / 100)

            # 시스템 상태 시뮬레이션
            metrics_data["system_health"]["memory_usage"] = random.uniform(40, 80)
            metrics_data["system_health"]["cpu_usage"] = random.uniform(10, 30)

            # 전체 상태 판정
            if metrics_data["performance"]["avg_total_time"] > 10:
                metrics_data["system_health"]["overall_health"] = "error"
            elif metrics_data["performance"]["avg_total_time"] > 5:
                metrics_data["system_health"]["overall_health"] = "warning"
            elif metrics_data["performance"]["success_rate"] < 90:
                metrics_data["system_health"]["overall_health"] = "warning"
            else:
                metrics_data["system_health"]["overall_health"] = "healthy"

            await asyncio.sleep(random.uniform(3, 8))  # 3-8초마다 새 검증

        except Exception as e:
            print(f"메트릭 시뮬레이션 오류: {e}")
            await asyncio.sleep(5)


@app.on_event("startup")
async def startup_event():
    """애플리케이션 시작 시 초기화"""
    print("모니터링 대시보드가 시작되었습니다.")
    print("대시보드 URL: http://localhost:8000")

    # 메트릭 시뮬레이션 시작
    asyncio.create_task(simulate_metrics())


@app.on_event("shutdown")
async def shutdown_event():
    """애플리케이션 종료 시 정리"""
    print("모니터링 대시보드가 종료됩니다.")


# 테스트 엔드포인트
@app.post("/api/test/validate")
async def test_validation(template_data: dict):
    """검증 테스트 (시뮬레이션)"""
    await asyncio.sleep(random.uniform(1, 3))  # 처리 시간 시뮬레이션

    is_success = random.random() > 0.1  # 90% 성공률

    return {
        "status": "success" if is_success else "error",
        "result": {
            "is_valid": is_success,
            "processing_time": random.uniform(1, 3),
            "message": "검증 완료" if is_success else "검증 실패"
        }
    }


if __name__ == "__main__":
    print("모니터링 대시보드 시작 중...")
    print("대시보드 URL: http://localhost:8000")
    print("API 문서: http://localhost:8000/docs")
    print("실시간 모니터링: http://localhost:8000/ws/metrics")
    print("테스트 데이터가 자동으로 생성됩니다.")

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        reload=False,
        log_level="info"
    )