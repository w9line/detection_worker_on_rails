<template>
  <div class="live-stream">
    <h2 class="page-title">Мониторинг в реальном времени</h2>

    <div class="grid">
      <!-- Controls -->
      <div class="card">
        <h3 class="card-title">Параметры наблюдения</h3>

        <div class="controls">
          <div class="control-row">
            <div class="control-group">
              <label class="control-label">Источник видео</label>
              <select v-model="videoSource" class="input" :disabled="isStreaming">
                <option value="0">Основная камера (0)</option>
                <option value="1">Вторичная камера (1)</option>
              </select>
            </div>

            <div class="control-group">
              <label class="control-label">Порог уверенности: <span class="range-value">{{ confidenceThreshold.toFixed(1) }}</span></label>
              <div class="range-container">
                <input
                  v-model.number="confidenceThreshold"
                  type="range"
                  min="0.1"
                  max="0.9"
                  step="0.1"
                  class="range-input"
                  :disabled="isStreaming"
                >
                <div class="range-labels">
                  <span>0.1</span>
                  <span>0.9</span>
                </div>
              </div>
            </div>
          </div>

          <div class="control-actions">
            <button
              v-if="!isStreaming"
              class="btn btn-primary"
              :disabled="isConnecting"
              @click="startStream"
            >
              <Icon v-if="isConnecting" name="loading" :size="16" />
              <Icon v-else name="play" :size="16" />
              {{ isConnecting ? 'Подключение...' : 'Запустить мониторинг' }}
            </button>
            <button
              v-else
              class="btn btn-danger"
              @click="stopStream"
            >
              <Icon name="stop" :size="16" /> Остановить наблюдение
            </button>
          </div>
        </div>
      </div>

      <!-- Stream Viewer -->
      <div class="card viewer-card">
        <div class="card-header">
          <h3 class="card-title">Прямой эфир</h3>
          <div class="stream-status">
            <span :class="['status-dot', isStreaming ? 'active' : 'inactive']"></span>
            <span>{{ isStreaming ? 'Трансляция активна' : 'Ожидание запуска' }}</span>
          </div>
        </div>

        <div class="stream-container">
          <div v-if="!currentFrame && !isConnecting" class="stream-placeholder">
            <div class="placeholder-icon-wrapper">
              <Icon name="camera" :size="48" class="placeholder-icon" />
            </div>
            <p>Нажмите «Запустить мониторинг», чтобы начать сеанс наблюдения.</p>
          </div>

          <div v-if="isConnecting" class="loading-overlay">
            <div class="spinner"></div>
            <span>Установка соединения...</span>
          </div>

          <img
            v-if="currentFrame"
            :src="currentFrame"
            alt="Потоковый кадр"
            class="stream-frame"
          >
        </div>
      </div>

      <!-- Live Detections -->
      <div v-if="detections.length > 0 || isStreaming" class="card detections-card">
        <h3 class="card-title">
          Активные детекции
          <span v-if="detections.length > 0" class="detection-count">{{ detections.length }}</span>
        </h3>

        <div v-if="detections.length === 0" class="no-detections">
          Нет объектов в поле зрения.
        </div>

        <div v-else class="detections-stream">
          <div
            v-for="(det, index) in detections"
            :key="index"
            class="detection-log-item"
          >
            <div class="log-header">
              <span class="log-class">{{ det.class }}</span>
              <span class="log-conf">{{ (det.confidence * 100).toFixed(1) }}% точность</span>
            </div>
            <div class="log-meta">
              Объект обнаружен в секторе [{{ det.bbox.x1 }}, {{ det.bbox.y1 }}, {{ det.bbox.x2 }}, {{ det.bbox.y2 }}]
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onUnmounted } from 'vue'
import Icon from './Icon.vue'

const videoSource = ref('0')
const confidenceThreshold = ref(0.5)
const isStreaming = ref(false)
const isConnecting = ref(false)
const currentFrame = ref('')
const detections = ref([])
let ws = null
let canvas = null
let videoElement = null
let stream = null

