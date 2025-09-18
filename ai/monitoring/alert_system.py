"""
알림 및 임계값 모니터링 시스템

실시간 메트릭 기반 알림 시스템:
- 임계값 설정 및 모니터링
- 다양한 알림 채널 지원 (콘솔, 이메일, 슬랙)
- 알림 히스토리 관리
- 자동 복구 감지
"""
import time
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, asdict
from enum import Enum
import json
import logging

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from .metrics_collector import MetricsCollector
except ImportError:
    from metrics_collector import MetricsCollector


class AlertSeverity(Enum):
    """알림 심각도"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertType(Enum):
    """알림 유형"""
    PERFORMANCE_DEGRADATION = "performance_degradation"
    HIGH_ERROR_RATE = "high_error_rate"
    SYSTEM_DOWN = "system_down"
    MEMORY_USAGE = "memory_usage"
    RESPONSE_TIME = "response_time"
    SUCCESS_RATE = "success_rate"
    STAGE_FAILURE = "stage_failure"


@dataclass
class AlertRule:
    """알림 규칙 정의"""
    name: str
    alert_type: AlertType
    severity: AlertSeverity
    metric_path: str  # 메트릭 경로 (예: "performance.avg_total_time")
    threshold: float
    comparison: str  # "gt", "lt", "gte", "lte", "eq"
    duration_seconds: int  # 지속 시간 (초)
    enabled: bool = True
    cooldown_seconds: int = 300  # 알림 간격 (5분)


@dataclass
class Alert:
    """알림 객체"""
    id: str
    rule_name: str
    alert_type: AlertType
    severity: AlertSeverity
    message: str
    metric_value: float
    threshold: float
    timestamp: datetime
    resolved: bool = False
    resolved_at: Optional[datetime] = None


class AlertChannel:
    """알림 채널 기본 클래스"""

    async def send_alert(self, alert: Alert) -> bool:
        """알림 전송"""
        raise NotImplementedError


class ConsoleAlertChannel(AlertChannel):
    """콘솔 알림 채널"""

    def __init__(self):
        self.logger = logging.getLogger("alert_system")

    async def send_alert(self, alert: Alert) -> bool:
        """콘솔에 알림 출력"""
        try:
            severity_icons = {
                AlertSeverity.INFO: "🔵",
                AlertSeverity.WARNING: "🟡",
                AlertSeverity.ERROR: "🔴",
                AlertSeverity.CRITICAL: "🚨"
            }

            icon = severity_icons.get(alert.severity, "📢")
            timestamp = alert.timestamp.strftime("%Y-%m-%d %H:%M:%S")

            message = f"{icon} [{alert.severity.value.upper()}] {timestamp}"
            message += f"\n규칙: {alert.rule_name}"
            message += f"\n메시지: {alert.message}"
            message += f"\n현재값: {alert.metric_value}, 임계값: {alert.threshold}"
            message += f"\n알림 ID: {alert.id}"

            if alert.resolved:
                message += f"\n✅ 해결됨: {alert.resolved_at.strftime('%H:%M:%S')}"

            print("\n" + "="*60)
            print(message)
            print("="*60)

            # 로그에도 기록
            self.logger.info(f"Alert: {alert.rule_name} - {alert.message}")

            return True

        except Exception as e:
            print(f"콘솔 알림 전송 실패: {e}")
            return False


class EmailAlertChannel(AlertChannel):
    """이메일 알림 채널 (구현 예시)"""

    def __init__(self, smtp_server: str, port: int, username: str, password: str, recipients: List[str]):
        self.smtp_server = smtp_server
        self.port = port
        self.username = username
        self.password = password
        self.recipients = recipients

    async def send_alert(self, alert: Alert) -> bool:
        """이메일 알림 전송 (실제 구현은 SMTP 라이브러리 필요)"""
        try:
            # 실제 구현에서는 smtplib나 aiosmtplib 사용
            print(f"📧 이메일 알림 전송됨: {alert.rule_name} to {', '.join(self.recipients)}")
            return True
        except Exception as e:
            print(f"이메일 알림 전송 실패: {e}")
            return False


class SlackAlertChannel(AlertChannel):
    """Slack 알림 채널 (구현 예시)"""

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    async def send_alert(self, alert: Alert) -> bool:
        """Slack 알림 전송 (실제 구현은 requests 라이브러리 필요)"""
        try:
            # 실제 구현에서는 requests나 aiohttp 사용
            print(f"💬 Slack 알림 전송됨: {alert.rule_name}")
            return True
        except Exception as e:
            print(f"Slack 알림 전송 실패: {e}")
            return False


class AlertSystem:
    """알림 시스템 메인 클래스"""

    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics_collector = metrics_collector
        self.rules: Dict[str, AlertRule] = {}
        self.channels: List[AlertChannel] = []
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: List[Alert] = []
        self.last_alert_times: Dict[str, datetime] = {}
        self.rule_violation_start_times: Dict[str, datetime] = {}

        # 기본 규칙 설정
        self._setup_default_rules()

        # 기본 콘솔 채널 추가
        self.add_channel(ConsoleAlertChannel())

        # 모니터링 실행 상태
        self.monitoring_task = None
        self.is_monitoring = False

    def _setup_default_rules(self):
        """기본 알림 규칙 설정"""
        default_rules = [
            AlertRule(
                name="높은_응답시간",
                alert_type=AlertType.RESPONSE_TIME,
                severity=AlertSeverity.WARNING,
                metric_path="performance.avg_total_time",
                threshold=5.0,
                comparison="gt",
                duration_seconds=60
            ),
            AlertRule(
                name="매우_높은_응답시간",
                alert_type=AlertType.RESPONSE_TIME,
                severity=AlertSeverity.ERROR,
                metric_path="performance.avg_total_time",
                threshold=10.0,
                comparison="gt",
                duration_seconds=30
            ),
            AlertRule(
                name="낮은_성공률",
                alert_type=AlertType.SUCCESS_RATE,
                severity=AlertSeverity.WARNING,
                metric_path="performance.success_rate",
                threshold=90.0,
                comparison="lt",
                duration_seconds=120
            ),
            AlertRule(
                name="매우_낮은_성공률",
                alert_type=AlertType.SUCCESS_RATE,
                severity=AlertSeverity.CRITICAL,
                metric_path="performance.success_rate",
                threshold=80.0,
                comparison="lt",
                duration_seconds=60
            ),
            AlertRule(
                name="높은_오류율",
                alert_type=AlertType.HIGH_ERROR_RATE,
                severity=AlertSeverity.ERROR,
                metric_path="session_stats.error_rate",
                threshold=10.0,
                comparison="gt",
                duration_seconds=60
            ),
            AlertRule(
                name="GPT_오류율_높음",
                alert_type=AlertType.STAGE_FAILURE,
                severity=AlertSeverity.WARNING,
                metric_path="errors.gpt_error_rate",
                threshold=20.0,
                comparison="gt",
                duration_seconds=300
            )
        ]

        for rule in default_rules:
            self.add_rule(rule)

    def add_rule(self, rule: AlertRule):
        """알림 규칙 추가"""
        self.rules[rule.name] = rule
        print(f"알림 규칙 추가됨: {rule.name}")

    def remove_rule(self, rule_name: str):
        """알림 규칙 제거"""
        if rule_name in self.rules:
            del self.rules[rule_name]
            print(f"알림 규칙 제거됨: {rule_name}")

    def add_channel(self, channel: AlertChannel):
        """알림 채널 추가"""
        self.channels.append(channel)
        print(f"알림 채널 추가됨: {type(channel).__name__}")

    def get_metric_value(self, data: Dict[str, Any], metric_path: str) -> Optional[float]:
        """메트릭 경로에서 값 추출"""
        try:
            keys = metric_path.split('.')
            value = data

            for key in keys:
                if isinstance(value, dict) and key in value:
                    value = value[key]
                else:
                    return None

            return float(value) if value is not None else None

        except (ValueError, TypeError):
            return None

    def check_rule_violation(self, rule: AlertRule, metric_value: float) -> bool:
        """규칙 위반 확인"""
        if rule.comparison == "gt":
            return metric_value > rule.threshold
        elif rule.comparison == "gte":
            return metric_value >= rule.threshold
        elif rule.comparison == "lt":
            return metric_value < rule.threshold
        elif rule.comparison == "lte":
            return metric_value <= rule.threshold
        elif rule.comparison == "eq":
            return metric_value == rule.threshold
        else:
            return False

    async def check_alerts(self):
        """알림 확인 및 처리"""
        try:
            # 현재 메트릭 데이터 수집
            current_stats = self.metrics_collector.get_current_session_stats()
            performance_metrics = self.metrics_collector.get_performance_metrics()
            error_summary = self.metrics_collector.get_error_summary()

            # 통합 메트릭 데이터
            metrics_data = {
                "session_stats": current_stats,
                "performance": performance_metrics,
                "errors": error_summary
            }

            current_time = datetime.now()

            # 각 규칙에 대해 검사
            for rule_name, rule in self.rules.items():
                if not rule.enabled:
                    continue

                metric_value = self.get_metric_value(metrics_data, rule.metric_path)
                if metric_value is None:
                    continue

                is_violation = self.check_rule_violation(rule, metric_value)

                if is_violation:
                    # 위반 시작 시간 기록
                    if rule_name not in self.rule_violation_start_times:
                        self.rule_violation_start_times[rule_name] = current_time

                    # 지속 시간 확인
                    violation_duration = (current_time - self.rule_violation_start_times[rule_name]).total_seconds()

                    if violation_duration >= rule.duration_seconds:
                        # 쿨다운 시간 확인
                        if self._should_send_alert(rule_name, current_time, rule.cooldown_seconds):
                            await self._create_and_send_alert(rule, metric_value, current_time)
                else:
                    # 위반이 해결된 경우
                    if rule_name in self.rule_violation_start_times:
                        del self.rule_violation_start_times[rule_name]

                    # 활성 알림이 있는 경우 해결됨으로 마킹
                    alert_key = f"{rule_name}_{rule.alert_type.value}"
                    if alert_key in self.active_alerts:
                        await self._resolve_alert(alert_key, current_time)

        except Exception as e:
            print(f"알림 확인 중 오류: {e}")

    def _should_send_alert(self, rule_name: str, current_time: datetime, cooldown_seconds: int) -> bool:
        """쿨다운 시간을 고려하여 알림 전송 여부 결정"""
        if rule_name not in self.last_alert_times:
            return True

        time_since_last_alert = (current_time - self.last_alert_times[rule_name]).total_seconds()
        return time_since_last_alert >= cooldown_seconds

    async def _create_and_send_alert(self, rule: AlertRule, metric_value: float, timestamp: datetime):
        """알림 생성 및 전송"""
        alert_id = f"{rule.name}_{rule.alert_type.value}_{int(timestamp.timestamp())}"
        alert_key = f"{rule.name}_{rule.alert_type.value}"

        # 메시지 생성
        message = self._generate_alert_message(rule, metric_value)

        # 알림 객체 생성
        alert = Alert(
            id=alert_id,
            rule_name=rule.name,
            alert_type=rule.alert_type,
            severity=rule.severity,
            message=message,
            metric_value=metric_value,
            threshold=rule.threshold,
            timestamp=timestamp
        )

        # 활성 알림에 추가
        self.active_alerts[alert_key] = alert
        self.alert_history.append(alert)
        self.last_alert_times[rule.name] = timestamp

        # 모든 채널로 알림 전송
        for channel in self.channels:
            try:
                await channel.send_alert(alert)
            except Exception as e:
                print(f"알림 전송 실패 ({type(channel).__name__}): {e}")

    async def _resolve_alert(self, alert_key: str, resolved_time: datetime):
        """알림 해결 처리"""
        if alert_key in self.active_alerts:
            alert = self.active_alerts[alert_key]
            alert.resolved = True
            alert.resolved_at = resolved_time

            # 해결 알림 전송
            resolution_message = f"✅ 알림 해결됨: {alert.rule_name} - {alert.message}"

            # 콘솔에만 해결 알림 출력
            print(f"\n{'='*60}")
            print(f"🟢 알림 해결됨: {alert.rule_name}")
            print(f"해결 시간: {resolved_time.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"지속 시간: {(resolved_time - alert.timestamp).total_seconds():.1f}초")
            print(f"{'='*60}")

            # 활성 알림에서 제거
            del self.active_alerts[alert_key]

    def _generate_alert_message(self, rule: AlertRule, metric_value: float) -> str:
        """알림 메시지 생성"""
        messages = {
            AlertType.RESPONSE_TIME: f"응답 시간이 임계값을 초과했습니다. 현재: {metric_value:.2f}초, 임계값: {rule.threshold}초",
            AlertType.SUCCESS_RATE: f"성공률이 임계값 아래로 떨어졌습니다. 현재: {metric_value:.1f}%, 임계값: {rule.threshold}%",
            AlertType.HIGH_ERROR_RATE: f"오류율이 높습니다. 현재: {metric_value:.1f}%, 임계값: {rule.threshold}%",
            AlertType.STAGE_FAILURE: f"단계별 처리에서 높은 오류율이 감지되었습니다. 현재: {metric_value:.1f}%, 임계값: {rule.threshold}%",
            AlertType.PERFORMANCE_DEGRADATION: f"성능 저하가 감지되었습니다. 현재: {metric_value:.2f}, 임계값: {rule.threshold}",
            AlertType.SYSTEM_DOWN: f"시스템 다운이 감지되었습니다. 현재: {metric_value}, 임계값: {rule.threshold}",
            AlertType.MEMORY_USAGE: f"메모리 사용량이 높습니다. 현재: {metric_value:.1f}%, 임계값: {rule.threshold}%"
        }

        return messages.get(rule.alert_type, f"알림: {rule.metric_path} = {metric_value} (임계값: {rule.threshold})")

    async def start_monitoring(self, check_interval: int = 30):
        """모니터링 시작"""
        if self.is_monitoring:
            print("이미 모니터링이 실행 중입니다.")
            return

        self.is_monitoring = True
        print(f"알림 시스템 모니터링 시작됨 (확인 간격: {check_interval}초)")

        try:
            while self.is_monitoring:
                await self.check_alerts()
                await asyncio.sleep(check_interval)
        except Exception as e:
            print(f"모니터링 중 오류: {e}")
        finally:
            self.is_monitoring = False

    def stop_monitoring(self):
        """모니터링 중지"""
        self.is_monitoring = False
        print("알림 시스템 모니터링이 중지되었습니다.")

    def get_alert_summary(self) -> Dict[str, Any]:
        """알림 요약 정보"""
        now = datetime.now()
        last_24h = now - timedelta(hours=24)

        recent_alerts = [alert for alert in self.alert_history if alert.timestamp >= last_24h]

        return {
            "active_alerts": len(self.active_alerts),
            "total_alerts_24h": len(recent_alerts),
            "critical_alerts_24h": len([a for a in recent_alerts if a.severity == AlertSeverity.CRITICAL]),
            "error_alerts_24h": len([a for a in recent_alerts if a.severity == AlertSeverity.ERROR]),
            "warning_alerts_24h": len([a for a in recent_alerts if a.severity == AlertSeverity.WARNING]),
            "rules_enabled": len([r for r in self.rules.values() if r.enabled]),
            "rules_total": len(self.rules),
            "channels_count": len(self.channels)
        }

    def get_active_alerts(self) -> List[Dict[str, Any]]:
        """활성 알림 목록"""
        return [asdict(alert) for alert in self.active_alerts.values()]

    def get_alert_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """알림 히스토리"""
        recent_alerts = sorted(self.alert_history, key=lambda x: x.timestamp, reverse=True)[:limit]
        return [asdict(alert) for alert in recent_alerts]

    def get_rules_config(self) -> List[Dict[str, Any]]:
        """규칙 설정 정보"""
        return [asdict(rule) for rule in self.rules.values()]


# 사용 예시
async def main():
    """알림 시스템 테스트"""
    # 메트릭 수집기 생성
    metrics_collector = MetricsCollector()

    # 알림 시스템 생성
    alert_system = AlertSystem(metrics_collector)

    # 추가 알림 채널 설정 (예시)
    # alert_system.add_channel(EmailAlertChannel("smtp.gmail.com", 587, "user", "pass", ["admin@company.com"]))
    # alert_system.add_channel(SlackAlertChannel("https://hooks.slack.com/services/..."))

    # 커스텀 규칙 추가 예시
    custom_rule = AlertRule(
        name="극도로_높은_응답시간",
        alert_type=AlertType.RESPONSE_TIME,
        severity=AlertSeverity.CRITICAL,
        metric_path="performance.avg_total_time",
        threshold=15.0,
        comparison="gt",
        duration_seconds=10,
        cooldown_seconds=60
    )
    alert_system.add_rule(custom_rule)

    # 모니터링 시작 (백그라운드에서 실행)
    monitoring_task = asyncio.create_task(alert_system.start_monitoring(check_interval=10))

    try:
        # 테스트용 메트릭 시뮬레이션
        print("테스트 메트릭 시뮬레이션 시작...")
        for i in range(20):
            # 임계값을 초과하는 메트릭 시뮬레이션
            if i > 5:  # 6번째부터 높은 응답시간 시뮬레이션
                metrics_collector.record_validation_complete(
                    session_id=f"test_session_{i}",
                    total_time=12.0,  # 높은 응답시간
                    is_success=(i % 3 != 0),  # 성공률 약 67%
                    stage_metrics={
                        "constraint_validation": {"processing_time": 2.0, "success": True},
                        "semantic_validation": {"processing_time": 4.0, "success": True},
                        "gpt_analysis": {"processing_time": 6.0, "success": (i % 3 != 0)}
                    }
                )
            else:
                # 정상 메트릭
                metrics_collector.record_validation_complete(
                    session_id=f"test_session_{i}",
                    total_time=2.0,
                    is_success=True,
                    stage_metrics={
                        "constraint_validation": {"processing_time": 0.5, "success": True},
                        "semantic_validation": {"processing_time": 0.8, "success": True},
                        "gpt_analysis": {"processing_time": 0.7, "success": True}
                    }
                )

            await asyncio.sleep(15)  # 15초 간격으로 메트릭 생성

        # 잠시 더 대기하여 알림 확인
        await asyncio.sleep(30)

    except KeyboardInterrupt:
        print("\n테스트 중단됨")
    finally:
        alert_system.stop_monitoring()
        monitoring_task.cancel()

        # 최종 요약 출력
        summary = alert_system.get_alert_summary()
        print(f"\n최종 알림 요약: {summary}")


if __name__ == "__main__":
    asyncio.run(main())