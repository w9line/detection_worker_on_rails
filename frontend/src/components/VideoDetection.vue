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
          <Icon name="video" :size="48" class="upload-icon" />
          <div class="upload-text">Перетащите видео сюда</div>
          <div class="upload-hint">или кликните для выбора файла</div>
          <div class="upload-hint">MP4, AVI, MOV</div>
          <input
            ref="fileInput"
            type="file"
            accept="video/*"
            @change="handleFileSelect"
            style="display: none"
          >
        </div>

        <div v-if="selectedFile" class="file-info">
          <div class="file-name">{{ selectedFile.name }}</div>
          <div class="file-size">{{ formatFileSize(selectedFile.size) }}</div>
          <div class="file-actions">
            <button
              class="btn btn-primary"
              :disabled="isUploading || isProcessing"
              @click="uploadVideo"
            >
              <Icon name="rocket" :size="16" /> Загрузить и обработать
            </button>
            <button class="btn" :disabled="isUploading || isProcessing" @click="clearSelection">
              <Icon name="close" :size="16" /> Очистить
            </button>
          </div>
        </div>
      </div>

      <!-- Video Player Section -->
      <div v-if="taskId || isProcessing" class="card">
        <div class="card-header">
          <h3 class="card-title">Обработка видео</h3>
          <span :class="['badge', statusBadge]">{{ statusText }}</span>
        </div>

        <div class="video-container">
          <div v-if="!currentFrame && !isProcessing" class="video-placeholder">
            <Icon name="video" :size="48" class="placeholder-icon" />
            <span>Здесь появится обработанное видео</span>
          </div>

          <div v-if="isProcessing && !currentFrame" class="loading-overlay">
            <div class="spinner"></div>
            <span>Подключение к серверу...</span>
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
            <span>Кадр {{ currentFrameNum }} из {{ totalFrames }}</span>
            <span>{{ progress.toFixed(1) }}%</span>
          </div>
          <div class="progress-bar">
            <div
              class="progress-fill"
              :style="{ width: progress + '%' }"
            ></div>
          </div>
        </div>

        <!-- Stats -->
        <div v-if="isProcessing || currentFrameNum > 0" class="stats-grid">
          <div class="stat-card">
            <div class="stat-label">Кадр</div>
            <div class="stat-value">{{ currentFrameNum }}</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">Всего кадров</div>
            <div class="stat-value">{{ totalFrames }}</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">Детекций</div>
            <div class="stat-value">{{ totalDetections }}</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">FPS видео</div>
            <div class="stat-value">{{ fps }}</div>
          </div>
        </div>

        <!-- Current Detections -->
        <div v-if="currentDetections.length > 0" class="detections-list">
          <h4 class="detections-title">Текущие детекции: {{ currentDetections.length }}</h4>
          <div class="detection-items">
            <div
              v-for="(det, index) in currentDetections"
              :key="index"
              class="detection-item"
            >
              <span class="detection-class">
                <span class="badge badge-info">{{ det.class }}</span>
              </span>
              <div class="confidence-bar">
                <div
                  class="confidence-fill"
                  :style="{ width: (det.confidence * 100) + '%' }"
                ></div>
                <span class="confidence-text">{{ (det.confidence * 100).toFixed(1) }}%</span>
              </div>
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
let ws = null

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
  if (status.value === 'processing') return 'Обработка'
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
  if (files.length > 0 && files[0].type.startsWith('video/')) {
    selectedFile.value = files[0]
  }
}

