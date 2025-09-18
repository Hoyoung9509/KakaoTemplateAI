"""
모니터링 대시보드 API 라우터
개발자 모니터링을 위한 REST API 엔드포인트들을 제공합니다.
"""
from fastapi import APIRouter, HTTPException, Query, Path
from fastapi.responses import JSONResponse
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import json

from .monitoring_service import monitoring_service, RequestStatus, ValidationStage
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/monitoring", tags=["모니터링"])

# ================================================
# 대시보드 메인 정보
# ================================================

@router.get("/dashboard")
async def get_dashboard_summary():
    """모니터링 대시보드 메인 정보"""
    try:
        stats = monitoring_service.get_statistics()
        active_requests = monitoring_service.get_active_requests()
        recent_requests = monitoring_service.get_recent_requests(limit=10)

        return {
            "timestamp": datetime.now().isoformat(),
            "statistics": stats,
            "active_requests_count": len(active_requests),
            "recent_requests_count": len(recent_requests),
            "active_requests": active_requests[:5],  # 최근 5개만
            "recent_requests": recent_requests[:5]   # 최근 5개만
        }
    except Exception as e:
        logger.error(f"대시보드 정보 조회 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/statistics")
async def get_statistics():
    """통계 정보 조회"""
    try:
        return monitoring_service.get_statistics()
    except Exception as e:
        logger.error(f"통계 정보 조회 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ================================================
# 요청 추적
# ================================================

@router.get("/requests/active")
async def get_active_requests():
    """현재 진행 중인 요청 목록"""
    try:
        active_requests = monitoring_service.get_active_requests()
        return {
            "count": len(active_requests),
            "requests": active_requests
        }
    except Exception as e:
        logger.error(f"활성 요청 조회 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/requests/recent")
async def get_recent_requests(
    limit: int = Query(50, ge=1, le=200, description="조회할 요청 수"),
    status: Optional[str] = Query(None, description="요청 상태 필터 (completed, failed)")
):
    """최근 완료된 요청 목록"""
    try:
        requests = monitoring_service.get_recent_requests(limit=limit)

        # 상태별 필터링
        if status:
            status_enum = RequestStatus(status)
            requests = [r for r in requests if r.get("status") == status_enum.value]

        return {
            "count": len(requests),
            "requests": requests
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"잘못된 상태값: {status}")
    except Exception as e:
        logger.error(f"최근 요청 조회 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/requests/{trace_id}")
async def get_request_detail(
    trace_id: str = Path(..., description="추적 ID")
):
    """특정 요청의 상세 정보"""
    try:
        detail = monitoring_service.get_request_detail(trace_id)
        if not detail:
            raise HTTPException(status_code=404, detail=f"요청을 찾을 수 없습니다: {trace_id}")

        return detail
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"요청 상세 정보 조회 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ================================================
# 검증 단계 분석
# ================================================

@router.get("/validation/stages")
async def get_validation_stages_summary():
    """검증 단계별 요약 정보"""
    try:
        stats = monitoring_service.get_statistics()
        validation_stats = stats.get("validation_statistics", {})

        # 각 단계별 상세 정보 구성
        stages_info = {}
        for stage in ValidationStage:
            stage_data = validation_stats.get(stage.value, {})
            stages_info[stage.value] = {
                "stage_name": stage.value,
                "stage_description": {
                    "constraint": "1차 제약 검증 - 기본 규칙 및 형식 검사",
                    "semantic": "2차 의미적 검증 - RAG 기반 정책 검증",
                    "final": "최종 검증 - 통합 검증 및 승인"
                }.get(stage.value, "알 수 없는 단계"),
                "total_count": stage_data.get("total_count", 0),
                "success_count": stage_data.get("success_count", 0),
                "success_rate": stage_data.get("success_rate", 0),
                "average_duration_ms": stage_data.get("average_duration_ms", 0)
            }

        return {
            "summary": stages_info,
            "total_validation_steps": sum(s.get("total_count", 0) for s in validation_stats.values())
        }
    except Exception as e:
        logger.error(f"검증 단계 요약 조회 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/validation/failures")
async def get_validation_failures(
    stage: Optional[str] = Query(None, description="검증 단계 필터"),
    limit: int = Query(20, ge=1, le=100, description="조회할 실패 건수")
):
    """검증 실패 사례 분석"""
    try:
        # 최근 요청들에서 검증 실패 사례 추출
        recent_requests = monitoring_service.get_recent_requests(limit=100)
        failures = []

        for request in recent_requests:
            trace_id = request.get("trace_id")
            if not trace_id:
                continue

            detail = monitoring_service.get_request_detail(trace_id)
            if not detail:
                continue

            validation_steps = detail.get("validation_steps", [])

            for step in validation_steps:
                if step.get("status") == "failed":
                    if stage and step.get("stage") != stage:
                        continue

                    failures.append({
                        "trace_id": trace_id,
                        "request_timestamp": request.get("timestamp"),
                        "user_name": request.get("user_name"),
                        "stage": step.get("stage"),
                        "validator_name": step.get("validator_name"),
                        "error_details": step.get("error_details"),
                        "rejected_variables": step.get("rejected_variables", []),
                        "validation_errors": step.get("validation_errors", []),
                        "duration_ms": step.get("duration_ms")
                    })

        # 최신순으로 정렬하고 제한
        failures.sort(key=lambda x: x.get("request_timestamp", ""), reverse=True)
        failures = failures[:limit]

        return {
            "count": len(failures),
            "failures": failures
        }
    except Exception as e:
        logger.error(f"검증 실패 조회 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ================================================
# 성능 분석
# ================================================

@router.get("/performance/overview")
async def get_performance_overview():
    """성능 개요"""
    try:
        stats = monitoring_service.get_statistics()
        recent_requests = monitoring_service.get_recent_requests(limit=100)

        # 최근 요청들의 성능 분석
        durations = []
        success_count = 0
        failure_count = 0

        for request in recent_requests:
            if request.get("duration_ms"):
                durations.append(request["duration_ms"])

            if request.get("status") == "completed":
                success_count += 1
            elif request.get("status") == "failed":
                failure_count += 1

        # 성능 메트릭 계산
        if durations:
            avg_duration = sum(durations) / len(durations)
            min_duration = min(durations)
            max_duration = max(durations)
            # 90th percentile
            sorted_durations = sorted(durations)
            p90_index = int(len(sorted_durations) * 0.9)
            p90_duration = sorted_durations[p90_index] if sorted_durations else 0
        else:
            avg_duration = min_duration = max_duration = p90_duration = 0

        return {
            "request_metrics": {
                "total_requests": len(recent_requests),
                "success_count": success_count,
                "failure_count": failure_count,
                "success_rate": (success_count / len(recent_requests) * 100) if recent_requests else 0
            },
            "performance_metrics": {
                "average_duration_ms": avg_duration,
                "min_duration_ms": min_duration,
                "max_duration_ms": max_duration,
                "p90_duration_ms": p90_duration,
                "sample_size": len(durations)
            },
            "validation_performance": stats.get("validation_statistics", {})
        }
    except Exception as e:
        logger.error(f"성능 개요 조회 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/performance/trends")
async def get_performance_trends(
    hours: int = Query(24, ge=1, le=168, description="분석할 시간 범위 (시간)")
):
    """성능 트렌드 분석"""
    try:
        # 현재는 메모리 기반이므로 제한적인 트렌드 분석
        recent_requests = monitoring_service.get_recent_requests(limit=500)

        # 시간대별 그룹핑 (1시간 단위)
        from collections import defaultdict
        hourly_data = defaultdict(lambda: {"requests": 0, "successes": 0, "durations": []})

        cutoff_time = datetime.now() - timedelta(hours=hours)

        for request in recent_requests:
            timestamp_str = request.get("timestamp")
            if not timestamp_str:
                continue

            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                if timestamp < cutoff_time:
                    continue

                hour_key = timestamp.strftime("%Y-%m-%d %H:00:00")
                hourly_data[hour_key]["requests"] += 1

                if request.get("status") == "completed":
                    hourly_data[hour_key]["successes"] += 1

                if request.get("duration_ms"):
                    hourly_data[hour_key]["durations"].append(request["duration_ms"])

            except (ValueError, TypeError):
                continue

        # 트렌드 데이터 구성
        trends = []
        for hour, data in sorted(hourly_data.items()):
            avg_duration = sum(data["durations"]) / len(data["durations"]) if data["durations"] else 0
            success_rate = (data["successes"] / data["requests"] * 100) if data["requests"] > 0 else 0

            trends.append({
                "timestamp": hour,
                "request_count": data["requests"],
                "success_count": data["successes"],
                "success_rate": success_rate,
                "average_duration_ms": avg_duration
            })

        return {
            "period_hours": hours,
            "data_points": len(trends),
            "trends": trends
        }
    except Exception as e:
        logger.error(f"성능 트렌드 조회 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ================================================
# 사용자 분석
# ================================================

@router.get("/users/activity")
async def get_user_activity(
    limit: int = Query(10, ge=1, le=50, description="조회할 사용자 수")
):
    """사용자별 활동 분석"""
    try:
        recent_requests = monitoring_service.get_recent_requests(limit=500)

        # 사용자별 통계 집계
        from collections import defaultdict
        user_stats = defaultdict(lambda: {
            "request_count": 0,
            "success_count": 0,
            "failure_count": 0,
            "total_duration_ms": 0,
            "last_activity": None
        })

        for request in recent_requests:
            user_name = request.get("user_name", "익명")
            user_email = request.get("user_email", "")

            user_key = f"{user_name} ({user_email})" if user_email else user_name

            stats = user_stats[user_key]
            stats["request_count"] += 1

            if request.get("status") == "completed":
                stats["success_count"] += 1
            elif request.get("status") == "failed":
                stats["failure_count"] += 1

            if request.get("duration_ms"):
                stats["total_duration_ms"] += request["duration_ms"]

            timestamp_str = request.get("timestamp")
            if timestamp_str and (not stats["last_activity"] or timestamp_str > stats["last_activity"]):
                stats["last_activity"] = timestamp_str

        # 요청 수별로 정렬하고 상위 사용자들만 반환
        sorted_users = sorted(
            [(user, stats) for user, stats in user_stats.items()],
            key=lambda x: x[1]["request_count"],
            reverse=True
        )[:limit]

        # 결과 포맷팅
        user_activities = []
        for user, stats in sorted_users:
            avg_duration = (stats["total_duration_ms"] / stats["request_count"]) if stats["request_count"] > 0 else 0
            success_rate = (stats["success_count"] / stats["request_count"] * 100) if stats["request_count"] > 0 else 0

            user_activities.append({
                "user": user,
                "request_count": stats["request_count"],
                "success_count": stats["success_count"],
                "failure_count": stats["failure_count"],
                "success_rate": success_rate,
                "average_duration_ms": avg_duration,
                "last_activity": stats["last_activity"]
            })

        return {
            "total_users": len(user_stats),
            "top_users": user_activities
        }
    except Exception as e:
        logger.error(f"사용자 활동 분석 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ================================================
# 시스템 상태
# ================================================

@router.get("/health")
async def get_monitoring_health():
    """모니터링 시스템 상태"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "active_requests": len(monitoring_service.active_requests),
        "completed_requests": len(monitoring_service.completed_requests),
        "memory_usage": {
            "max_completed_requests": monitoring_service.max_completed_requests,
            "current_completed_requests": len(monitoring_service.completed_requests)
        }
    }