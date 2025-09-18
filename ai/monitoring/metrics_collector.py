"""
성능 메트릭 수집기 - 검증 시스템의 실시간 성능 데이터 수집

단계별 메트릭:
1단계: 사전 검증 (Pre-validation)
2단계: 제약 검증 (Constraint Validation)
3단계: 의미적 검증 (Semantic Validation)
4단계: GPT 분석 (GPT Analysis)
5단계: 최종 결과 (Final Result)
"""
import time
import json
import threading
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from collections import deque, defaultdict
from enum import Enum


class ValidationStage(Enum):
    """검증 단계"""
    PRE_VALIDATION = "pre_validation"
    CONSTRAINT_VALIDATION = "constraint_validation"
    SEMANTIC_VALIDATION = "semantic_validation"
    GPT_ANALYSIS = "gpt_analysis"
    FINAL_RESULT = "final_result"


class MetricType(Enum):
    """메트릭 타입"""
    COUNTER = "counter"
    TIMER = "timer"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"


@dataclass
class StageMetric:
    """단계별 메트릭"""
    stage: ValidationStage
    success: bool
    duration: float
    timestamp: datetime
    error_message: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


@dataclass
class ValidationSession:
    """검증 세션"""
    session_id: str
    template_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    total_duration: Optional[float] = None
    final_result: Optional[bool] = None
    stage_metrics: List[StageMetric] = None

    def __post_init__(self):
        if self.stage_metrics is None:
            self.stage_metrics = []


