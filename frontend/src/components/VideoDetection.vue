<template>
  <div class="video-detection">
    <h2 class="page-title">Обработка видео</h2>

    <div class="grid">
      <!-- Upload Section -->
      <div class="card">
        <h3 class="card-title">Загрузка видео</h3>

        <div
          class="upload-area"
          :class="{ dragover: isDragOver }"
          @click="triggerFileInput"
          @dragover.prevent="isDragOver = true"
          @dragleave="isDragOver = false"
          @drop.prevent="handleDrop"
        >
          <div class="upload-icon-wrapper">
            <Icon name="video" :size="32" class="upload-icon" />
          </div>
          <div class="upload-text">Перетащите видео сюда</div>
          <div class="upload-hint">или кликните для выбора файла</div>
          <div class="upload-specs">MP4, AVI, MOV</div>
          <input
            ref="fileInput"
            type="file"
            accept="video/*"
            @change="handleFileSelect"
            style="display: none"
          >
        </div>

        <div v-if="selectedFile" class="file-info">
          <div class="file-meta">
            <div class="file-name">{{ selectedFile.name }}</div>
            <div class="file-size">{{ formatFileSize(selectedFile.size) }}</div>
          </div>
          <div class="file-actions">
            <button
              class="btn btn-primary"
              :disabled="isUploading || isProcessing"
              @click="uploadVideo"
            >
              <Icon name="rocket" :size="16" /> Загрузить и начать анализ
            </button>
            <button class="btn" :disabled="isUploading || isProcessing" @click="clearSelection">
              Очистить
            </button>
          </div>
        </div>

        <div v-if="errorMessage" class="error-message">
          <Icon name="alert-circle" :size="16" />
          <span>{{ errorMessage }}</span>
        </div>
      </div>

      <!-- Video Player Section -->
      <div v-if="taskId || isProcessing" class="card monitoring-card">
        <div class="card-header">
          <h3 class="card-title">Статус обработки</h3>
          <span :class="['badge', statusBadge]">{{ statusText }}</span>
        </div>

        <div class="video-container">
          <div v-if="!currentFrame && !isProcessing" class="video-placeholder">
            <Icon name="video" :size="48" class="placeholder-icon" />
            <p>Здесь появится поток обработки</p>
          </div>

          <div v-if="isProcessing && !currentFrame" class="loading-overlay">
            <div class="spinner"></div>
            <span>Подключение к потоку...</span>
          </div>

          <img
            v-if="currentFrame"
            :src="currentFrame"
            alt="Обработанный кадр"
            class="video-frame"
          >
        </div>

        <!-- Progress Bar -->
        <div v-if="isProcessing || currentFrameNum > 0" class="progress-section">
          <div class="progress-info">
            <span class="progress-label">Прогресс обработки</span>
            <span class="progress-value">{{ progress.toFixed(1) }}%</span>
          </div>
          <div class="progress-track">
            <div
              class="progress-fill"
              :style="{ width: progress + '%' }"
            ></div>
          </div>
          <div class="progress-detail">
            Кадр {{ currentFrameNum }} из {{ totalFrames }}
          </div>
        </div>

        <!-- Stats -->
        <div v-if="isProcessing || currentFrameNum > 0" class="stats-grid">
          <div class="stat-item">
            <div class="stat-label">Всего кадров</div>
            <div class="stat-value">{{ totalFrames }}</div>
          </div>
          <div class="stat-item">
            <div class="stat-label">Детекций</div>
            <div class="stat-value">{{ totalDetections }}</div>
          </div>
          <div class="stat-item">
            <div class="stat-label">Скорость</div>
            <div class="stat-value">{{ fps }} FPS</div>
          </div>
        </div>

        <!-- Current Detections -->
        <div v-if="currentDetections.length > 0" class="detections-pane">
          <h4 class="pane-title">Текущие находки: {{ currentDetections.length }}</h4>
          <div class="detection-chips">
            <div
              v-for="(det, index) in currentDetections"
              :key="index"
              class="detection-chip"
            >
              <span class="chip-class">{{ det.class }}</span>
              <span class="chip-conf">{{ (det.confidence * 100).toFixed(0) }}%</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import Icon from './Icon.vue'

const fileInput = ref(null)
const selectedFile = ref(null)
const isDragOver = ref(false)
const isUploading = ref(false)
const isProcessing = ref(false)
const taskId = ref(null)
const videoPath = ref(null)
const currentFrame = ref('')
const currentFrameNum = ref(0)
const totalFrames = ref(0)
const totalDetections = ref(0)
const fps = ref(0)
const currentDetections = ref([])
const status = ref('')
const errorMessage = ref('')
let ws = null

const MAX_SIZE = 100 * 1024 * 1024 // 100MB
const ALLOWED_EXTENSIONS = ['.mp4', '.avi', '.mov']

