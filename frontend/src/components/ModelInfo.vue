<template>
  <div class="model-info">
    <h2 class="page-title">О модели</h2>

    <div class="grid">
      <!-- Health Status -->
      <div class="card">
        <h3 class="card-title">Статус сервиса</h3>

        <div class="health-status">
          <div class="status-indicator">
            <span :class="['status-dot', healthStatus ? 'online' : 'offline']"></span>
            <span class="status-label">{{ healthStatus ? 'Сервис работает' : 'Сервис недоступен' }}</span>
          </div>

          <div class="health-details">
            <div class="detail-item">
              <span class="detail-label">Статус:</span>
              <span class="detail-value">{{ healthData.status || '—' }}</span>
            </div>
            <div class="detail-item">
              <span class="detail-label">Модель загружена:</span>
              <span class="detail-value">
                <Icon v-if="healthData.model_loaded" name="check" :size="16" class="success-icon" />
                <Icon v-else name="close" :size="16" class="danger-icon" />
                {{ healthData.model_loaded ? 'Да' : 'Нет' }}
              </span>
            </div>
          </div>
        </div>
      </div>

      <!-- Model Classes -->
      <div class="card">
        <h3 class="card-title">Классы модели</h3>

        <div v-if="classes.length === 0" class="loading-classes">
          <div class="spinner"></div>
          <span>Загрузка информации о классах...</span>
        </div>

        <div v-else class="classes-grid">
          <div
            v-for="(className, classId) in classes"
            :key="classId"
            class="class-card"
          >
            <div class="class-id">{{ classId }}</div>
            <div class="class-name">{{ className }}</div>
          </div>
        </div>
      </div>

      <!-- API Endpoints -->
      <div class="card">
        <h3 class="card-title">API Endpoints</h3>

        <div class="endpoints-list">
          <div class="endpoint-item">
            <div class="endpoint-method get">GET</div>
            <div class="endpoint-info">
              <div class="endpoint-path">/health</div>
              <div class="endpoint-desc">Проверка работоспособности сервиса</div>
            </div>
          </div>

          <div class="endpoint-item">
            <div class="endpoint-method get">GET</div>
            <div class="endpoint-info">
              <div class="endpoint-path">/classes</div>
              <div class="endpoint-desc">Получение списка классов модели</div>
            </div>
          </div>

          <div class="endpoint-item">
            <div class="endpoint-method post">POST</div>
            <div class="endpoint-info">
              <div class="endpoint-path">/detect/image</div>
              <div class="endpoint-desc">Детекция объектов на изображении</div>
            </div>
          </div>

          <div class="endpoint-item">
            <div class="endpoint-method post">POST</div>
            <div class="endpoint-info">
              <div class="endpoint-path">/detect/image_with_visualization</div>
              <div class="endpoint-desc">Детекция с визуализацией (base64 изображение)</div>
            </div>
          </div>

          <div class="endpoint-item">
            <div class="endpoint-method post">POST</div>
            <div class="endpoint-info">
              <div class="endpoint-path">/detect/video</div>
              <div class="endpoint-desc">Загрузка видео для обработки (возвращает task_id)</div>
            </div>
          </div>

          <div class="endpoint-item">
            <div class="endpoint-method ws">WS</div>
            <div class="endpoint-info">
              <div class="endpoint-path">/ws/detect/stream</div>
              <div class="endpoint-desc">Потоковая детекция в реальном времени (камера)</div>
            </div>
          </div>

          <div class="endpoint-item">
            <div class="endpoint-method ws">WS</div>
            <div class="endpoint-info">
              <div class="endpoint-path">/ws/detect/video/{task_id}</div>
              <div class="endpoint-desc">Потоковая детекция загруженного видео</div>
            </div>
          </div>
        </div>
      </div>

      <!-- About -->
      <div class="card">
        <h3 class="card-title">О проекте</h3>

        <div class="about-content">
          <p>
            <strong>Safety Vest Detection</strong> — система детекции людей в защитных жилетах
            с использованием нейросетевой модели YOLO.
          </p>

          <h4>Возможности:</h4>
          <ul class="features-list">
            <li>
              <Icon name="image" :size="16" class="feature-icon" />
              Обработка изображений (JPEG, PNG)
            </li>
            <li>
              <Icon name="video" :size="16" class="feature-icon" />
              Обработка видеофайлов (MP4, AVI, MOV)
            </li>
            <li>
              <Icon name="stream" :size="16" class="feature-icon" />
              Потоковая детекция с веб-камеры в реальном времени
            </li>
            <li>
              <Icon name="search" :size="16" class="feature-icon" />
              Визуализация результатов с bounding boxes
            </li>
            <li>
              <Icon name="stream" :size="16" class="feature-icon" />
              WebSocket для потоковой передачи
            </li>
          </ul>

          <h4>Технологии:</h4>
          <div class="tech-stack">
            <span class="tech-badge">YOLO</span>
            <span class="tech-badge">FastAPI</span>
            <span class="tech-badge">Vue.js</span>
            <span class="tech-badge">WebSocket</span>
            <span class="tech-badge">OpenCV</span>
            <span class="tech-badge">Ultralytics</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import Icon from './Icon.vue'