class MetricsCollector:
    """실시간 메트릭 수집기"""

    def __init__(self, max_sessions: int = 1000, retention_hours: int = 24):
        """
        Args:
            max_sessions: 메모리에 보관할 최대 세션 수
            retention_hours: 데이터 보관 시간 (시간)
        """
        self.max_sessions = max_sessions
        self.retention_hours = retention_hours

        # 스레드 안전성을 위한 락
        self._lock = threading.RLock()

        # 세션 데이터 저장소
        self.sessions: deque[ValidationSession] = deque(maxlen=max_sessions)
        self.active_sessions: Dict[str, ValidationSession] = {}

        # 실시간 통계
        self.realtime_stats = {
            'total_validations': 0,
            'successful_validations': 0,
            'failed_validations': 0,
            'avg_total_duration': 0.0,
            'avg_stage_durations': {stage.value: 0.0 for stage in ValidationStage},
            'current_success_rate': 0.0,
            'current_load': 0,  # 현재 처리 중인 세션 수
            'last_updated': datetime.now()
        }

        # 단계별 상세 통계
        self.stage_stats = {
            stage.value: {
                'total_count': 0,
                'success_count': 0,
                'failure_count': 0,
                'avg_duration': 0.0,
                'min_duration': float('inf'),
                'max_duration': 0.0,
                'recent_durations': deque(maxlen=100),  # 최근 100개 기록
                'error_types': defaultdict(int)
            }
            for stage in ValidationStage
        }

        # 시계열 데이터 (1분 단위)
        self.timeseries_data = deque(maxlen=60*24)  # 24시간 데이터

        # 자동 정리 스레드 시작
        self._start_cleanup_thread()

    def start_validation_session(self, template_id: str) -> str:
        """검증 세션 시작"""
        session_id = f"{template_id}_{int(time.time() * 1000)}"

        with self._lock:
            session = ValidationSession(
                session_id=session_id,
                template_id=template_id,
                start_time=datetime.now(),
                stage_metrics=[]
            )

            self.active_sessions[session_id] = session
            self.realtime_stats['current_load'] = len(self.active_sessions)

        return session_id

    def record_stage_metric(self,
                          session_id: str,
                          stage: ValidationStage,
                          success: bool,
                          duration: float,
                          error_message: Optional[str] = None,
                          details: Optional[Dict[str, Any]] = None):
        """단계별 메트릭 기록"""

        with self._lock:
            if session_id not in self.active_sessions:
                print(f"경고: 세션 {session_id}를 찾을 수 없습니다.")
                return

            session = self.active_sessions[session_id]

            # 단계 메트릭 생성
            stage_metric = StageMetric(
                stage=stage,
                success=success,
                duration=duration,
                timestamp=datetime.now(),
                error_message=error_message,
                details=details
            )

            session.stage_metrics.append(stage_metric)

            # 단계별 통계 업데이트
            self._update_stage_stats(stage, success, duration, error_message)

    def end_validation_session(self, session_id: str, final_result: bool):
        """검증 세션 종료"""

        with self._lock:
            if session_id not in self.active_sessions:
                print(f"경고: 세션 {session_id}를 찾을 수 없습니다.")
                return

            session = self.active_sessions[session_id]
            session.end_time = datetime.now()
            session.total_duration = (session.end_time - session.start_time).total_seconds()
            session.final_result = final_result

            # 완료된 세션을 저장소로 이동
            self.sessions.append(session)
            del self.active_sessions[session_id]

            # 실시간 통계 업데이트
            self._update_realtime_stats(session)

            # 시계열 데이터 업데이트
            self._update_timeseries_data(session)

    def _update_stage_stats(self,
                          stage: ValidationStage,
                          success: bool,
                          duration: float,
                          error_message: Optional[str] = None):
        """단계별 통계 업데이트"""
        stage_key = stage.value
        stats = self.stage_stats[stage_key]

        stats['total_count'] += 1

        if success:
            stats['success_count'] += 1
        else:
            stats['failure_count'] += 1
            if error_message:
                # 에러 타입 분류
                error_type = self._classify_error(error_message)
                stats['error_types'][error_type] += 1

        # 시간 통계 업데이트
        stats['recent_durations'].append(duration)
        stats['min_duration'] = min(stats['min_duration'], duration)
        stats['max_duration'] = max(stats['max_duration'], duration)

        # 평균 계산 (이동 평균)
        if stats['recent_durations']:
            stats['avg_duration'] = sum(stats['recent_durations']) / len(stats['recent_durations'])

    def _update_realtime_stats(self, session: ValidationSession):
        """실시간 통계 업데이트"""
        self.realtime_stats['total_validations'] += 1

        if session.final_result:
            self.realtime_stats['successful_validations'] += 1
        else:
            self.realtime_stats['failed_validations'] += 1

        # 성공률 계산
        total = self.realtime_stats['total_validations']
        success = self.realtime_stats['successful_validations']
        self.realtime_stats['current_success_rate'] = (success / total * 100) if total > 0 else 0

        # 평균 시간 계산 (최근 세션들 기준)
        recent_sessions = list(self.sessions)[-100:]  # 최근 100개 세션
        if recent_sessions:
            total_durations = [s.total_duration for s in recent_sessions if s.total_duration]
            if total_durations:
                self.realtime_stats['avg_total_duration'] = sum(total_durations) / len(total_durations)

        # 단계별 평균 시간 업데이트
        for stage in ValidationStage:
            stage_key = stage.value
            avg_duration = self.stage_stats[stage_key]['avg_duration']
            self.realtime_stats['avg_stage_durations'][stage_key] = avg_duration

        # 현재 로드 업데이트
        self.realtime_stats['current_load'] = len(self.active_sessions)
        self.realtime_stats['last_updated'] = datetime.now()

    def _update_timeseries_data(self, session: ValidationSession):
        """시계열 데이터 업데이트"""
        now = datetime.now()
        minute_key = now.replace(second=0, microsecond=0)

        # 현재 분에 대한 데이터 찾기 또는 생성
        current_data = None
        if self.timeseries_data and self.timeseries_data[-1]['timestamp'] == minute_key:
            current_data = self.timeseries_data[-1]
        else:
            current_data = {
                'timestamp': minute_key,
                'total_validations': 0,
                'successful_validations': 0,
                'failed_validations': 0,
                'avg_duration': 0.0,
                'min_duration': float('inf'),
                'max_duration': 0.0
            }
            self.timeseries_data.append(current_data)

        # 데이터 업데이트
        current_data['total_validations'] += 1

        if session.final_result:
            current_data['successful_validations'] += 1
        else:
            current_data['failed_validations'] += 1

        if session.total_duration:
            current_data['min_duration'] = min(current_data['min_duration'], session.total_duration)
            current_data['max_duration'] = max(current_data['max_duration'], session.total_duration)

            # 평균 계산
            total_count = current_data['total_validations']
            current_avg = current_data['avg_duration']
            current_data['avg_duration'] = (current_avg * (total_count - 1) + session.total_duration) / total_count

    def _classify_error(self, error_message: str) -> str:
        """에러 메시지 분류"""
        error_lower = error_message.lower()

        if 'timeout' in error_lower:
            return 'timeout'
        elif 'openai' in error_lower or 'gpt' in error_lower:
            return 'gpt_error'
        elif 'chromadb' in error_lower or 'database' in error_lower:
            return 'database_error'
        elif 'validation' in error_lower:
            return 'validation_error'
        elif 'template' in error_lower:
            return 'template_error'
        else:
            return 'unknown_error'

    def get_dashboard_data(self) -> Dict[str, Any]:
        """대시보드용 데이터 반환"""
        with self._lock:
            return {
                'realtime_stats': self.realtime_stats.copy(),
                'stage_stats': {k: v.copy() for k, v in self.stage_stats.items()},
                'timeseries_data': list(self.timeseries_data),
                'active_sessions_count': len(self.active_sessions),
                'total_sessions_stored': len(self.sessions),
                'health_status': self._get_health_status()
            }

    def get_stage_breakdown(self) -> Dict[str, Any]:
        """단계별 상세 분석 데이터"""
        with self._lock:
            breakdown = {}

            for stage_key, stats in self.stage_stats.items():
                breakdown[stage_key] = {
                    'name': stage_key.replace('_', ' ').title(),
                    'total_count': stats['total_count'],
                    'success_rate': (stats['success_count'] / max(stats['total_count'], 1)) * 100,
                    'avg_duration': round(stats['avg_duration'], 3),
                    'min_duration': round(stats['min_duration'], 3) if stats['min_duration'] != float('inf') else 0,
                    'max_duration': round(stats['max_duration'], 3),
                    'recent_trend': self._calculate_trend(stats['recent_durations']),
                    'top_errors': dict(list(stats['error_types'].items())[:5])  # 상위 5개 에러
                }

            return breakdown

    def _calculate_trend(self, durations: deque) -> str:
        """최근 트렌드 계산"""
        if len(durations) < 10:
            return "insufficient_data"

        recent_half = list(durations)[-len(durations)//2:]
        early_half = list(durations)[:len(durations)//2]

        recent_avg = sum(recent_half) / len(recent_half)
        early_avg = sum(early_half) / len(early_half)

        change_percent = ((recent_avg - early_avg) / early_avg) * 100

        if change_percent > 20:
            return "deteriorating"
        elif change_percent < -20:
            return "improving"
        else:
            return "stable"

    def _get_health_status(self) -> Dict[str, Any]:
        """시스템 건강도 상태"""
        current_load = len(self.active_sessions)
        success_rate = self.realtime_stats['current_success_rate']
        avg_duration = self.realtime_stats['avg_total_duration']

        # 건강도 점수 계산 (0-100)
        health_score = 100

        # 로드가 높으면 점수 감소
        if current_load > 10:
            health_score -= min(30, current_load * 2)

        # 성공률이 낮으면 점수 감소
        if success_rate < 95:
            health_score -= (95 - success_rate) * 2

        # 평균 시간이 길면 점수 감소
        if avg_duration > 3.0:
            health_score -= min(20, (avg_duration - 3.0) * 10)

        health_score = max(0, health_score)

        # 상태 결정
        if health_score >= 80:
            status = "healthy"
            color = "green"
        elif health_score >= 60:
            status = "warning"
            color = "yellow"
        else:
            status = "critical"
            color = "red"

        return {
            'score': health_score,
            'status': status,
            'color': color,
            'issues': self._detect_issues(),
            'recommendations': self._get_recommendations()
        }

    def _detect_issues(self) -> List[str]:
        """현재 이슈 감지"""
        issues = []

        # 높은 로드
        if len(self.active_sessions) > 5:
            issues.append(f"높은 동시 처리 로드: {len(self.active_sessions)}개 세션")

        # 낮은 성공률
        if self.realtime_stats['current_success_rate'] < 90:
            issues.append(f"낮은 성공률: {self.realtime_stats['current_success_rate']:.1f}%")

        # 긴 평균 시간
        if self.realtime_stats['avg_total_duration'] > 5.0:
            issues.append(f"긴 평균 처리 시간: {self.realtime_stats['avg_total_duration']:.2f}초")

        # GPT 에러 증가
        gpt_errors = self.stage_stats['gpt_analysis']['error_types'].get('gpt_error', 0)
        if gpt_errors > 5:
            issues.append(f"GPT 에러 증가: {gpt_errors}건")

        return issues

    def _get_recommendations(self) -> List[str]:
        """개선 권장사항"""
        recommendations = []

        # 캐시 관련
        constraint_avg = self.stage_stats['constraint_validation']['avg_duration']
        if constraint_avg > 1.0:
            recommendations.append("제약 검증 캐시 TTL 증가 검토")

        # GPT 관련
        gpt_avg = self.stage_stats['gpt_analysis']['avg_duration']
        if gpt_avg > 3.0:
            recommendations.append("GPT 프롬프트 최적화 또는 더 빠른 모델 사용 검토")

        # 리소스 관련
        if len(self.active_sessions) > 3:
            recommendations.append("동시 처리 제한 설정 검토")

        return recommendations

    def _start_cleanup_thread(self):
        """자동 정리 스레드 시작"""
        def cleanup():
            while True:
                try:
                    with self._lock:
                        # 오래된 데이터 정리
                        cutoff_time = datetime.now() - timedelta(hours=self.retention_hours)

                        # 세션 데이터 정리
                        while (self.sessions and
                               self.sessions[0].start_time < cutoff_time):
                            self.sessions.popleft()

                        # 시계열 데이터 정리 (이미 deque maxlen으로 제한됨)

                    time.sleep(300)  # 5분마다 정리
                except Exception as e:
                    print(f"정리 스레드 오류: {e}")
                    time.sleep(60)  # 에러 시 1분 후 재시도

        cleanup_thread = threading.Thread(target=cleanup, daemon=True)
        cleanup_thread.start()


# 전역 메트릭 수집기 인스턴스
global_metrics_collector = MetricsCollector()