function handleFileSelect(e) {
  if (e.target.files.length > 0) {
    selectedFile.value = e.target.files[0]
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

    // Подключаемся к WebSocket для стриминга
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
  max-width: 1200px;
  margin: 0 auto;
}

.page-title {
  font-size: 1.5rem;
  font-weight: 600;
  margin-bottom: 24px;
  color: var(--color-text-primary);
}

.grid {
  display: grid;
  gap: 20px;
}

.upload-area {
  border: 2px dashed var(--color-border);
  border-radius: var(--radius-lg);
  padding: 40px 20px;
  text-align: center;
  cursor: pointer;
  transition: all 0.2s ease;
  background: var(--color-bg-primary);
}

.upload-area:hover {
  border-color: var(--color-accent);
  background: var(--color-bg-active);
}

.upload-area.dragover {
  border-color: var(--color-accent);
  background: var(--color-bg-active);
  transform: scale(1.01);
}

.upload-icon {
  color: var(--color-accent);
  margin-bottom: 12px;
}

.placeholder-icon {
  color: var(--color-text-tertiary);
  margin-bottom: 12px;
}

.upload-text {
  font-size: 1rem;
  font-weight: 500;
  color: var(--color-text-primary);
  margin-bottom: 8px;
}

.upload-hint {
  font-size: 0.875rem;
  color: var(--color-text-secondary);
}

.file-info {
  margin-top: 16px;
  padding: 16px;
  background: var(--color-bg-primary);
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border);
}

.file-name {
  font-weight: 600;
  color: var(--color-text-primary);
  margin-bottom: 4px;
  word-break: break-all;
}

.file-size {
  font-size: 0.875rem;
  color: var(--color-text-secondary);
  margin-bottom: 12px;
}

.file-actions {
  display: flex;
  gap: 8px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.video-container {
  position: relative;
  background: var(--color-bg-primary);
  border-radius: var(--radius-md);
  overflow: hidden;
  min-height: 400px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--color-border);
}

.video-frame {
  max-width: 100%;
  max-height: 70vh;
  display: block;
}

.video-placeholder {
  color: var(--color-text-tertiary);
  font-size: 1.1rem;
  text-align: center;
}

.loading-overlay {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  color: var(--color-text-secondary);
}

.spinner {
  border: 3px solid var(--color-bg-tertiary);
  border-top: 3px solid var(--color-accent);
  border-radius: 50%;
  width: 32px;
  height: 32px;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

.progress-section {
  margin-top: 20px;
}

.progress-info {
  display: flex;
  justify-content: space-between;
  font-size: 0.875rem;
  color: var(--color-text-secondary);
  margin-bottom: 8px;
}

.progress-bar {
  width: 100%;
  height: 8px;
  background: var(--color-bg-primary);
  border-radius: 4px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--color-accent), var(--color-accent-hover));
  transition: width 0.3s ease;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 12px;
  margin-top: 20px;
}

.stat-card {
  background: var(--color-bg-primary);
  padding: 12px;
  border-radius: var(--radius-md);
  text-align: center;
  border: 1px solid var(--color-border);
}

.stat-label {
  font-size: 0.75rem;
  color: var(--color-text-secondary);
  margin-bottom: 4px;
}

.stat-value {
  font-size: 1.25rem;
  font-weight: 600;
  color: var(--color-accent);
}

.detections-list {
  margin-top: 20px;
}

.detections-title {
  font-size: 0.875rem;
  font-weight: 600;
  margin-bottom: 12px;
  color: var(--color-text-primary);
}

.detection-items {
  max-height: 200px;
  overflow-y: auto;
}

.detection-item {
  padding: 10px;
  background: var(--color-bg-primary);
  border-radius: var(--radius-sm);
  margin-bottom: 8px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  border: 1px solid var(--color-border);
}

.confidence-bar {
  position: relative;
  height: 24px;
  background: var(--color-bg-tertiary);
  border-radius: 4px;
  overflow: hidden;
  min-width: 120px;
}

.confidence-fill {
  position: absolute;
  height: 100%;
  background: linear-gradient(90deg, var(--color-success), #2ea043);
  transition: width 0.3s ease;
}

.confidence-text {
  position: relative;
  z-index: 1;
  line-height: 24px;
  padding: 0 8px;
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--color-text-primary);
  mix-blend-mode: difference;
}
</style>
