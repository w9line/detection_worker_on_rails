<template>
  <div class="live-stream">
    <h2 class="page-title">Потоковая детекция с камеры</h2>

    <div class="grid">
      <!-- Controls -->
      <div class="card">
        <h3 class="card-title">Управление</h3>

        <div class="controls">
          <div class="control-group">
            <label class="control-label">Источник видео</label>
            <select v-model="videoSource" class="input" :disabled="isStreaming">
              <option value="0">Основная камера (0)</option>
              <option value="1">Вторичная камера (1)</option>
            </select>
          </div>

          <div class="control-group">
            <label class="control-label">Порог уверенности</label>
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
              <span class="range-value">{{ confidenceThreshold.toFixed(1) }}</span>
              <span>0.9</span>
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
              {{ isConnecting ? 'Подключение...' : 'Начать стрим' }}
            </button>
            <button
              v-else
              class="btn btn-danger"
              @click="stopStream"
            >
              <Icon name="stop" :size="16" /> Остановить стрим
            </button>
          </div>
        </div>
      </div>

      <!-- Stream Viewer -->
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Поток</h3>
          <div class="stream-status">
            <span :class="['status-dot', isStreaming ? 'active' : 'inactive']"></span>
            <span>{{ isStreaming ? 'Стрим активен' : 'Не активно' }}</span>
          </div>
        </div>

        <div class="stream-container">
          <div v-if="!currentFrame && !isConnecting" class="stream-placeholder">
            <Icon name="camera" :size="64" class="placeholder-icon" />
            <div class="placeholder-text">Нажмите "Начать стрим" для запуска</div>
          </div>

          <div v-if="isConnecting" class="loading-overlay">
            <div class="spinner"></div>
            <span>Подключение к серверу...</span>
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
      <div v-if="detections.length > 0 || isStreaming" class="card">
        <h3 class="card-title">
          Детекции в реальном времени
          <span v-if="detections.length > 0" class="detection-count">{{ detections.length }}</span>
        </h3>

        <div v-if="detections.length === 0" class="no-detections">
          Нет обнаруженных объектов
        </div>

        <div v-else class="detections-grid">
          <div
            v-for="(det, index) in detections"
            :key="index"
            class="detection-card"
          >
            <div class="detection-header">
              <span class="detection-class">{{ det.class }}</span>
              <span class="detection-confidence">{{ (det.confidence * 100).toFixed(1) }}%</span>
            </div>
            <div class="detection-coords">
              [{{ det.bbox.x1 }}, {{ det.bbox.y1 }}, {{ det.bbox.x2 }}, {{ det.bbox.y2 }}]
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
    ws.binaryType = 'arraybuffer'  // Принимаем бинарные данные

    ws.onopen = () => {
      isConnecting.value = false
      isStreaming.value = true

      // Захватываем камеру и начинаем стрим
      startCameraStream()
    }

    ws.onmessage = (event) => {
      // Проверяем тип данных
      if (typeof event.data === 'string') {
        // Текстовые сообщения (ошибки)
        try {
          const data = JSON.parse(event.data)
          if (data.error) {
            alert('Ошибка: ' + data.error)
            stopStream()
          }
        } catch (e) {
          // Игнорируем не-JSON сообщения
        }
        return
      }

      // Бинарные данные: [4 bytes: header length] [JSON header] [JPEG bytes]
      const buffer = event.data
      const headerLength = new DataView(buffer).getUint32(0)
      
      // Парсим JSON header
      const headerBytes = new Uint8Array(buffer, 4, headerLength)
      const header = JSON.parse(new TextDecoder().decode(headerBytes))
      
      // Извлекаем JPEG bytes
      const jpegBytes = new Uint8Array(buffer, 4 + headerLength)
      
      // Освобождаем предыдущий blob URL
      if (currentFrame.value && currentFrame.value.startsWith('blob:')) {
        URL.revokeObjectURL(currentFrame.value)
      }
      
      // Конвертируем JPEG в blob URL
      const blob = new Blob([jpegBytes], { type: 'image/jpeg' })
      const url = URL.createObjectURL(blob)
      
      // Обновляем кадр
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

      // Отправляем как бинарные JPEG bytes (без base64!)
      canvas.toBlob((blob) => {
        if (!blob || !ws || ws.readyState !== WebSocket.OPEN) return
        
        blob.arrayBuffer().then((buffer) => {
          ws.send(buffer)
        })
      }, 'image/jpeg', 0.8)

      // Планируем следующий кадр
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

  // Освобождаем URL для последнего кадра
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

.controls {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.control-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.control-label {
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--color-text-secondary);
}

.range-input {
  width: 100%;
  height: 6px;
  border-radius: 3px;
  background: var(--color-bg-tertiary);
  outline: none;
  -webkit-appearance: none;
}

.range-input::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--color-accent);
  cursor: pointer;
  border: 2px solid var(--color-bg-secondary);
}

.range-input::-moz-range-thumb {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--color-accent);
  cursor: pointer;
  border: 2px solid var(--color-bg-secondary);
}

.range-labels {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 0.75rem;
  color: var(--color-text-tertiary);
}

.range-value {
  font-weight: 600;
  color: var(--color-accent);
  font-size: 0.875rem;
}

.control-actions {
  display: flex;
  gap: 8px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.stream-status {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.875rem;
  color: var(--color-text-secondary);
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--color-text-tertiary);
}

.status-dot.active {
  background: var(--color-success);
  box-shadow: 0 0 8px var(--color-success);
}

.stream-container {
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

.stream-frame {
  max-width: 100%;
  max-height: 70vh;
  display: block;
}

.stream-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  color: var(--color-text-tertiary);
}

.placeholder-icon {
  color: var(--color-text-tertiary);
}

.placeholder-text {
  font-size: 1rem;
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

.detection-count {
  display: inline-block;
  margin-left: 8px;
  padding: 2px 8px;
  background: var(--color-accent);
  color: white;
  border-radius: 12px;
  font-size: 0.75rem;
  font-weight: 600;
}

.no-detections {
  text-align: center;
  color: var(--color-text-tertiary);
  padding: 40px 20px;
}

.detections-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 12px;
  max-height: 300px;
  overflow-y: auto;
}

.detection-card {
  background: var(--color-bg-primary);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  padding: 12px;
}

.detection-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.detection-class {
  font-weight: 600;
  color: var(--color-text-primary);
  font-size: 0.875rem;
}

.detection-confidence {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--color-success);
}

.detection-coords {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  font-size: 0.75rem;
  color: var(--color-text-tertiary);
}
</style>