async function startStream() {
  isConnecting.value = true
  currentFrame.value = ''
  detections.value = []

  try {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/ws/detect/stream`

    ws = new WebSocket(wsUrl)
    ws.binaryType = 'arraybuffer'

    ws.onopen = () => {
      isConnecting.value = false
      isStreaming.value = true
      startCameraStream()
    }

    ws.onmessage = (event) => {
      if (typeof event.data === 'string') {
        try {
          const data = JSON.parse(event.data)
          if (data.error) {
            alert('Ошибка: ' + data.error)
            stopStream()
          }
        } catch (e) {}
        return
      }

      const buffer = event.data
      const headerLength = new DataView(buffer).getUint32(0)
      const headerBytes = new Uint8Array(buffer, 4, headerLength)
      const header = JSON.parse(new TextDecoder().decode(headerBytes))
      const jpegBytes = new Uint8Array(buffer, 4 + headerLength)
      
      if (currentFrame.value && currentFrame.value.startsWith('blob:')) {
        URL.revokeObjectURL(currentFrame.value)
      }
      
      const blob = new Blob([jpegBytes], { type: 'image/jpeg' })
      const url = URL.createObjectURL(blob)
      
      currentFrame.value = url
      detections.value = header.detections || []
    }

    ws.onerror = () => {
      alert('Ошибка WebSocket')
      stopStream()
    }

    ws.onclose = () => {
      if (isStreaming.value) {
        stopStream()
      }
    }

  } catch (error) {
    alert('Ошибка подключения: ' + error.message)
    isConnecting.value = false
  }
}

async function startCameraStream() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: {
        deviceId: videoSource.value !== '0' ? videoSource.value : undefined
      }
    })

    videoElement = document.createElement('video')
    videoElement.srcObject = stream
    videoElement.autoplay = true
    videoElement.muted = true

    await new Promise((resolve) => {
      videoElement.onloadedmetadata = () => {
        videoElement.play()
        resolve()
      }
    })

    canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d')

    function sendFrame() {
      if (!isStreaming.value || !ws || ws.readyState !== WebSocket.OPEN) {
        return
      }

      canvas.width = videoElement.videoWidth
      canvas.height = videoElement.videoHeight
      ctx.drawImage(videoElement, 0, 0)

      canvas.toBlob((blob) => {
        if (!blob || !ws || ws.readyState !== WebSocket.OPEN) return
        
        blob.arrayBuffer().then((buffer) => {
          ws.send(buffer)
        })
      }, 'image/jpeg', 0.8)

      requestAnimationFrame(sendFrame)
    }

    sendFrame()

  } catch (error) {
    alert('Ошибка доступа к камере: ' + error.message)
    stopStream()
  }
}

function stopStream() {
  isStreaming.value = false
  isConnecting.value = false

  if (ws) {
    ws.close()
    ws = null
  }

  if (stream) {
    stream.getTracks().forEach(track => track.stop())
    stream = null
  }

  if (videoElement) {
    videoElement.srcObject = null
    videoElement = null
  }

  if (currentFrame.value && currentFrame.value.startsWith('blob:')) {
    URL.revokeObjectURL(currentFrame.value)
  }

  currentFrame.value = ''
  detections.value = []
}

onUnmounted(() => {
  stopStream()
})
</script>

<style scoped>
.live-stream {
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

.controls {
  display: flex;
  flex-direction: column;
  gap: 32px;
}

.control-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 40px;
}

.control-group {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.control-label {
  font-size: 0.75rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: var(--color-text-tertiary);
}

.input {
  width: 100%;
  padding: 14px 20px;
  background: rgba(255, 255, 255, 0.4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  color: var(--color-text-primary);
  font-family: var(--font-sans);
  font-size: 0.9375rem;
  cursor: pointer;
  transition: all 0.3s ease;
  appearance: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 16px center;
  padding-right: 48px;
}

.input:hover {
  background-color: rgba(255, 255, 255, 0.6);
  border-color: var(--color-accent);
}

.range-container {
  padding: 12px 0;
}

.range-input {
  width: 100%;
  height: 6px;
  background: var(--color-bg-active);
  border-radius: var(--radius-full);
  outline: none;
  -webkit-appearance: none;
  cursor: pointer;
}

.range-input::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 20px;
  height: 20px;
  background: white;
  border-radius: 50%;
  cursor: pointer;
  border: none;
  box-shadow: 
    0 4px 10px rgba(0, 0, 0, 0.1),
    0 0 0 4px rgba(217, 119, 87, 0.1);
  transition: all 0.2s ease;
}

.range-input::-webkit-slider-thumb:hover {
  transform: scale(1.15);
  box-shadow: 
    0 6px 14px rgba(0, 0, 0, 0.15),
    0 0 0 6px rgba(217, 119, 87, 0.2);
}

.range-labels {
  display: flex;
  justify-content: space-between;
  margin-top: 12px;
  font-size: 0.75rem;
  font-weight: 500;
  color: var(--color-text-tertiary);
}

.range-value {
  font-family: var(--font-sans);
  color: var(--color-accent);
  font-weight: 700;
  margin-left: 8px;
}

.control-actions {
  display: flex;
  justify-content: center;
  padding-top: 32px;
  border-top: 1px solid var(--color-border);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.stream-status {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.8125rem;
  color: var(--color-text-secondary);
  background: var(--color-bg-tertiary);
  padding: 6px 12px;
  border-radius: 20px;
  border: 1px solid var(--color-border);
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--color-text-tertiary);
}

.status-dot.active {
  background: var(--color-success);
  box-shadow: 0 0 8px var(--color-success);
}

.stream-container {
  position: relative;
  background: var(--color-bg-tertiary);
  border-radius: var(--radius-sm);
  overflow: hidden;
  min-height: 480px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 8px;
}

.stream-frame {
  max-width: 100%;
  max-height: 70vh;
  display: block;
  border-radius: 2px;
}

.stream-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 24px;
  color: var(--color-text-tertiary);
  text-align: center;
  max-width: 320px;
}

.placeholder-icon-wrapper {
  width: 80px;
  height: 80px;
  background: var(--color-bg-hover);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0.6;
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

.detection-count {
  display: inline-block;
  margin-left: 12px;
  padding: 2px 10px;
  background: var(--color-text-primary);
  color: var(--color-bg-primary);
  border-radius: 12px;
  font-family: var(--font-sans);
  font-size: 0.75rem;
  font-weight: 700;
}

.no-detections {
  text-align: center;
  color: var(--color-text-tertiary);
  padding: 40px 20px;
  font-style: italic;
}

.detections-stream {
  display: flex;
  flex-direction: column;
  gap: 16px;
  max-height: 400px;
  overflow-y: auto;
  padding-right: 12px;
}

.detection-log-item {
  padding: 16px;
  background: var(--color-bg-tertiary);
  border-left: 3px solid var(--color-accent);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
}

.log-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}

.log-class {
  font-family: var(--font-serif);
  font-weight: 700;
  font-size: 1rem;
}

.log-conf {
  font-size: 0.8125rem;
  color: var(--color-text-tertiary);
}

.log-meta {
  font-family: var(--font-sans);
  font-size: 0.75rem;
  color: var(--color-text-tertiary);
}

@media (max-width: 640px) {
  .control-row {
    grid-template-columns: 1fr;
  }
}
</style>
