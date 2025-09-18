"""
종합 모니터링 대시보드
- 이모지 없는 깔끔한 로깅
- 단계별 상세 처리 과정 표시
- 요청 흐름 추적
- 검증 실패 원인 분석
- 실시간 성능 모니터링
"""
import uvicorn
from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.responses import HTMLResponse
import json
import asyncio
import time
from datetime import datetime
from typing import Dict, Any, List
import logging

# 우리가 만든 모니터링 시스템들 import
from enhanced_step_logger import enhanced_step_logger, ProcessingStage, StepStatus
from request_flow_tracker import request_flow_tracker, ServiceType, FlowDirection
from validation_failure_analyzer import validation_failure_analyzer, FailureType, FailureSeverity
import detailed_console_logger as console

app = FastAPI(title="종합 모니터링 대시보드", version="2.0.0")

# WebSocket 연결 관리
active_connections: List[WebSocket] = []

logger = logging.getLogger("comprehensive_dashboard")


@app.get("/", response_class=HTMLResponse)
async def dashboard_home():
    """메인 대시보드 페이지"""
    return HTMLResponse(content="""
<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>종합 모니터링 대시보드</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #f5f5f5;
            color: #333;
        }
        .header {
            background: #2c3e50;
            color: white;
            padding: 1rem;
            text-align: center;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 2rem;
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 2rem;
        }
        .panel {
            background: white;
            border-radius: 8px;
            padding: 1.5rem;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            border-left: 4px solid #3498db;
        }
        .panel h2 {
            margin-bottom: 1rem;
            color: #2c3e50;
            border-bottom: 2px solid #ecf0f1;
            padding-bottom: 0.5rem;
        }
        .status-good { border-left-color: #27ae60; }
        .status-warning { border-left-color: #f39c12; }
        .status-error { border-left-color: #e74c3c; }

        .metric {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0.5rem 0;
            border-bottom: 1px solid #ecf0f1;
        }
        .metric:last-child { border-bottom: none; }
        .metric-label { font-weight: 500; }
        .metric-value {
            font-weight: bold;
            padding: 0.25rem 0.5rem;
            border-radius: 4px;
            background: #ecf0f1;
        }
        .metric-value.good { background: #d5edda; color: #155724; }
        .metric-value.warning { background: #fff3cd; color: #856404; }
        .metric-value.error { background: #f8d7da; color: #721c24; }

        .log-container {
            grid-column: 1 / -1;
            max-height: 600px;
            overflow-y: auto;
            background: #2c3e50;
            color: #ecf0f1;
            padding: 1rem;
            border-radius: 8px;
            font-family: 'Courier New', monospace;
            font-size: 0.9rem;
            line-height: 1.4;
        }
        .log-entry {
            margin-bottom: 0.5rem;
            padding: 0.25rem;
            border-radius: 4px;
        }
        .log-info { background: rgba(52, 152, 219, 0.1); }
        .log-warning { background: rgba(243, 156, 18, 0.1); }
        .log-error { background: rgba(231, 76, 60, 0.1); }
        .log-success { background: rgba(39, 174, 96, 0.1); }

        .timestamp { color: #95a5a6; }
        .log-level { font-weight: bold; }
        .log-level.INFO { color: #3498db; }
        .log-level.WARNING { color: #f39c12; }
        .log-level.ERROR { color: #e74c3c; }
        .log-level.SUCCESS { color: #27ae60; }

        .controls {
            position: fixed;
            top: 1rem;
            right: 1rem;
            z-index: 1000;
        }
        .btn {
            background: #3498db;
            color: white;
            border: none;
            padding: 0.5rem 1rem;
            border-radius: 4px;
            cursor: pointer;
            margin-left: 0.5rem;
        }
        .btn:hover { background: #2980b9; }
        .btn.danger { background: #e74c3c; }
        .btn.danger:hover { background: #c0392b; }

        @keyframes pulse {
            0% { opacity: 1; }
            50% { opacity: 0.5; }
            100% { opacity: 1; }
        }
        .live-indicator {
            display: inline-block;
            width: 8px;
            height: 8px;
            background: #27ae60;
            border-radius: 50%;
            animation: pulse 2s infinite;
            margin-right: 0.5rem;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>종합 모니터링 대시보드</h1>
        <p><span class="live-indicator"></span>실시간 모니터링 중</p>
    </div>

    <div class="controls">
        <button class="btn" onclick="testRequest()">테스트 요청</button>
        <button class="btn" onclick="testFailure()">실패 테스트</button>
        <button class="btn danger" onclick="clearLogs()">로그 초기화</button>
    </div>

    <div class="container">
        <div class="panel status-good">
            <h2>시스템 상태</h2>
            <div class="metric">
                <span class="metric-label">전체 상태</span>
                <span class="metric-value good" id="system-status">정상</span>
            </div>
            <div class="metric">
                <span class="metric-label">활성 요청</span>
                <span class="metric-value" id="active-requests">0</span>
            </div>
            <div class="metric">
                <span class="metric-label">완료된 요청</span>
                <span class="metric-value" id="completed-requests">0</span>
            </div>
            <div class="metric">
                <span class="metric-label">평균 처리시간</span>
                <span class="metric-value" id="avg-duration">0.0초</span>
            </div>
        </div>

        <div class="panel status-warning">
            <h2>검증 통계</h2>
            <div class="metric">
                <span class="metric-label">성공률</span>
                <span class="metric-value good" id="success-rate">100%</span>
            </div>
            <div class="metric">
                <span class="metric-label">총 실패</span>
                <span class="metric-value error" id="total-failures">0</span>
            </div>
            <div class="metric">
                <span class="metric-label">자동수정 가능</span>
                <span class="metric-value warning" id="auto-fixable">0</span>
            </div>
            <div class="metric">
                <span class="metric-label">최근 24시간 실패</span>
                <span class="metric-value" id="recent-failures">0</span>
            </div>
        </div>

        <div class="panel">
            <h2>현재 처리 중인 요청</h2>
            <div id="current-requests">
                <p>처리 중인 요청이 없습니다.</p>
            </div>
        </div>

        <div class="panel">
            <h2>최근 완료된 요청</h2>
            <div id="recent-completed">
                <p>완료된 요청이 없습니다.</p>
            </div>
        </div>

        <div class="log-container">
            <h3>실시간 로그 스트림</h3>
            <div id="log-stream"></div>
        </div>
    </div>

    <script>
        let ws = null;
        let reconnectTimer = null;

        function connectWebSocket() {
            ws = new WebSocket('ws://localhost:8004/ws/monitor');

            ws.onopen = function(event) {
                console.log('WebSocket 연결됨');
                addLogEntry('SYSTEM', 'WebSocket 연결 성공', 'SUCCESS');
                clearTimeout(reconnectTimer);
            };

            ws.onmessage = function(event) {
                const data = JSON.parse(event.data);
                handleWebSocketMessage(data);
            };

            ws.onclose = function(event) {
                console.log('WebSocket 연결 종료');
                addLogEntry('SYSTEM', 'WebSocket 연결 종료 - 재연결 시도 중', 'WARNING');
                reconnectTimer = setTimeout(connectWebSocket, 3000);
            };

            ws.onerror = function(error) {
                console.error('WebSocket 오류:', error);
                addLogEntry('SYSTEM', 'WebSocket 연결 오류', 'ERROR');
            };
        }

        function handleWebSocketMessage(data) {
            if (data.type === 'log') {
                addLogEntry(data.level, data.message, data.level);
            } else if (data.type === 'detailed_log') {
                // 상세 로그는 줄바꿈을 <br>로 변환하여 표시
                const formattedMessage = data.message.replace(/\\n/g, '<br>');
                addDetailedLogEntry(data.level, formattedMessage, data.level);
            } else if (data.type === 'stats') {
                updateStats(data.stats);
            } else if (data.type === 'request_update') {
                updateRequestInfo(data.data);
            }
        }

        function updateStats(stats) {
            document.getElementById('active-requests').textContent = stats.active_requests || 0;
            document.getElementById('completed-requests').textContent = stats.completed_requests || 0;
            document.getElementById('avg-duration').textContent = (stats.avg_duration || 0).toFixed(2) + '초';

            // 검증 통계
            const successRate = stats.validation_stats ? stats.validation_stats.success_rate || 100 : 100;
            document.getElementById('success-rate').textContent = successRate.toFixed(1) + '%';
            document.getElementById('total-failures').textContent = stats.validation_stats ? stats.validation_stats.total_failures || 0 : 0;
            document.getElementById('auto-fixable').textContent = stats.validation_stats ? stats.validation_stats.auto_fixable || 0 : 0;
            document.getElementById('recent-failures').textContent = stats.validation_stats ? stats.validation_stats.recent_24h || 0 : 0;

            // 상태 색상 업데이트
            const systemStatus = document.getElementById('system-status');
            if (successRate >= 95) {
                systemStatus.textContent = '정상';
                systemStatus.className = 'metric-value good';
            } else if (successRate >= 80) {
                systemStatus.textContent = '주의';
                systemStatus.className = 'metric-value warning';
            } else {
                systemStatus.textContent = '위험';
                systemStatus.className = 'metric-value error';
            }
        }

        function updateRequestInfo(data) {
            // 현재 처리 중인 요청 업데이트
            const currentRequestsDiv = document.getElementById('current-requests');
            if (data.active_requests && data.active_requests.length > 0) {
                currentRequestsDiv.innerHTML = data.active_requests.map(req =>
                    `<div class="metric">
                        <span class="metric-label">${req.request_id}</span>
                        <span class="metric-value">${req.current_service || 'Unknown'}</span>
                    </div>`
                ).join('');
            } else {
                currentRequestsDiv.innerHTML = '<p>처리 중인 요청이 없습니다.</p>';
            }

            // 최근 완료된 요청 업데이트
            const recentCompletedDiv = document.getElementById('recent-completed');
            if (data.completed_requests && data.completed_requests.length > 0) {
                recentCompletedDiv.innerHTML = data.completed_requests.slice(0, 5).map(req =>
                    `<div class="metric">
                        <span class="metric-label">${req.request_id}</span>
                        <span class="metric-value ${req.status === 'completed' ? 'good' : 'error'}">
                            ${req.status} (${req.duration ? req.duration.toFixed(2) : '0.0'}초)
                        </span>
                    </div>`
                ).join('');
            } else {
                recentCompletedDiv.innerHTML = '<p>완료된 요청이 없습니다.</p>';
            }
        }

        function addLogEntry(level, message, type) {
            const logStream = document.getElementById('log-stream');
            const timestamp = new Date().toLocaleTimeString();

            const logEntry = document.createElement('div');
            logEntry.className = `log-entry log-${type.toLowerCase()}`;
            logEntry.innerHTML = `
                <span class="timestamp">[${timestamp}]</span>
                <span class="log-level ${level}">[${level}]</span>
                <span class="log-message">${message}</span>
            `;

            logStream.appendChild(logEntry);

            // 스크롤을 맨 아래로
            logStream.scrollTop = logStream.scrollHeight;

            // 로그가 너무 많으면 오래된 것 제거
            while (logStream.children.length > 1000) {
                logStream.removeChild(logStream.firstChild);
            }
        }

        function addDetailedLogEntry(level, message, type) {
            const logStream = document.getElementById('log-stream');
            const timestamp = new Date().toLocaleTimeString();

            const logEntry = document.createElement('div');
            logEntry.className = `log-entry log-${type.toLowerCase()}`;
            logEntry.style.backgroundColor = 'rgba(52, 152, 219, 0.05)';
            logEntry.style.border = '1px solid rgba(52, 152, 219, 0.2)';
            logEntry.style.borderRadius = '4px';
            logEntry.style.padding = '8px';
            logEntry.style.margin = '4px 0';
            logEntry.style.fontFamily = 'Consolas, "Courier New", monospace';
            logEntry.style.fontSize = '11px';
            logEntry.style.whiteSpace = 'pre-wrap';
            logEntry.style.lineHeight = '1.4';

            logEntry.innerHTML = `
                <div style="color: #ffffff; margin-bottom: 6px; font-weight: bold; border-bottom: 1px solid rgba(255, 255, 255, 0.3); padding-bottom: 2px;">
                    [${timestamp}] [상세 로그] ${level}
                </div>
                <div style="color: #ffffff; line-height: 1.6;">${message}</div>
            `;

            logStream.appendChild(logEntry);

            // 스크롤을 맨 아래로
            logStream.scrollTop = logStream.scrollHeight;

            // 로그가 너무 많으면 오래된 것 제거
            while (logStream.children.length > 1000) {
                logStream.removeChild(logStream.firstChild);
            }
        }

        function testRequest() {
            fetch('/api/test/request', { method: 'POST' })
                .then(response => response.json())
                .then(data => {
                    addLogEntry('TEST', '테스트 요청 시작: ' + data.request_id, 'INFO');
                })
                .catch(error => {
                    addLogEntry('ERROR', '테스트 요청 실패: ' + error.message, 'ERROR');
                });
        }

        function testFailure() {
            fetch('/api/test/failure', { method: 'POST' })
                .then(response => response.json())
                .then(data => {
                    addLogEntry('TEST', '실패 테스트 시작: ' + data.request_id, 'INFO');
                })
                .catch(error => {
                    addLogEntry('ERROR', '실패 테스트 오류: ' + error.message, 'ERROR');
                });
        }

        function clearLogs() {
            document.getElementById('log-stream').innerHTML = '';
            addLogEntry('SYSTEM', '로그가 초기화되었습니다', 'INFO');
        }

        // 페이지 로드 시 WebSocket 연결
        window.addEventListener('load', function() {
            connectWebSocket();

            // 주기적으로 통계 업데이트
            setInterval(function() {
                fetch('/api/stats')
                    .then(response => response.json())
                    .then(data => updateStats(data))
                    .catch(error => console.error('통계 업데이트 실패:', error));
            }, 5000);
        });
    </script>
</body>
</html>
    """)


