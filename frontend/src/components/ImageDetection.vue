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
          <div class="upload-icon-wrapper">
            <Icon name="upload" :size="32" class="upload-icon" />
          </div>
          <div class="upload-text">Перетащите изображение сюда</div>
          <div class="upload-hint">или кликните для выбора файла</div>
          <div class="upload-specs">JPEG, PNG до 10MB</div>
          <input
            ref="fileInput"
            type="file"
            accept="image/*"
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
              :disabled="isProcessing"
              @click="detectImage"
            >
              <Icon name="search" :size="16" /> Детектировать
            </button>
            <button class="btn" @click="clearSelection">
              Очистить
            </button>
          </div>
        </div>

        <div v-if="errorMessage" class="error-message">
          <Icon name="alert-circle" :size="16" />
          <span>{{ errorMessage }}</span>
        </div>
      </div>

      <!-- Results Section -->
      <div v-if="resultImage || isProcessing" class="card result-card">
        <h3 class="card-title">Результат анализа</h3>

        <div v-if="isProcessing" class="processing-indicator">
          <div class="spinner"></div>
          <span>Выполняется анализ...</span>
        </div>

        <div v-if="resultImage" class="result-display">
          <div class="image-wrapper">
            <img :src="resultImage" alt="Результат детекции" class="result-image">
          </div>

          <div v-if="detections.length > 0" class="detections-content">
            <h4 class="detections-header">
              Найдено объектов: <span class="count">{{ detections.length }}</span>
            </h4>
            
            <div class="detections-list">
              <div v-for="(det, index) in detections" :key="index" class="detection-item">
                <div class="det-info">
                  <span class="det-class">{{ det.class }}</span>
                  <span class="det-conf">{{ (det.confidence * 100).toFixed(1) }}% точность</span>
                </div>
                <div class="confidence-track">
                  <div
                    class="confidence-bar"
                    :style="{ width: (det.confidence * 100) + '%' }"
                  ></div>
                </div>
              </div>
            </div>
          </div>
          
          <div v-else-if="!isProcessing" class="no-detections">
            Объекты не обнаружены.
          </div>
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
const errorMessage = ref('')

const MAX_SIZE = 10 * 1024 * 1024 // 10MB
const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/jpg']

function validateFile(file) {
  errorMessage.value = ''
  
  if (!ALLOWED_TYPES.includes(file.type)) {
    errorMessage.value = 'Поддерживаются только изображения JPEG и PNG'
    return false
  }
  
  if (file.size > MAX_SIZE) {
    errorMessage.value = `Размер файла превышает 10MB (текущий: ${(file.size / 1024 / 1024).toFixed(1)}MB)`
    return false
  }
  
  return true
}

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
  resultImage.value = null
  detections.value = []
  errorMessage.value = ''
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
  max-width: 800px;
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

.processing-indicator {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
  padding: 60px;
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

.result-display {
  display: flex;
  flex-direction: column;
  gap: 32px;
}

.image-wrapper {
  background: var(--color-bg-tertiary);
  padding: 8px;
  border-radius: var(--radius-sm);
  line-height: 0;
}

.result-image {
  max-width: 100%;
  border-radius: 2px;
}

.detections-content {
  border-top: 1px solid var(--color-border);
  padding-top: 24px;
}

.detections-header {
  font-size: 1rem;
  margin-bottom: 20px;
  color: var(--color-text-secondary);
}

.detections-header .count {
  font-family: var(--font-sans);
  color: var(--color-text-primary);
  font-weight: 600;
}

.detections-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 20px;
}

.detection-item {
  padding: 16px;
  background: var(--color-bg-tertiary);
  border-radius: var(--radius-sm);
}

.det-info {
  display: flex;
  justify-content: space-between;
  margin-bottom: 10px;
}

.det-class {
  font-family: var(--font-serif);
  font-weight: 700;
  font-size: 0.9375rem;
}

.det-conf {
  font-size: 0.8125rem;
  color: var(--color-text-tertiary);
}

.confidence-track {
  height: 4px;
  background: var(--color-bg-active);
  border-radius: 2px;
  overflow: hidden;
}

.confidence-bar {
  height: 100%;
  background: var(--color-text-primary);
  transition: width 0.6s cubic-bezier(0.16, 1, 0.3, 1);
}

.no-detections {
  text-align: center;
  padding: 40px;
  color: var(--color-text-tertiary);
  font-style: italic;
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
}
</style>