function validateFile(file) {
  errorMessage.value = ''
  
  const extension = file.name.substring(file.name.lastIndexOf('.')).toLowerCase()
  if (!ALLOWED_EXTENSIONS.includes(extension)) {
    errorMessage.value = `Поддерживаются только форматы: ${ALLOWED_EXTENSIONS.join(', ')}`
    return false
  }
  
  if (file.size > MAX_SIZE) {
    errorMessage.value = `Размер видео превышает 100MB (текущий: ${(file.size / 1024 / 1024).toFixed(1)}MB)`
    return false
  }
  
  return true
}

const progress = computed(() => {
  if (totalFrames.value === 0) return 0
  return ((currentFrameNum.value + 1) / totalFrames.value) * 100
})

const statusBadge = computed(() => {
  if (status.value === 'processing') return 'badge-warning'
  if (status.value === 'completed') return 'badge-success'
  if (status.value === 'error') return 'badge-danger'
  return 'badge-info'
})

const statusText = computed(() => {
  if (status.value === 'processing') return 'В процессе'
  if (status.value === 'completed') return 'Завершено'
  if (status.value === 'error') return 'Ошибка'
  return 'Ожидание'
})

function triggerFileInput() {
  fileInput.value?.click()
}

function handleDrop(e) {
  isDragOver.value = false
  const files = e.dataTransfer.files
  if (files.length > 0) {
    const file = files[0]
    if (validateFile(file)) {
      selectedFile.value = file
    } else {
      selectedFile.value = null
    }
  }
}

function handleFileSelect(e) {
  if (e.target.files.length > 0) {
    const file = e.target.files[0]
    if (validateFile(file)) {
      selectedFile.value = file
    } else {
      selectedFile.value = null
      e.target.value = ''
    }
  }
}

function clearSelection() {
  selectedFile.value = null
  taskId.value = null
  videoPath.value = null
  currentFrame.value = ''
  currentFrameNum.value = 0
  totalFrames.value = 0
  totalDetections.value = 0
  fps.value = 0
  currentDetections.value = []
  status.value = ''
  errorMessage.value = ''
  if (ws) {
    ws.close()
    ws = null
  }
  if (fileInput.value) {
    fileInput.value.value = ''
  }
}

function formatFileSize(bytes) {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(2) + ' KB'
  return (bytes / 1024 / 1024).toFixed(2) + ' MB'
}

async function uploadVideo() {
  if (!selectedFile.value) return

  isUploading.value = true
  status.value = 'processing'

  const formData = new FormData()
  formData.append('file', selectedFile.value)

  try {
    const response = await fetch('/detect/video', {
      method: 'POST',
      body: formData
    })

    const result = await response.json()

    if (result.error) {
      alert('Ошибка загрузки: ' + result.error)
      status.value = 'error'
      isUploading.value = false
      return
    }

    taskId.value = result.task_id
    videoPath.value = result.video_path
    isUploading.value = false

    await connectToVideoStream(result.task_id, result.video_path)

  } catch (error) {
    alert('Ошибка загрузки: ' + error.message)
    status.value = 'error'
    isUploading.value = false
  }
}

