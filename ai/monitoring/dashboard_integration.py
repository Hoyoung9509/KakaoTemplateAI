"""
모니터링 대시보드 통합 실행기

전체 모니터링 시스템을 통합하여 실행:
- 메트릭 수집기
- 실시간 대시보드
- 알림 시스템
- 검증 파이프라인과의 통합
"""
import asyncio
import uvicorn
from fastapi import FastAPI
from typing import Optional
import signal
import sys
from contextlib import asynccontextmanager

import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from .metrics_collector import MetricsCollector
    from .alert_system import AlertSystem
    from .dashboard_app import app as dashboard_app
    from ..validators.validator_pipeline import ValidationPipeline
    from ..services.chromadb_service import ChromaDBService
except ImportError:
    from metrics_collector import MetricsCollector
    from alert_system import AlertSystem
    from dashboard_app import app as dashboard_app
    from validators.validator_pipeline import ValidationPipeline
    from services.chromadb_service import ChromaDBService


class MonitoringDashboardIntegration:
    """모니터링 대시보드 통합 클래스"""

    def __init__(self):
        self.metrics_collector = MetricsCollector()
        self.alert_system = AlertSystem(self.metrics_collector)
        self.validation_pipeline = None
        self.alert_monitoring_task = None
        self.test_data_task = None
        self.is_running = False

    async def initialize(self):
        """시스템 초기화"""
        print("🚀 모니터링 대시보드 시스템 초기화 중...")

        try:
            # ChromaDB 서비스 초기화
            shared_db = ChromaDBService(collection_name="monitoring_test")

            # 검증 파이프라인 초기화
            self.validation_pipeline = ValidationPipeline(vector_db_manager=shared_db)

            # 메트릭 수집기와 검증 파이프라인 연결
            self._integrate_pipeline_monitoring()

            # 알림 시스템 설정
            await self._setup_alert_system()

            print("✅ 모니터링 시스템 초기화 완료")

        except Exception as e:
            print(f"❌ 초기화 실패: {e}")
            raise

    def _integrate_pipeline_monitoring(self):
        """검증 파이프라인과 모니터링 통합"""
        # 원본 validate 메서드 백업
        original_validate = self.validation_pipeline.validate

        def monitored_validate(template_data):
            """모니터링이 통합된 검증 메서드"""
            import time
            from datetime import datetime

            session_id = f"session_{int(datetime.now().timestamp())}"
            start_time = time.time()

            # 검증 시작 기록
            self.metrics_collector.record_validation_start(session_id, template_data)

            try:
                # 실제 검증 수행
                result = original_validate(template_data)

                # 성공 시 메트릭 기록
                total_time = time.time() - start_time
                stage_metrics = self._extract_stage_metrics(result)

                self.metrics_collector.record_validation_complete(
                    session_id=session_id,
                    total_time=total_time,
                    is_success=result.get('final_result', {}).get('is_valid', False),
                    stage_metrics=stage_metrics
                )

                return result

            except Exception as e:
                # 오류 시 메트릭 기록
                total_time = time.time() - start_time
                self.metrics_collector.record_validation_error(
                    session_id=session_id,
                    error_stage="unknown",
                    error_type=type(e).__name__,
                    error_message=str(e),
                    total_time=total_time
                )
                raise

        # 검증 메서드 교체
        self.validation_pipeline.validate = monitored_validate

    def _extract_stage_metrics(self, validation_result):
        """검증 결과에서 단계별 메트릭 추출"""
        stage_metrics = {}

        try:
            # 제약 검증 메트릭
            constraint_result = validation_result.get('constraint_result', {})
            if constraint_result:
                stage_metrics['constraint_validation'] = {
                    'processing_time': constraint_result.get('details', {}).get('validation_time', 0),
                    'success': constraint_result.get('is_valid', False),
                    'error_count': len(constraint_result.get('errors', []))
                }

            # 의미적 검증 메트릭
            semantic_result = validation_result.get('semantic_result', {})
            if semantic_result:
                stage_metrics['semantic_validation'] = {
                    'processing_time': semantic_result.get('details', {}).get('validation_time', 0),
                    'success': semantic_result.get('is_valid', False),
                    'error_count': len(semantic_result.get('errors', []))
                }

            # GPT 분석 메트릭 (의미적 검증 내부)
            semantic_details = semantic_result.get('details', {})
            if 'contextual_check' in semantic_details:
                gpt_errors = semantic_details['contextual_check'].get('errors', [])
                stage_metrics['gpt_analysis'] = {
                    'processing_time': 0,  # GPT 응답시간은 별도 추적 필요
                    'success': len(gpt_errors) == 0,
                    'error_count': len(gpt_errors)
                }

        except Exception as e:
            print(f"단계별 메트릭 추출 중 오류: {e}")

        return stage_metrics

    async def _setup_alert_system(self):
        """알림 시스템 설정"""
        print("🔔 알림 시스템 설정 중...")

        # 기본 규칙은 AlertSystem에서 자동 설정됨
        # 추가 커스텀 규칙이 필요한 경우 여기서 설정

        print("✅ 알림 시스템 설정 완료")

    async def start_monitoring(self):
        """모니터링 시작"""
        if self.is_running:
            print("⚠️ 이미 모니터링이 실행 중입니다.")
            return

        self.is_running = True
        print("🔄 모니터링 시작...")

        # 알림 모니터링 시작
        self.alert_monitoring_task = asyncio.create_task(
            self.alert_system.start_monitoring(check_interval=10)
        )

        # 테스트 데이터 생성 시작 (데모용)
        self.test_data_task = asyncio.create_task(
            self._generate_test_data()
        )

        print("✅ 모니터링 시작됨")

    async def stop_monitoring(self):
        """모니터링 중지"""
        if not self.is_running:
            return

        self.is_running = False
        print("🛑 모니터링 중지 중...")

        # 알림 모니터링 중지
        if self.alert_monitoring_task:
            self.alert_system.stop_monitoring()
            self.alert_monitoring_task.cancel()

        # 테스트 데이터 생성 중지
        if self.test_data_task:
            self.test_data_task.cancel()

        print("✅ 모니터링 중지됨")

    async def _generate_test_data(self):
        """테스트 데이터 생성 (데모용)"""
        import random
        import time

        print("🧪 테스트 데이터 생성 시작 (실제 운영에서는 비활성화)")

        test_templates = [
            {
                "template_text": "안녕하세요 #{customer_name}님, 주문이 완료되었습니다.",
                "category": "transaction",
                "variables_detected": {"customer_name": "홍길동"}
            },
            {
                "template_text": "🎉 특별 할인 이벤트! #{discount_rate}% 할인",
                "category": "marketing",
                "variables_detected": {"discount_rate": "20"}
            },
            {
                "template_text": "배송이 시작되었습니다. 운송장번호: #{tracking_number}",
                "category": "notification",
                "variables_detected": {"tracking_number": "123456789"}
            }
        ]

        try:
            while self.is_running:
                # 랜덤 템플릿 선택
                template_data = random.choice(test_templates)

                # 랜덤 지연 추가 (성능 시뮬레이션)
                processing_delay = random.uniform(0.5, 3.0)

                # 때때로 높은 지연 시뮬레이션 (알림 테스트용)
                if random.random() < 0.1:  # 10% 확률
                    processing_delay = random.uniform(8.0, 15.0)

                session_id = f"demo_session_{int(time.time())}"

                # 검증 시작 기록
                self.metrics_collector.record_validation_start(session_id, template_data)

                # 처리 시간 시뮬레이션
                await asyncio.sleep(processing_delay)

                # 성공/실패 시뮬레이션
                is_success = random.random() > 0.05  # 95% 성공률

                if is_success:
                    # 성공 시 단계별 메트릭 시뮬레이션
                    stage_metrics = {
                        "pre_validation": {
                            "processing_time": random.uniform(0.1, 0.3),
                            "success": True
                        },
                        "constraint_validation": {
                            "processing_time": random.uniform(0.3, 0.8),
                            "success": True
                        },
                        "semantic_validation": {
                            "processing_time": random.uniform(0.5, 1.2),
                            "success": True
                        },
                        "gpt_analysis": {
                            "processing_time": random.uniform(1.0, 3.0),
                            "success": random.random() > 0.1  # GPT는 90% 성공률
                        }
                    }

                    self.metrics_collector.record_validation_complete(
                        session_id=session_id,
                        total_time=processing_delay,
                        is_success=True,
                        stage_metrics=stage_metrics
                    )
                else:
                    # 실패 시 오류 기록
                    error_stages = ["constraint_validation", "semantic_validation", "gpt_analysis"]
                    error_stage = random.choice(error_stages)

                    self.metrics_collector.record_validation_error(
                        session_id=session_id,
                        error_stage=error_stage,
                        error_type="ValidationError",
                        error_message=f"테스트 오류 - {error_stage}",
                        total_time=processing_delay
                    )

                # 다음 테스트까지 대기
                await asyncio.sleep(random.uniform(5, 15))

        except asyncio.CancelledError:
            print("🧪 테스트 데이터 생성 중지됨")

    def get_system_status(self):
        """시스템 상태 정보"""
        alert_summary = self.alert_system.get_alert_summary()
        metrics_summary = self.metrics_collector.get_current_session_stats()

        return {
            "monitoring_status": {
                "is_running": self.is_running,
                "alert_monitoring": self.alert_system.is_monitoring,
                "metrics_collection": True
            },
            "metrics_summary": metrics_summary,
            "alert_summary": alert_summary,
            "active_alerts": self.alert_system.get_active_alerts()
        }