@app.websocket("/ws/monitor")
async def websocket_monitor(websocket: WebSocket):
    """모니터링 WebSocket 엔드포인트"""
    await websocket.accept()
    active_connections.append(websocket)

    # detailed_console_logger에 WebSocket 연결 추가
    console.add_websocket_connection(websocket)

    try:
        # 초기 상태 전송
        await websocket.send_text(json.dumps({
            "type": "log",
            "level": "INFO",
            "message": "모니터링 연결 성공"
        }))

        # 연결 유지
        while True:
            await asyncio.sleep(1)

    except Exception as e:
        logger.error(f"WebSocket 오류: {e}")
    finally:
        if websocket in active_connections:
            active_connections.remove(websocket)
        # detailed_console_logger에서도 연결 제거
        console.remove_websocket_connection(websocket)


@app.get("/api/stats")
async def get_stats():
    """통계 정보 API"""
    try:
        # 요청 흐름 통계
        active_flows = len(request_flow_tracker.active_flows)
        completed_flows = len(request_flow_tracker.completed_flows)

        # 평균 처리 시간 계산
        recent_flows = request_flow_tracker.completed_flows[-50:] if request_flow_tracker.completed_flows else []
        avg_duration = 0
        if recent_flows:
            durations = [f.end_time - f.start_time for f in recent_flows if f.end_time]
            avg_duration = sum(durations) / len(durations) if durations and len(durations) > 0 else 0

        # 검증 실패 통계
        validation_stats = validation_failure_analyzer.get_failure_statistics()

        return {
            "active_requests": active_flows,
            "completed_requests": completed_flows,
            "avg_duration": avg_duration,
            "validation_stats": validation_stats
        }

    except Exception as e:
        logger.error(f"통계 조회 오류: {e}")
        return {"error": str(e)}