function connectToVideoStream(taskIdValue, videoPathValue) {
  return new Promise((resolve, reject) => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/ws/detect/video/${taskIdValue}`

    ws = new WebSocket(wsUrl)

    ws.onopen = () => {
      isProcessing.value = true
      status.value = 'processing'

      ws.send(JSON.stringify({
        video_path: videoPathValue
      }))

      resolve()
    }

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data)

      if (data.status === 'processing') {
        totalFrames.value = data.total_frames
        fps.value = data.fps.toFixed(1)
      }

      if (data.status === 'completed') {
        status.value = 'completed'
        isProcessing.value = false
        return
      }

      if (data.error) {
        status.value = 'error'
        isProcessing.value = false
        reject(new Error(data.error))
        return
      }

      if (data.image) {
        currentFrame.value = data.image
        currentFrameNum.value = data.frame + 1
        totalDetections.value = data.total_detections
        currentDetections.value = data.detections
      }
    }

    ws.onerror = () => {
      status.value = 'error'
      isProcessing.value = false
      reject(new Error('Ошибка WebSocket'))
    }

    ws.onclose = () => {
      if (status.value !== 'completed') {
        status.value = 'error'
      }
      isProcessing.value = false
    }
  })
}
</script>

<style scoped>
.video-detection {
  animation: fadeIn 0.4s ease-out;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.page-title {
  font-size: 2.5rem;
  margin-bottom: 40px;
  text-align: center;
  color: var(--color-text-primary);
}

.grid {
  display: flex;
  flex-direction: column;
  gap: 32px;
}

.card {
  max-width: 900px;
  margin-left: auto;
  margin-right: auto;
  width: 100%;
}

.upload-area {
  border: 1px dashed var(--color-border);
  border-radius: var(--radius-md);
  padding: 60px 24px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  background: var(--color-bg-secondary);
}

.upload-area:hover {
  border-color: var(--color-accent);
  background: var(--color-bg-tertiary);
}

.upload-area.dragover {
  border-color: var(--color-accent);
  background: var(--color-bg-active);
  transform: scale(1.005);
}

.upload-icon-wrapper {
  background: var(--color-bg-tertiary);
  width: 64px;
  height: 64px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto 24px;
}

.upload-icon {
  color: var(--color-text-secondary);
}

.upload-text {
  font-family: var(--font-serif);
  font-size: 1.125rem;
  font-weight: 700;
  color: var(--color-text-primary);
  margin-bottom: 8px;
}

.upload-hint {
  font-size: 0.9375rem;
  color: var(--color-text-secondary);
  margin-bottom: 12px;
}

.upload-specs {
  font-size: 0.8125rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--color-text-tertiary);
}

.file-info {
  margin-top: 24px;
  padding: 24px;
  background: var(--color-bg-tertiary);
  border-radius: var(--radius-sm);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 20px;
  animation: slideDown 0.3s ease-out;
}

@keyframes slideDown {
  from { opacity: 0; transform: translateY(-10px); }
  to { opacity: 1; transform: translateY(0); }
}

.error-message {
  margin-top: 16px;
  padding: 12px 16px;
  background: var(--color-danger-bg);
  color: var(--color-danger);
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.875rem;
  font-weight: 500;
  animation: shake 0.4s cubic-bezier(.36,.07,.19,.97) both;
}

@keyframes shake {
  10%, 90% { transform: translate3d(-1px, 0, 0); }
  20%, 80% { transform: translate3d(2px, 0, 0); }
  30%, 50%, 70% { transform: translate3d(-4px, 0, 0); }
  40%, 60% { transform: translate3d(4px, 0, 0); }
}

.file-meta {
  flex: 1;
}

.file-name {
  font-family: var(--font-serif);
  font-weight: 700;
  color: var(--color-text-primary);
  margin-bottom: 4px;
}

.file-size {
  font-size: 0.8125rem;
  color: var(--color-text-tertiary);
}

.file-actions {
  display: flex;
  gap: 12px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.video-container {
  position: relative;
  background: var(--color-bg-tertiary);
  border-radius: var(--radius-sm);
  overflow: hidden;
  min-height: 400px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 8px;
}

.video-frame {
  max-width: 100%;
  max-height: 70vh;
  display: block;
  border-radius: 2px;
}

.video-placeholder {
  color: var(--color-text-tertiary);
  text-align: center;
}

.placeholder-icon {
  margin-bottom: 16px;
  opacity: 0.5;
}

.loading-overlay {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
  color: var(--color-text-secondary);
}

.spinner {
  border: 2px solid var(--color-border);
  border-top: 2px solid var(--color-text-primary);
  border-radius: 50%;
  width: 32px;
  height: 32px;
  animation: spin 1s cubic-bezier(0.4, 0, 0.2, 1) infinite;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

.progress-section {
  margin-top: 32px;
  padding: 24px;
  background: var(--color-bg-tertiary);
  border-radius: var(--radius-sm);
}

.progress-info {
  display: flex;
  justify-content: space-between;
  margin-bottom: 12px;
}

.progress-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--color-text-secondary);
}

.progress-value {
  font-family: var(--font-sans);
  font-weight: 700;
  color: var(--color-text-primary);
}

.progress-track {
  width: 100%;
  height: 4px;
  background: var(--color-bg-active);
  border-radius: 2px;
  overflow: hidden;
  margin-bottom: 12px;
}

.progress-fill {
  height: 100%;
  background: var(--color-text-primary);
  transition: width 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.progress-detail {
  font-size: 0.8125rem;
  color: var(--color-text-tertiary);
  text-align: right;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 20px;
  margin-top: 24px;
}

.stat-item {
  text-align: center;
  padding: 16px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
}

.stat-label {
  font-size: 0.75rem;
  color: var(--color-text-tertiary);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 8px;
}

.stat-value {
  font-family: var(--font-serif);
  font-size: 1.5rem;
  font-weight: 700;
  color: var(--color-text-primary);
}

.detections-pane {
  margin-top: 32px;
  padding-top: 32px;
  border-top: 1px solid var(--color-border);
}

.pane-title {
  font-size: 0.9375rem;
  font-weight: 700;
  margin-bottom: 16px;
  color: var(--color-text-secondary);
}

.detection-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.detection-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  background: var(--color-bg-active);
  border-radius: 4px;
  font-size: 0.8125rem;
}

.chip-class {
  font-weight: 600;
  color: var(--color-text-primary);
}

.chip-conf {
  color: var(--color-text-tertiary);
}

@media (max-width: 640px) {
  .file-info {
    flex-direction: column;
    align-items: flex-start;
  }
  
  .file-actions {
    width: 100%;
  }
  
  .file-actions .btn {
    flex: 1;
  }
  
  .stats-grid {
    grid-template-columns: 1fr;
  }
}
</style>