const healthStatus = ref(false)
const healthData = ref({})
const classes = ref({})

async function fetchHealth() {
  try {
    const response = await fetch('/health')
    const data = await response.json()
    healthData.value = data
    healthStatus.value = data.status === 'ok' && data.model_loaded === true
  } catch (error) {
    console.error('Ошибка получения health:', error)
    healthStatus.value = false
  }
}

async function fetchClasses() {
  try {
    const response = await fetch('/classes')
    const data = await response.json()
    classes.value = data.classes || {}
  } catch (error) {
    console.error('Ошибка получения классов:', error)
  }
}

onMounted(() => {
  fetchHealth()
  fetchClasses()
})
</script>

<style scoped>
.model-info {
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

.health-status {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.status-indicator {
  display: flex;
  align-items: center;
  gap: 12px;
}

.status-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
}

.status-dot.online {
  background: var(--color-success);
  box-shadow: 0 0 12px var(--color-success);
}

.status-dot.offline {
  background: var(--color-danger);
}

.status-label {
  font-size: 1rem;
  font-weight: 600;
  color: var(--color-text-primary);
}

.health-details {
  background: var(--color-bg-primary);
  padding: 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border);
}

.detail-item {
  display: flex;
  justify-content: space-between;
  padding: 8px 0;
  border-bottom: 1px solid var(--color-border);
}

.detail-item:last-child {
  border-bottom: none;
}

.detail-label {
  color: var(--color-text-secondary);
  font-size: 0.875rem;
}

.detail-value {
  font-weight: 600;
  color: var(--color-text-primary);
  font-size: 0.875rem;
}

.loading-classes {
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

.classes-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 12px;
}

.class-card {
  background: var(--color-bg-primary);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  padding: 16px;
  text-align: center;
}

.class-id {
  font-size: 0.75rem;
  color: var(--color-text-tertiary);
  margin-bottom: 8px;
}

.class-name {
  font-size: 1rem;
  font-weight: 600;
  color: var(--color-accent);
  text-transform: capitalize;
}

.endpoints-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.endpoint-item {
  display: flex;
  gap: 12px;
  padding: 12px;
  background: var(--color-bg-primary);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.endpoint-method {
  padding: 4px 10px;
  border-radius: 4px;
  font-size: 0.75rem;
  font-weight: 700;
  height: fit-content;
  min-width: 40px;
  text-align: center;
}

.endpoint-method.get {
  background: var(--color-success-bg);
  color: var(--color-success);
  border: 1px solid #238636;
}

.endpoint-method.post {
  background: var(--color-bg-active);
  color: var(--color-accent);
  border: 1px solid #1f6feb;
}

.endpoint-method.ws {
  background: var(--color-warning-bg);
  color: var(--color-warning);
  border: 1px solid #9e6a03;
}

.endpoint-path {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--color-text-primary);
  margin-bottom: 4px;
}

.endpoint-desc {
  font-size: 0.8125rem;
  color: var(--color-text-secondary);
}

.about-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.about-content p {
  color: var(--color-text-primary);
  line-height: 1.6;
}

.about-content h4 {
  font-size: 1rem;
  font-weight: 600;
  color: var(--color-text-primary);
  margin-top: 8px;
}

.features-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.features-list li {
  color: var(--color-text-primary);
  font-size: 0.875rem;
  display: flex;
  align-items: center;
  gap: 10px;
}

.feature-icon {
  color: var(--color-accent);
  flex-shrink: 0;
}

.success-icon {
  color: var(--color-success);
}

.danger-icon {
  color: var(--color-danger);
}

.tech-stack {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.tech-badge {
  padding: 4px 12px;
  background: var(--color-bg-primary);
  border: 1px solid var(--color-border);
  border-radius: 20px;
  font-size: 0.8125rem;
  font-weight: 500;
  color: var(--color-text-secondary);
}
</style>