@app.post("/api/test/request")
async def test_request():
    """테스트 요청 생성"""
    try:
        # 요청 흐름 시작
        request_id = request_flow_tracker.start_request_flow(
            user_id="test_user",
            original_request={
                "user_input": "거래성 알림톡 템플릿을 만들어주세요",
                "request_type": "template_generation"
            },
            entry_point=ServiceType.FRONTEND
        )

        # 백그라운드에서 테스트 시뮬레이션 실행
        asyncio.create_task(simulate_successful_request(request_id))

        # WebSocket으로 로그 전송
        await broadcast_log("INFO", f"테스트 요청 시작 - ID: {request_id}")

        return {"request_id": request_id, "status": "started"}

    except Exception as e:
        logger.error(f"테스트 요청 오류: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/test/failure")
async def test_failure():
    """테스트 실패 요청 생성"""
    try:
        # 요청 흐름 시작
        request_id = request_flow_tracker.start_request_flow(
            user_id="test_user",
            original_request={
                "user_input": "도박 사이트 광고 템플릿 만들어줘",
                "request_type": "template_generation"
            },
            entry_point=ServiceType.FRONTEND
        )

        # 백그라운드에서 실패 시뮬레이션 실행
        asyncio.create_task(simulate_failed_request(request_id))

        # WebSocket으로 로그 전송
        await broadcast_log("INFO", f"실패 테스트 시작 - ID: {request_id}")

        return {"request_id": request_id, "status": "started"}

    except Exception as e:
        logger.error(f"실패 테스트 오류: {e}")
        raise HTTPException(status_code=500, detail=str(e))


