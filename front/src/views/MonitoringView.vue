<template>
  <div class="monitoring-dashboard">
    <!-- 헤더 -->
    <div class="dashboard-header">
      <h1>🖥️ 개발자 모니터링 대시보드</h1>
      <div class="header-stats">
        <div class="stat-card">
          <span class="stat-label">활성 요청</span>
          <span class="stat-value">{{ statistics.active_requests || 0 }}</span>
        </div>
        <div class="stat-card">
          <span class="stat-label">성공률</span>
          <span class="stat-value">{{ (statistics.success_rate || 0).toFixed(1) }}%</span>
        </div>
        <div class="stat-card">
          <span class="stat-label">평균 응답시간</span>
          <span class="stat-value">{{ (statistics.average_duration_ms || 0).toFixed(0) }}ms</span>
        </div>
      </div>
    </div>

    <!-- 메인 콘텐츠 -->
    <div class="dashboard-content">
      <!-- 실시간 요청 모니터링 -->
      <div class="section">
        <h2>🚀 실시간 요청 추적</h2>
        <div class="active-requests-container">
          <div class="refresh-controls">
            <button @click="refreshData" :disabled="isLoading" class="refresh-btn">
              <span v-if="isLoading">🔄</span>
              <span v-else>🔄</span>
              새로고침
            </button>
            <label class="auto-refresh">
              <input type="checkbox" v-model="autoRefresh" @change="toggleAutoRefresh">
              자동 새로고침 ({{ refreshInterval / 1000 }}초)
            </label>
          </div>

          <div class="active-requests" v-if="activeRequests.length > 0">
            <div v-for="request in activeRequests" :key="request.trace_id"
                 class="request-card active" @click="showRequestDetail(request.trace_id)">
              <div class="request-header">
                <span class="request-type">{{ getRequestTypeLabel(request.request_type) }}</span>
                <span class="request-status" :class="request.status">{{ getStatusLabel(request.status) }}</span>
              </div>
              <div class="request-info">
                <p class="user-info">👤 {{ request.user_name || '익명' }} ({{ request.user_email || 'N/A' }})</p>
                <p class="message-preview">💬 {{ truncateMessage(request.original_message) }}</p>
                <p class="current-step">📍 {{ request.current_step }}</p>
                <p class="duration">⏱️ {{ getDurationFromStart(request) }}ms</p>
              </div>
            </div>
          </div>
          <div v-else class="no-requests">
            <p>현재 진행 중인 요청이 없습니다.</p>
          </div>
        </div>
      </div>

      <!-- 최근 완료된 요청 -->
      <div class="section">
        <h2>📋 최근 완료 요청</h2>
        <div class="recent-requests">
          <div v-for="request in recentRequests" :key="request.trace_id"
               class="request-card completed" @click="showRequestDetail(request.trace_id)">
            <div class="request-header">
              <span class="request-type">{{ getRequestTypeLabel(request.request_type) }}</span>
              <span class="request-status" :class="request.status">{{ getStatusLabel(request.status) }}</span>
            </div>
            <div class="request-info">
              <p class="user-info">👤 {{ request.user_name || '익명' }}</p>
              <p class="message-preview">💬 {{ truncateMessage(request.original_message) }}</p>
              <p class="timestamp">🕐 {{ formatTimestamp(request.timestamp) }}</p>
              <p class="duration" :class="getDurationClass(request.duration_ms)">
                ⏱️ {{ (request.duration_ms || 0).toFixed(0) }}ms
              </p>
            </div>
          </div>
        </div>
      </div>

      <!-- 검증 단계 분석 -->
      <div class="section">
        <h2>🔍 검증 단계 분석</h2>
        <div class="validation-stages">
          <div v-for="(stage, stageName) in validationStages" :key="stageName" class="stage-card">
            <h3>{{ getStageTitle(stageName) }}</h3>
            <div class="stage-stats">
              <div class="stat">
                <span class="label">총 검증</span>
                <span class="value">{{ stage.total_count || 0 }}</span>
              </div>
              <div class="stat">
                <span class="label">성공률</span>
                <span class="value success-rate">{{ (stage.success_rate || 0).toFixed(1) }}%</span>
              </div>
              <div class="stat">
                <span class="label">평균 시간</span>
                <span class="value">{{ (stage.average_duration_ms || 0).toFixed(0) }}ms</span>
              </div>
            </div>
            <div class="stage-progress">
              <div class="progress-bar">
                <div class="progress-fill" :style="{ width: (stage.success_rate || 0) + '%' }"></div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 검증 실패 분석 -->
      <div class="section">
        <h2>❌ 최근 검증 실패</h2>
        <div class="validation-failures">
          <div v-for="failure in validationFailures" :key="failure.trace_id + '-' + failure.stage"
               class="failure-card" @click="showRequestDetail(failure.trace_id)">
            <div class="failure-header">
              <span class="stage-badge" :class="failure.stage">{{ getStageTitle(failure.stage) }}</span>
              <span class="validator-name">{{ failure.validator_name }}</span>
            </div>
            <div class="failure-details">
              <p class="user">👤 {{ failure.user_name || '익명' }}</p>
              <p class="error">💥 {{ failure.error_details || '상세 정보 없음' }}</p>
              <p v-if="failure.rejected_variables && failure.rejected_variables.length > 0" class="rejected-vars">
                🚫 반려된 변수: {{ failure.rejected_variables.join(', ') }}
              </p>
              <p class="timestamp">🕐 {{ formatTimestamp(failure.request_timestamp) }}</p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 요청 상세 모달 -->
    <div v-if="selectedRequest" class="modal-overlay" @click="closeModal">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>요청 상세 정보</h3>
          <button @click="closeModal" class="close-btn">✕</button>
        </div>
        <div class="modal-body">
          <RequestDetailComponent :trace-id="selectedTraceId" />
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, onMounted, onUnmounted, computed } from 'vue'
import axios from 'axios'
import RequestDetailComponent from '@/components/RequestDetailComponent.vue'

