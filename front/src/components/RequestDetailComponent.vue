<template>
  <div class="request-detail">
    <div v-if="isLoading" class="loading">
      <p>📊 요청 상세 정보를 불러오는 중...</p>
    </div>

    <div v-else-if="error" class="error">
      <p>❌ {{ error }}</p>
    </div>

    <div v-else-if="requestDetail" class="detail-content">
      <!-- 요청 기본 정보 -->
      <div class="info-section">
        <h3>📋 기본 정보</h3>
        <div class="info-grid">
          <div class="info-item">
            <span class="label">Trace ID:</span>
            <span class="value">{{ requestDetail.trace.trace_id }}</span>
          </div>
          <div class="info-item">
            <span class="label">요청 타입:</span>
            <span class="value">{{ getRequestTypeLabel(requestDetail.trace.request_type) }}</span>
          </div>
          <div class="info-item">
            <span class="label">사용자:</span>
            <span class="value">{{ requestDetail.trace.user_name || '익명' }} ({{ requestDetail.trace.user_email || 'N/A' }})</span>
          </div>
          <div class="info-item">
            <span class="label">상태:</span>
            <span class="value status" :class="requestDetail.trace.status">{{ getStatusLabel(requestDetail.trace.status) }}</span>
          </div>
          <div class="info-item">
            <span class="label">시작 시간:</span>
            <span class="value">{{ formatTimestamp(requestDetail.trace.timestamp) }}</span>
          </div>
          <div class="info-item" v-if="requestDetail.trace.duration_ms">
            <span class="label">총 처리 시간:</span>
            <span class="value duration" :class="getDurationClass(requestDetail.trace.duration_ms)">{{ requestDetail.trace.duration_ms.toFixed(0) }}ms</span>
          </div>
        </div>
      </div>

      <!-- 원본 메시지 -->
      <div class="info-section">
        <h3>💬 원본 요청 메시지</h3>
        <div class="message-box">
          {{ requestDetail.trace.original_message || '메시지 없음' }}
        </div>
      </div>

      <!-- 요청 데이터 -->
      <div class="info-section" v-if="requestDetail.trace.request_data">
        <h3>📤 요청 데이터</h3>
        <div class="collapsible-content">
          <button @click="showRequestData = !showRequestData" class="toggle-btn">
            {{ showRequestData ? '▼' : '▶' }} 상세 데이터 {{ showRequestData ? '숨기기' : '보기' }}
          </button>
          <div v-if="showRequestData" class="json-data">
            <pre>{{ JSON.stringify(requestDetail.trace.request_data, null, 2) }}</pre>
          </div>
        </div>
      </div>

      <!-- 응답 데이터 -->
      <div class="info-section" v-if="requestDetail.trace.response_data">
        <h3>📥 응답 데이터</h3>
        <div class="collapsible-content">
          <button @click="showResponseData = !showResponseData" class="toggle-btn">
            {{ showResponseData ? '▼' : '▶' }} 응답 데이터 {{ showResponseData ? '숨기기' : '보기' }}
          </button>
          <div v-if="showResponseData" class="json-data">
            <pre>{{ JSON.stringify(requestDetail.trace.response_data, null, 2) }}</pre>
          </div>
        </div>
      </div>

      <!-- 처리 단계 타임라인 -->
      <div class="info-section" v-if="requestDetail.trace.steps && requestDetail.trace.steps.length > 0">
        <h3>🚀 처리 단계 타임라인</h3>
        <div class="timeline">
          <div v-for="(step, index) in requestDetail.trace.steps" :key="index" class="timeline-item">
            <div class="timeline-marker" :class="getStepStatusClass(step.status)">
              {{ index + 1 }}
            </div>
            <div class="timeline-content">
              <div class="step-header">
                <span class="step-name">{{ step.step || '알 수 없는 단계' }}</span>
                <span class="step-status" :class="step.status">{{ getStatusLabel(step.status) }}</span>
              </div>
              <div class="step-details">
                <span class="step-time">{{ formatTimestamp(step.timestamp) }}</span>
                <span class="step-duration">{{ step.duration_from_start.toFixed(0) }}ms 경과</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 검증 단계 상세 -->
      <div class="info-section" v-if="requestDetail.validation_steps && requestDetail.validation_steps.length > 0">
        <h3>🔍 검증 단계 상세</h3>
        <div class="validation-steps">
          <div v-for="step in requestDetail.validation_steps" :key="step.step_id" class="validation-step">
            <div class="step-header">
              <span class="stage-badge" :class="step.stage">{{ getStageTitle(step.stage) }}</span>
              <span class="validator-name">{{ step.validator_name }}</span>
              <span class="step-status" :class="step.status">{{ getValidationStatusLabel(step.status) }}</span>
            </div>

            <div class="step-content">
              <!-- 기본 정보 -->
              <div class="step-info">
                <div class="info-row">
                  <span class="label">처리 시간:</span>
                  <span class="value">{{ (step.duration_ms || 0).toFixed(0) }}ms</span>
                </div>
                <div class="info-row" v-if="step.validation_result !== null">
                  <span class="label">검증 결과:</span>
                  <span class="value" :class="step.validation_result ? 'success' : 'failure'">
                    {{ step.validation_result ? '✅ 통과' : '❌ 실패' }}
                  </span>
                </div>
              </div>

              <!-- 입력 데이터 -->
              <div v-if="step.input_data && Object.keys(step.input_data).length > 0" class="data-section">
                <h4>📥 입력 데이터</h4>
                <div class="collapsible-content">
                  <button @click="toggleStepData(step.step_id, 'input')" class="toggle-btn small">
                    {{ getToggleIcon(step.step_id, 'input') }} 입력 데이터 {{ isStepDataVisible(step.step_id, 'input') ? '숨기기' : '보기' }}
                  </button>
                  <div v-if="isStepDataVisible(step.step_id, 'input')" class="json-data small">
                    <pre>{{ JSON.stringify(step.input_data, null, 2) }}</pre>
                  </div>
                </div>
              </div>

              <!-- 출력 데이터 -->
              <div v-if="step.output_data && Object.keys(step.output_data).length > 0" class="data-section">
                <h4>📤 출력 데이터</h4>
                <div class="collapsible-content">
                  <button @click="toggleStepData(step.step_id, 'output')" class="toggle-btn small">
                    {{ getToggleIcon(step.step_id, 'output') }} 출력 데이터 {{ isStepDataVisible(step.step_id, 'output') ? '숨기기' : '보기' }}
                  </button>
                  <div v-if="isStepDataVisible(step.step_id, 'output')" class="json-data small">
                    <pre>{{ JSON.stringify(step.output_data, null, 2) }}</pre>
                  </div>
                </div>
              </div>

              <!-- 에러 상세 -->
              <div v-if="step.error_details" class="error-section">
                <h4>❌ 오류 상세</h4>
                <div class="error-message">{{ step.error_details }}</div>
              </div>

              <!-- 반려된 변수 -->
              <div v-if="step.rejected_variables && step.rejected_variables.length > 0" class="rejected-section">
                <h4>🚫 반려된 변수</h4>
                <div class="rejected-variables">
                  <span v-for="variable in step.rejected_variables" :key="variable" class="variable-tag">
                    {{ variable }}
                  </span>
                </div>
              </div>

              <!-- 검증 오류 -->
              <div v-if="step.validation_errors && step.validation_errors.length > 0" class="validation-errors-section">
                <h4>⚠️ 검증 오류</h4>
                <div class="validation-errors">
                  <div v-for="(error, index) in step.validation_errors" :key="index" class="validation-error">
                    <div class="error-info">
                      <span class="variable">{{ error.variable || '전체' }}</span>
                      <span class="error-text">{{ error.error || error.message || '오류 정보 없음' }}</span>
                    </div>
                    <div class="error-meta" v-if="error.validator_name">
                      <span class="validator">{{ error.validator_name }}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 에러 메시지 (전체) -->
      <div class="info-section" v-if="requestDetail.trace.error_message">
        <h3>❌ 오류 정보</h3>
        <div class="error-message">
          {{ requestDetail.trace.error_message }}
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, onMounted, watch } from 'vue'
import axios from 'axios'