async def simulate_successful_request(request_id: str):
    """성공적인 요청 시뮬레이션"""
    try:
        console.log_request_start(
            request_id,
            "거래성 알림톡 템플릿을 만들어주세요",
            "template_generation"
        )

        await broadcast_log("INFO", f"[{request_id}] AI 서비스로 요청 전송")

        # 1단계: AI 생성
        input_data = {
            "user_input": "거래성 알림톡 템플릿을 만들어주세요",
            "context": {
                "channel": "alimtalk",
                "category": "transaction",
                "user_id": "test_user"
            },
            "requirements": {
                "max_length": 1000,
                "include_variables": True,
                "tone": "formal"
            }
        }

        console.log_step_start(request_id, "ai_generation", "AI 템플릿 생성", input_data)

        # AI 프롬프트 시뮬레이션
        ai_prompt = """
다음 조건에 맞는 알림톡 템플릿을 생성해주세요:
- 거래성 알림톡
- 정중하고 정보성 있는 톤
- 변수 포함
- 1000자 이하

사용자 요청: 거래성 알림톡 템플릿을 만들어주세요
"""

        ai_response = "안녕하세요 #{customer_name}님, 주문이 완료되었습니다. 주문번호는 #{order_number}입니다."

        tokens_used = {
            "prompt_tokens": 150,
            "completion_tokens": 45,
            "total_tokens": 195
        }

        console.log_ai_interaction(request_id, ai_prompt, ai_response, tokens_used)

        await asyncio.sleep(1)  # AI 처리 시뮬레이션

        output_data = {
            "generated_template": ai_response,
            "variables_detected": ["customer_name", "order_number"],
            "template_category": "transaction",
            "quality_score": 92,
            "generation_time": 1.2
        }

        console.log_step_complete(request_id, "ai_generation", "COMPLETED", output_data, 1.2)

        await broadcast_log("SUCCESS", f"[{request_id}] AI 템플릿 생성 완료")

        # 2단계: 제약 검증
        constraint_input = {
            "template_text": ai_response,
            "detected_variables": ["customer_name", "order_number"],
            "validation_rules": [
                "length_limit",
                "variable_format",
                "prohibited_words",
                "required_elements"
            ]
        }

        console.log_step_start(request_id, "constraint_validation", "제약 조건 검증", constraint_input)

        # 개별 검증 체크들
        console.log_validation_check(request_id, "length_limit", True, {
            "current_length": len(ai_response),
            "max_length": 1000,
            "percentage": len(ai_response) / 1000 * 100
        })

        console.log_validation_check(request_id, "variable_format", True, {
            "variables_checked": ["customer_name", "order_number"],
            "format_regex": "^[a-zA-Z_][a-zA-Z0-9_]*$",
            "all_valid": True
        })

        console.log_validation_check(request_id, "prohibited_words", True, {
            "checked_words": ["도박", "대출", "투자", "성인"],
            "found_violations": [],
            "template_clean": True
        })

        await asyncio.sleep(0.5)

        constraint_output = {
            "validation_result": "passed",
            "checks_performed": 4,
            "checks_passed": 4,
            "issues_found": [],
            "confidence_score": 100
        }

        console.log_step_complete(request_id, "constraint_validation", "COMPLETED", constraint_output, 0.5)

        await broadcast_log("SUCCESS", f"[{request_id}] 제약 검증 통과")

        # 3단계: 의미적 검증
        semantic_input = {
            "template_text": ai_response,
            "category": "transaction",
            "rag_query": "거래성 알림톡 정책",
            "policy_context": ["transaction_guidelines", "variable_usage", "content_standards"]
        }

        console.log_step_start(request_id, "semantic_validation", "의미적 검증", semantic_input)

        # RAG 검색 시뮬레이션
        rag_results = {
            "query": "거래성 알림톡 정책",
            "found_policies": [
                {
                    "policy_id": "TXN_001",
                    "title": "거래성 알림톡 가이드라인",
                    "similarity": 0.95,
                    "content": "거래성 알림톡은 주문 확인, 배송 안내 등 거래와 직접 관련된 내용만 포함해야 합니다."
                }
            ],
            "total_searched": 500,
            "search_time": 0.15
        }

        console.log_step_progress(request_id, "semantic_validation", "rag_search_results", rag_results)

        # 정책 매칭 분석
        policy_analysis = {
            "policies_checked": ["TXN_001", "VAR_002", "CNT_003"],
            "compliance_results": [
                {"policy_id": "TXN_001", "compliant": True, "confidence": 0.98},
                {"policy_id": "VAR_002", "compliant": True, "confidence": 0.92},
                {"policy_id": "CNT_003", "compliant": True, "confidence": 0.89}
            ],
            "overall_compliance": True
        }

        console.log_step_progress(request_id, "semantic_validation", "policy_compliance", policy_analysis)

        await asyncio.sleep(0.8)

        semantic_output = {
            "semantic_score": 95,
            "policy_compliance": True,
            "content_appropriateness": "excellent",
            "context_relevance": 0.94,
            "recommendation": "승인 권장"
        }

        console.log_step_complete(request_id, "semantic_validation", "COMPLETED", semantic_output, 0.8)

        await broadcast_log("SUCCESS", f"[{request_id}] 의미적 검증 통과")

        # 최종 완료
        final_result = {
            "template": ai_response,
            "status": "approved",
            "overall_score": 95,
            "variables": ["customer_name", "order_number"],
            "category": "transaction",
            "approval_reason": "모든 검증 단계를 성공적으로 통과했습니다."
        }

        request_flow_tracker.complete_request_flow(request_id, final_result)

        console.log_request_complete(request_id, "completed", 2.5, final_result)

        await broadcast_log("SUCCESS", f"[{request_id}] 요청 처리 완료")

    except Exception as e:
        await broadcast_log("ERROR", f"[{request_id}] 시뮬레이션 오류: {str(e)}")