export default {
  name: 'MonitoringView',
  components: {
    RequestDetailComponent
  },
  setup() {
    // 데이터
    const statistics = ref({})
    const activeRequests = ref([])
    const recentRequests = ref([])
    const validationStages = ref({})
    const validationFailures = ref([])
    const selectedRequest = ref(null)
    const selectedTraceId = ref('')
    const isLoading = ref(false)

    // 자동 새로고침 설정
    const autoRefresh = ref(true)
    const refreshInterval = ref(5000) // 5초
    let refreshTimer = null

    // API 기본 URL
    const API_BASE = process.env.VUE_APP_AI_API_URL || 'http://localhost:8000'

    // 데이터 로드 함수들
    const loadDashboardData = async () => {
      try {
        isLoading.value = true
        const response = await axios.get(`${API_BASE}/monitoring/dashboard`)
        const data = response.data

        statistics.value = data.statistics || {}
        activeRequests.value = data.active_requests || []
        recentRequests.value = data.recent_requests || []
      } catch (error) {
        console.error('대시보드 데이터 로드 실패:', error)
      } finally {
        isLoading.value = false
      }
    }

    const loadValidationStages = async () => {
      try {
        const response = await axios.get(`${API_BASE}/monitoring/validation/stages`)
        validationStages.value = response.data.summary || {}
      } catch (error) {
        console.error('검증 단계 데이터 로드 실패:', error)
      }
    }

    const loadValidationFailures = async () => {
      try {
        const response = await axios.get(`${API_BASE}/monitoring/validation/failures?limit=10`)
        validationFailures.value = response.data.failures || []
      } catch (error) {
        console.error('검증 실패 데이터 로드 실패:', error)
      }
    }

    const refreshData = async () => {
      await Promise.all([
        loadDashboardData(),
        loadValidationStages(),
        loadValidationFailures()
      ])
    }

    // 자동 새로고침 제어
    const toggleAutoRefresh = () => {
      if (autoRefresh.value) {
        startAutoRefresh()
      } else {
        stopAutoRefresh()
      }
    }

    const startAutoRefresh = () => {
      stopAutoRefresh() // 기존 타이머 제거
      refreshTimer = setInterval(refreshData, refreshInterval.value)
    }

    const stopAutoRefresh = () => {
      if (refreshTimer) {
        clearInterval(refreshTimer)
        refreshTimer = null
      }
    }

    // 유틸리티 함수들
    const getRequestTypeLabel = (type) => {
      const labels = {
        'template_generation': '템플릿 생성',
        'template_validation': '템플릿 검증',
        'unknown': '기타'
      }
      return labels[type] || type
    }

    const getStatusLabel = (status) => {
      const labels = {
        'started': '시작됨',
        'processing': '처리 중',
        'validation_stage_1': '1차 검증',
        'validation_stage_2': '2차 검증',
        'completed': '완료',
        'failed': '실패'
      }
      return labels[status] || status
    }

    const getStageTitle = (stage) => {
      const titles = {
        'constraint': '1차 제약 검증',
        'semantic': '2차 의미적 검증',
        'final': '최종 검증'
      }
      return titles[stage] || stage
    }

    const truncateMessage = (message) => {
      if (!message) return 'N/A'
      return message.length > 50 ? message.substring(0, 50) + '...' : message
    }

    const formatTimestamp = (timestamp) => {
      if (!timestamp) return 'N/A'
      try {
        return new Date(timestamp).toLocaleString('ko-KR')
      } catch {
        return timestamp
      }
    }

    const getDurationFromStart = (request) => {
      if (!request.start_time) return 0
      const now = Date.now() / 1000
      return Math.round((now - request.start_time) * 1000)
    }

    const getDurationClass = (duration) => {
      if (!duration) return ''
      if (duration > 10000) return 'slow'
      if (duration > 5000) return 'medium'
      return 'fast'
    }

    // 모달 관련
    const showRequestDetail = (traceId) => {
      selectedTraceId.value = traceId
      selectedRequest.value = true
    }

    const closeModal = () => {
      selectedRequest.value = null
      selectedTraceId.value = ''
    }

    // 생명주기
    onMounted(() => {
      refreshData()
      if (autoRefresh.value) {
        startAutoRefresh()
      }
    })

    onUnmounted(() => {
      stopAutoRefresh()
    })

    return {
      // 데이터
      statistics,
      activeRequests,
      recentRequests,
      validationStages,
      validationFailures,
      selectedRequest,
      selectedTraceId,
      isLoading,
      autoRefresh,
      refreshInterval,

      // 함수
      refreshData,
      toggleAutoRefresh,
      getRequestTypeLabel,
      getStatusLabel,
      getStageTitle,
      truncateMessage,
      formatTimestamp,
      getDurationFromStart,
      getDurationClass,
      showRequestDetail,
      closeModal
    }
  }
}
</script>