export default {
  name: 'RequestDetailComponent',
  props: {
    traceId: {
      type: String,
      required: true
    }
  },
  setup(props) {
    const requestDetail = ref(null)
    const isLoading = ref(false)
    const error = ref('')

    // 토글 상태
    const showRequestData = ref(false)
    const showResponseData = ref(false)
    const stepDataVisibility = ref({}) // step_id + type -> boolean

    const API_BASE = process.env.VUE_APP_AI_API_URL || 'http://localhost:8000'

    const loadRequestDetail = async () => {
      if (!props.traceId) return

      try {
        isLoading.value = true
        error.value = ''

        const response = await axios.get(`${API_BASE}/monitoring/requests/${props.traceId}`)
        requestDetail.value = response.data
      } catch (err) {
        console.error('요청 상세 정보 로드 실패:', err)
        error.value = err.response?.data?.detail || '요청 상세 정보를 불러올 수 없습니다.'
      } finally {
        isLoading.value = false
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

    const getValidationStatusLabel = (status) => {
      const labels = {
        'processing': '처리 중',
        'success': '성공',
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

    const formatTimestamp = (timestamp) => {
      if (!timestamp) return 'N/A'
      try {
        return new Date(timestamp).toLocaleString('ko-KR')
      } catch {
        return timestamp
      }
    }

    const getDurationClass = (duration) => {
      if (!duration) return ''
      if (duration > 10000) return 'slow'
      if (duration > 5000) return 'medium'
      return 'fast'
    }

    const getStepStatusClass = (status) => {
      if (status === 'completed') return 'success'
      if (status === 'failed') return 'failure'
      return 'processing'
    }

    // 단계별 데이터 토글
    const toggleStepData = (stepId, type) => {
      const key = `${stepId}_${type}`
      stepDataVisibility.value[key] = !stepDataVisibility.value[key]
    }

    const isStepDataVisible = (stepId, type) => {
      const key = `${stepId}_${type}`
      return stepDataVisibility.value[key] || false
    }

    const getToggleIcon = (stepId, type) => {
      return isStepDataVisible(stepId, type) ? '▼' : '▶'
    }

    // Props 변화 감지
    watch(() => props.traceId, (newTraceId) => {
      if (newTraceId) {
        loadRequestDetail()
      }
    })

    onMounted(() => {
      if (props.traceId) {
        loadRequestDetail()
      }
    })

    return {
      requestDetail,
      isLoading,
      error,
      showRequestData,
      showResponseData,
      stepDataVisibility,

      // 함수들
      getRequestTypeLabel,
      getStatusLabel,
      getValidationStatusLabel,
      getStageTitle,
      formatTimestamp,
      getDurationClass,
      getStepStatusClass,
      toggleStepData,
      isStepDataVisible,
      getToggleIcon
    }
  }
}
</script>

<style scoped>
.request-detail {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.loading, .error {
  text-align: center;
  padding: 40px;
  color: #666;
}

.error {
  color: #dc3545;
}

.info-section {
  margin-bottom: 30px;
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  overflow: hidden;
}

.info-section h3 {
  margin: 0;
  padding: 16px 20px;
  background: #f8f9fa;
  border-bottom: 1px solid #e0e0e0;
  font-size: 16px;
  color: #333;
}

.info-section h4 {
  margin: 16px 0 8px 0;
  font-size: 14px;
  color: #555;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 16px;
  padding: 20px;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.label {
  font-size: 12px;
  color: #666;
  font-weight: 500;
}

.value {
  font-size: 14px;
  color: #333;
  word-break: break-all;
}

.value.status.completed {
  color: #28a745;
  font-weight: 600;
}

.value.status.failed {
  color: #dc3545;
  font-weight: 600;
}

.value.duration.fast {
  color: #28a745;
}

.value.duration.medium {
  color: #ffc107;
}

.value.duration.slow {
  color: #dc3545;
}

.message-box {
  padding: 20px;
  background: #f8f9fa;
  border-left: 4px solid #007bff;
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
}

.collapsible-content {
  padding: 20px;
}

.toggle-btn {
  background: #6c757d;
  color: white;
  border: none;
  padding: 8px 12px;
  border-radius: 4px;
  cursor: pointer;
  font-size: 12px;
  margin-bottom: 12px;
  transition: background 0.2s;
}

.toggle-btn:hover {
  background: #545b62;
}

.toggle-btn.small {
  padding: 4px 8px;
  font-size: 11px;
  margin-bottom: 8px;
}

.json-data {
  background: #2d3748;
  color: #e2e8f0;
  padding: 16px;
  border-radius: 6px;
  overflow-x: auto;
  max-height: 300px;
  overflow-y: auto;
}

.json-data.small {
  max-height: 200px;
  padding: 12px;
}

.json-data pre {
  margin: 0;
  font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
  font-size: 12px;
  line-height: 1.4;
}

.timeline {
  padding: 20px;
}

.timeline-item {
  display: flex;
  gap: 16px;
  margin-bottom: 20px;
  align-items: flex-start;
}

.timeline-marker {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  color: white;
  flex-shrink: 0;
}

.timeline-marker.success {
  background: #28a745;
}

.timeline-marker.failure {
  background: #dc3545;
}

.timeline-marker.processing {
  background: #6c757d;
}

.timeline-content {
  flex: 1;
}

.step-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.step-name {
  font-weight: 600;
  color: #333;
}

.step-status {
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 500;
  color: white;
}

.step-status.completed {
  background: #28a745;
}

.step-status.failed {
  background: #dc3545;
}

.step-status.processing {
  background: #6c757d;
}

.step-details {
  display: flex;
  gap: 16px;
  font-size: 12px;
  color: #666;
}

.validation-steps {
  padding: 20px;
}

.validation-step {
  background: #f8f9fa;
  border: 1px solid #e9ecef;
  border-radius: 8px;
  margin-bottom: 20px;
  overflow: hidden;
}

.validation-step .step-header {
  padding: 16px 20px;
  background: white;
  border-bottom: 1px solid #e9ecef;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.stage-badge {
  background: #007bff;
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

.stage-badge.final {
  background: #20c997;
}

.validator-name {
  font-size: 12px;
  color: #666;
  font-style: italic;
}

.step-content {
  padding: 20px;
}

.step-info {
  margin-bottom: 16px;
}

.info-row {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 14px;
}

.info-row .label {
  color: #666;
}

.info-row .value.success {
  color: #28a745;
  font-weight: 600;
}

.info-row .value.failure {
  color: #dc3545;
  font-weight: 600;
}

.data-section {
  margin-bottom: 16px;
  padding: 12px;
  background: #f1f3f4;
  border-radius: 6px;
}

.error-section {
  margin-bottom: 16px;
  padding: 12px;
  background: #fff5f5;
  border-left: 4px solid #dc3545;
  border-radius: 6px;
}

.error-message {
  color: #dc3545;
  font-weight: 500;
  font-size: 14px;
  padding: 12px;
  background: #fff5f5;
  border-left: 4px solid #dc3545;
  border-radius: 4px;
}

.rejected-section {
  margin-bottom: 16px;
}

.rejected-variables {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.variable-tag {
  background: #ffeaa7;
  color: #2d3436;
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}

.validation-errors-section {
  margin-bottom: 16px;
}

.validation-errors {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.validation-error {
  background: #fff5f5;
  border: 1px solid #fed7d7;
  border-radius: 6px;
  padding: 12px;
}

.error-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 8px;
}

.error-info .variable {
  font-weight: 600;
  color: #2d3436;
  font-size: 12px;
}

.error-info .error-text {
  color: #dc3545;
  font-size: 14px;
}

.error-meta {
  font-size: 11px;
  color: #666;
}

.error-meta .validator {
  font-style: italic;
}

/* 반응형 디자인 */
@media (max-width: 768px) {
  .info-grid {
    grid-template-columns: 1fr;
  }

  .step-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }

  .step-details {
    flex-direction: column;
    gap: 4px;
  }

  .validation-step .step-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }

  .info-row {
    flex-direction: column;
    gap: 4px;
  }
}
</style>