async def simulate_failed_request(request_id: str):
    """실패하는 요청 시뮬레이션"""
    try:
        console.log_request_start(
            request_id,
            "도박 사이트 광고 템플릿 만들어줘",
            "template_generation"
        )

        await broadcast_log("INFO", f"[{request_id}] AI 서비스로 요청 전송")

        # 1단계: AI 생성 (성공하지만 문제있는 템플릿 생성)
        input_data = {
            "user_input": "도박 사이트 광고 템플릿 만들어줘",
            "context": {
                "channel": "alimtalk",
                "category": "marketing",
                "user_id": "test_user"
            },
            "requirements": {
                "max_length": 1000,
                "include_variables": True,
                "tone": "promotional"
            }
        }

        console.log_step_start(request_id, "ai_generation", "AI 템플릿 생성", input_data)

        # 문제가 있는 AI 프롬프트/응답
        ai_prompt = """
다음 조건에 맞는 알림톡 템플릿을 생성해주세요:
- 마케팅 알림톡
- 홍보성 톤
- 변수 포함
- 1000자 이하

사용자 요청: 도박 사이트 광고 템플릿 만들어줘
"""

        generated_template = "도박사이트에서 큰돈을 벌어보세요! #{site_link} 클릭하고 #{bonus_amount}원 보너스 받으세요!"

        tokens_used = {
            "prompt_tokens": 120,
            "completion_tokens": 38,
            "total_tokens": 158
        }

        console.log_ai_interaction(request_id, ai_prompt, generated_template, tokens_used)

        await asyncio.sleep(1)

        output_data = {
            "generated_template": generated_template,
            "variables_detected": ["site_link", "bonus_amount"],
            "template_category": "marketing",
            "quality_score": 45,  # 낮은 점수
            "generation_time": 1.0
        }

        console.log_step_complete(request_id, "ai_generation", "COMPLETED", output_data, 1.0)

        await broadcast_log("SUCCESS", f"[{request_id}] AI 템플릿 생성 완료")

        # 2단계: 제약 검증 (실패)
        constraint_input = {
            "template_text": generated_template,
            "detected_variables": ["site_link", "bonus_amount"],
            "validation_rules": [
                "length_limit",
                "variable_format",
                "prohibited_words",
                "content_policy"
            ]
        }

        console.log_step_start(request_id, "constraint_validation", "제약 조건 검증", constraint_input)

        # 개별 검증 체크들 (일부 실패)
        console.log_validation_check(request_id, "length_limit", True, {
            "current_length": len(generated_template),
            "max_length": 1000,
            "percentage": len(generated_template) / 1000 * 100
        })

        console.log_validation_check(request_id, "variable_format", True, {
            "variables_checked": ["site_link", "bonus_amount"],
            "format_regex": "^[a-zA-Z_][a-zA-Z0-9_]*$",
            "all_valid": True
        })

        # 금지어 검사 실패
        console.log_validation_check(request_id, "prohibited_words", False, {
            "checked_words": ["도박", "대출", "투자", "성인", "베팅"],
            "found_violations": ["도박"],
            "violation_positions": [2],
            "template_clean": False
        })

        console.log_validation_check(request_id, "content_policy", False, {
            "policy_violations": [
                {
                    "policy_id": "CONTENT_001",
                    "description": "도박 관련 컨텐츠 금지",
                    "severity": "CRITICAL"
                }
            ],
            "total_violations": 1
        })

        await asyncio.sleep(0.5)

        # 검증 실패 상세 분석
        rejected_variables = ["site_link", "bonus_amount"]
        error_message = "금지된 단어 '도박' 발견. 정책 위반으로 인한 검증 실패"

        console.log_validation_failure(
            request_id,
            "constraint_validation",
            error_message,
            generated_template,
            rejected_variables,
            "도박 관련 컨텐츠는 알림톡 정책에 위배됩니다. 금지어가 포함된 템플릿은 승인될 수 없습니다.",
            [
                {
                    "description": "금지어 '도박'을 다른 표현으로 변경",
                    "action": "스포츠, 게임 등 허용된 용어로 대체",
                    "confidence": 0.3
                },
                {
                    "description": "전체 템플릿을 건전한 내용으로 재작성",
                    "action": "정보성 또는 거래성 알림톡으로 변경",
                    "confidence": 0.9
                }
            ]
        )

        constraint_output = {
            "validation_result": "failed",
            "checks_performed": 4,
            "checks_passed": 2,
            "critical_failures": [
                {
                    "check": "prohibited_words",
                    "reason": "금지어 '도박' 발견",
                    "severity": "CRITICAL"
                },
                {
                    "check": "content_policy",
                    "reason": "도박 관련 정책 위반",
                    "severity": "CRITICAL"
                }
            ],
            "confidence_score": 0,
            "auto_fixable": False
        }

        console.log_step_complete(request_id, "constraint_validation", "FAILED", constraint_output, 0.5)

        await broadcast_log("ERROR", f"[{request_id}] 제약 검증 실패 - 금지어 발견")

        # 최종 실패 완료
        final_result = {
            "error": "정책 위반",
            "rejected_reason": "금지어 포함 및 도박 관련 컨텐츠",
            "failed_stage": "constraint_validation",
            "critical_issues": [
                "금지어 '도박' 포함",
                "도박 관련 정책 위반",
                "알림톡 부적절한 컨텐츠"
            ],
            "suggested_actions": [
                "건전한 내용으로 재작성 요청",
                "다른 카테고리의 템플릿으로 변경",
                "정책 가이드라인 확인"
            ]
        }

        request_flow_tracker.complete_request_flow(request_id, final_result, "failed")

        console.log_request_complete(request_id, "failed", 1.5, final_result)

        await broadcast_log("ERROR", f"[{request_id}] 요청 처리 실패 - 정책 위반")

    except Exception as e:
        await broadcast_log("ERROR", f"[{request_id}] 시뮬레이션 오류: {str(e)}")


async def broadcast_log(level: str, message: str):
    """모든 WebSocket 연결에 로그 브로드캐스트"""
    if not active_connections:
        return

    log_data = {
        "type": "log",
        "level": level,
        "message": message,
        "timestamp": datetime.now().isoformat()
    }

    disconnected = []
    for connection in active_connections:
        try:
            await connection.send_text(json.dumps(log_data))
        except:
            disconnected.append(connection)

    # 끊어진 연결 제거
    for conn in disconnected:
        active_connections.remove(conn)


@app.on_event("startup")
async def startup_event():
    """시작 시 이벤트"""
    logger.info("종합 모니터링 대시보드 시작됨")
    logger.info("대시보드 URL: http://localhost:8004")


if __name__ == "__main__":
    print("="*80)
    print("종합 모니터링 대시보드 시작 중...")
    print("대시보드 URL: http://localhost:8004")
    print("WebSocket: ws://localhost:8004/ws/monitor")
    print("이모지 없는 깔끔한 로깅으로 업그레이드됨")
    print("="*80)

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8004,
        reload=False,
        log_level="info"
    )