# 전역 통합 인스턴스
integration = MonitoringDashboardIntegration()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI 애플리케이션 라이프사이클 관리"""
    # 시작 시
    print("🚀 모니터링 대시보드 시스템 시작...")
    await integration.initialize()
    await integration.start_monitoring()

    # 신호 핸들러 설정
    def signal_handler(signum, frame):
        print("\n🛑 종료 신호 수신됨...")
        asyncio.create_task(integration.stop_monitoring())
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    yield

    # 종료 시
    print("🛑 모니터링 대시보드 시스템 종료...")
    await integration.stop_monitoring()


# FastAPI 앱에 라이프사이클 적용
dashboard_app.router.lifespan_context = lifespan


# 추가 API 엔드포인트
@dashboard_app.get("/api/system/status")
async def get_system_status():
    """시스템 상태 조회"""
    return integration.get_system_status()


@dashboard_app.get("/api/alerts/active")
async def get_active_alerts():
    """활성 알림 조회"""
    return integration.alert_system.get_active_alerts()


@dashboard_app.get("/api/alerts/history")
async def get_alert_history(limit: int = 50):
    """알림 히스토리 조회"""
    return integration.alert_system.get_alert_history(limit)


@dashboard_app.get("/api/metrics/detailed")
async def get_detailed_metrics():
    """상세 메트릭 조회"""
    return {
        "session_stats": integration.metrics_collector.get_current_session_stats(),
        "performance_metrics": integration.metrics_collector.get_performance_metrics(),
        "error_summary": integration.metrics_collector.get_error_summary(),
        "system_health": integration.metrics_collector.get_system_health(),
        "session_summary": integration.metrics_collector.get_session_summary()
    }


# 검증 파이프라인 테스트 엔드포인트
@dashboard_app.post("/api/test/validate")
async def test_validation(template_data: dict):
    """검증 테스트 (실제 검증 파이프라인 호출)"""
    try:
        if integration.validation_pipeline:
            result = integration.validation_pipeline.validate(template_data)
            return {"status": "success", "result": result}
        else:
            return {"status": "error", "message": "검증 파이프라인이 초기화되지 않았습니다."}
    except Exception as e:
        return {"status": "error", "message": str(e)}


def run_dashboard(host: str = "127.0.0.1", port: int = 8000, reload: bool = False):
    """대시보드 실행"""
    print(f"🌐 모니터링 대시보드 시작 중...")
    print(f"📊 대시보드 URL: http://{host}:{port}")
    print(f"🔍 API 문서: http://{host}:{port}/docs")
    print(f"⚡ 실시간 모니터링: http://{host}:{port}/ws/metrics")

    uvicorn.run(
        dashboard_app,
        host=host,
        port=port,
        reload=reload,
        log_level="info",
        access_log=True
    )


if __name__ == "__main__":
    run_dashboard(reload=True)