<style scoped>
.monitoring-dashboard {
  padding: 20px;
  max-width: 1400px;
  margin: 0 auto;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.dashboard-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 30px;
  padding: 20px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 12px;
  color: white;
}

.dashboard-header h1 {
  margin: 0;
  font-size: 24px;
  font-weight: 600;
}

.header-stats {
  display: flex;
  gap: 20px;
}

.stat-card {
  background: rgba(255, 255, 255, 0.2);
  padding: 12px 16px;
  border-radius: 8px;
  text-align: center;
  backdrop-filter: blur(10px);
}

.stat-label {
  display: block;
  font-size: 12px;
  opacity: 0.9;
  margin-bottom: 4px;
}

.stat-value {
  display: block;
  font-size: 20px;
  font-weight: 700;
}

.section {
  margin-bottom: 40px;
  background: white;
  border-radius: 12px;
  padding: 24px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
}

.section h2 {
  margin: 0 0 20px 0;
  font-size: 20px;
  color: #333;
  border-bottom: 2px solid #f0f0f0;
  padding-bottom: 10px;
}

.refresh-controls {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  padding: 12px;
  background: #f8f9fa;
  border-radius: 8px;
}

.refresh-btn {
  background: #007bff;
  color: white;
  border: none;
  padding: 8px 16px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 14px;
  transition: all 0.2s;
}

.refresh-btn:hover:not(:disabled) {
  background: #0056b3;
  transform: translateY(-1px);
}

