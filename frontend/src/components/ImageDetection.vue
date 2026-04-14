<template>
  <div class="image-detection">
    <h2 class="page-title">Обработка изображений</h2>

    <div class="grid">
      <!-- Upload Section -->
      <div class="card">
        <h3 class="card-title">Загрузка изображения</h3>

        <div
          class="upload-area"
          :class="{ dragover: isDragOver }"
          @click="triggerFileInput"
          @dragover.prevent="isDragOver = true"
          @dragleave="isDragOver = false"
          @drop.prevent="handleDrop"
        >
          <Icon name="upload" :size="48" class="upload-icon" />
          <div class="upload-text">Перетащите изображение сюда</div>
          <div class="upload-hint">или кликните для выбора файла</div>
          <div class="upload-hint">JPEG, PNG до 10MB</div>
          <input
            ref="fileInput"
            type="file"
            accept="image/*"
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
              :disabled="isProcessing"
              @click="detectImage"
            >
              <Icon name="search" :size="16" /> Детектировать
            </button>
            <button class="btn" @click="clearSelection">
              <Icon name="close" :size="16" /> Очистить
            </button>
          </div>
        </div>
      </div>

      <!-- Results Section -->
      <div v-if="resultImage || isProcessing" class="card">
        <h3 class="card-title">Результат</h3>

        <div v-if="isProcessing" class="processing-indicator">
          <div class="spinner"></div>
          <span>Обработка изображения...</span>
        </div>

        <div v-if="resultImage" class="result-container">
          <img :src="resultImage" alt="Результат детекции" class="result-image">
        </div>

        <div v-if="detections.length > 0" class="detections-table">
          <h4 class="detections-title">Обнаружено объектов: {{ detections.length }}</h4>
          <table class="table">
            <thead>
              <tr>
                <th>#</th>
                <th>Класс</th>
                <th>Уверенность</th>
                <th>Координаты</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(det, index) in detections" :key="index">
                <td>{{ index + 1 }}</td>
                <td>
                  <span class="badge badge-info">{{ det.class }}</span>
                </td>
                <td>
                  <div class="confidence-bar">
                    <div
                      class="confidence-fill"
                      :style="{ width: (det.confidence * 100) + '%' }"
                    ></div>
                    <span class="confidence-text">{{ (det.confidence * 100).toFixed(1) }}%</span>
                  </div>
                </td>
                <td class="coords">
                  [{{ det.bbox.x1 }}, {{ det.bbox.y1 }}, {{ det.bbox.x2 }}, {{ det.bbox.y2 }}]
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import Icon from './Icon.vue'

const fileInput = ref(null)
const selectedFile = ref(null)
const isDragOver = ref(false)
const isProcessing = ref(false)
const resultImage = ref(null)
const detections = ref([])

function triggerFileInput() {
  fileInput.value?.click()
}

function handleDrop(e) {
  isDragOver.value = false
  const files = e.dataTransfer.files
  if (files.length > 0 && files[0].type.startsWith('image/')) {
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
  resultImage.value = null
  detections.value = []
  if (fileInput.value) {
    fileInput.value.value = ''
  }
}

function formatFileSize(bytes) {
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(2) + ' KB'
  return (bytes / 1024 / 1024).toFixed(2) + ' MB'
}

async function detectImage() {
  if (!selectedFile.value) return

  isProcessing.value = true
  resultImage.value = null
  detections.value = []

  const formData = new FormData()
  formData.append('file', selectedFile.value)

  try {
    const response = await fetch('/detect/image_with_visualization', {
      method: 'POST',
      body: formData
    })

    const result = await response.json()

    if (result.error) {
      alert('Ошибка: ' + result.error)
      isProcessing.value = false
      return
    }

    resultImage.value = `data:image/jpeg;base64,${result.image_base64}`

    // Получаем также обычные детекции для таблицы
    const formData2 = new FormData()
    formData2.append('file', selectedFile.value)

    const response2 = await fetch('/detect/image', {
      method: 'POST',
      body: formData2
    })

    const result2 = await response2.json()
    if (result2.detections) {
      detections.value = result2.detections
    }

  } catch (error) {
    alert('Ошибка обработки: ' + error.message)
  } finally {
    isProcessing.value = false
  }
}
</script>

<style scoped>
.image-detection {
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

.processing-indicator {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 40px;
  color: var(--color-text-secondary);
}

.spinner {
  border: 3px solid var(--color-bg-tertiary);
  border-top: 3px solid var(--color-accent);
  border-radius: 50%;
  width: 24px;
  height: 24px;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

.result-container {
  margin-bottom: 20px;
}

.result-image {
  max-width: 100%;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border);
}

.detections-table {
  margin-top: 20px;
}

.detections-title {
  font-size: 1rem;
  font-weight: 600;
  margin-bottom: 12px;
  color: var(--color-text-primary);
}

.table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.875rem;
}

.table th,
.table td {
  padding: 10px 12px;
  text-align: left;
  border-bottom: 1px solid var(--color-border);
}

.table th {
  background: var(--color-bg-tertiary);
  font-weight: 600;
  color: var(--color-text-primary);
}

.table tbody tr:hover {
  background: var(--color-bg-hover);
}

.confidence-bar {
  position: relative;
  height: 24px;
  background: var(--color-bg-primary);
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

.coords {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  font-size: 0.75rem;
  color: var(--color-text-secondary);
}
</style>