.refresh-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.auto-refresh {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: #666;
}

.request-card {
  background: white;
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.request-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1);
  border-color: #007bff;
}

.request-card.active {
  border-left: 4px solid #28a745;
  background: #f8fff9;
}

.request-card.completed .request-status.completed {
  background: #28a745;
}

.request-card.completed .request-status.failed {
  background: #dc3545;
}

.request-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.request-type {
  background: #e9ecef;
  color: #495057;
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}

.request-status {
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
  color: white;
}

.request-status.processing {
  background: #ffc107;
  color: #212529;
}

.request-status.validation_stage_1,
.request-status.validation_stage_2 {
  background: #17a2b8;
}

.request-status.completed {
  background: #28a745;
}

.request-status.failed {
  background: #dc3545;
}

.request-info p {
  margin: 6px 0;
  font-size: 14px;
  color: #666;
}

.user-info {
  font-weight: 500;
  color: #333 !important;
}

.duration.fast {
  color: #28a745;
}

.duration.medium {
  color: #ffc107;
}

.duration.slow {
  color: #dc3545;
}

.no-requests {
  text-align: center;
  padding: 40px;
  color: #666;
  font-style: italic;
}

.validation-stages {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 20px;
}

.stage-card {
  background: #f8f9fa;
  padding: 20px;
  border-radius: 8px;
  border-left: 4px solid #007bff;
}

.stage-card h3 {
  margin: 0 0 16px 0;
  font-size: 16px;
  color: #333;
}

.stage-stats {
  display: flex;
  justify-content: space-between;
  margin-bottom: 16px;
}

.stage-stats .stat {
  text-align: center;
}

.stage-stats .label {
  display: block;
  font-size: 12px;
  color: #666;
  margin-bottom: 4px;
}

.stage-stats .value {
  display: block;
  font-size: 18px;
  font-weight: 600;
  color: #333;
}

.success-rate {
  color: #28a745 !important;
}

.progress-bar {
  background: #e9ecef;
  height: 8px;
  border-radius: 4px;
  overflow: hidden;
}

.progress-fill {
  background: linear-gradient(90deg, #28a745, #20c997);
  height: 100%;
  transition: width 0.3s ease;
}

.validation-failures {
  max-height: 400px;
  overflow-y: auto;
}

.failure-card {
  background: #fff5f5;
  border: 1px solid #fed7d7;
  border-left: 4px solid #dc3545;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.failure-card:hover {
  transform: translateY(-1px);
  box-shadow: 0 2px 8px rgba(220, 53, 69, 0.2);
}

.failure-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.stage-badge {
  background: #dc3545;
  color: white;
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}

.stage-badge.constraint {
  background: #fd7e14;
}

.stage-badge.semantic {
  background: #6f42c1;
}

.validator-name {
  font-size: 12px;
  color: #666;
  font-style: italic;
}

.failure-details p {
  margin: 6px 0;
  font-size: 14px;
}

.error {
  color: #dc3545 !important;
  font-weight: 500;
}

.rejected-vars {
  color: #e67e22 !important;
  font-weight: 500;
}

/* 모달 스타일 */
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1000;
}

.modal-content {
  background: white;
  border-radius: 12px;
  width: 90%;
  max-width: 800px;
  max-height: 90vh;
  overflow-y: auto;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px;
  border-bottom: 1px solid #e0e0e0;
}

.modal-header h3 {
  margin: 0;
}

.close-btn {
  background: none;
  border: none;
  font-size: 20px;
  cursor: pointer;
  color: #666;
}

.close-btn:hover {
  color: #dc3545;
}

.modal-body {
  padding: 20px;
}

/* 반응형 디자인 */
@media (max-width: 768px) {
  .monitoring-dashboard {
    padding: 10px;
  }

  .dashboard-header {
    flex-direction: column;
    gap: 16px;
  }

  .header-stats {
    width: 100%;
    justify-content: space-around;
  }

  .validation-stages {
    grid-template-columns: 1fr;
  }

  .stage-stats {
    flex-direction: column;
    gap: 12px;
  }

  .refresh-controls {
    flex-direction: column;
    gap: 12px;
  }
}
</style>