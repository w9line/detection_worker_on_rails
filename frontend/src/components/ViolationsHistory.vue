<template>
  <div class="violations-history">
    <div class="header-section">
      <h2>История нарушений</h2>
      <div class="stats">
        <span class="stat-item">
          <Icon name="alert-circle" :size="16" />
          Всего: {{ stats.total_incidents }}
        </span>
      </div>
    </div>

    <!-- Список инцидентов -->
    <div v-if="loading" class="loading">
      <Icon name="loader" :size="32" class="spinner" />
      <p>Загрузка...</p>
    </div>

    <div v-else-if="incidents.length === 0" class="empty-state">
      <Icon name="check-circle" :size="64" />
      <h3>Нарушений не обнаружено</h3>
      <p>Отлично! Пока нет записей о нарушениях</p>
    </div>

    <div v-else class="incidents-list">
      <div 
        v-for="incident in incidents" 
        :key="incident.id"
        class="incident-card"
        @click="selectIncident(incident)"
      >
        <div class="incident-header">
          <div class="incident-time">
            {{ formatTime(incident.timestamp) }}
          </div>
          <div class="incident-badge">
            <span class="badge badge-danger">Без жилета</span>
            <span class="person-count">
              <Icon name="users" :size="14" />
              {{ incident.person_count }} чел.
            </span>
          </div>
        </div>
        
        <div class="incident-thumbnail">
          <img 
            v-if="incident.thumbnail_path"
            :src="`/api/incidents/${incident.id}/thumbnail`"
            alt="Thumbnail"
          />
          <div v-else class="no-thumbnail">
            <Icon name="video-off" :size="32" />
          </div>
        </div>
        
        <div class="incident-actions">
          <button class="btn btn-accent btn-sm">
            <Icon name="play" :size="14" />
            Смотреть видео
          </button>
          <button 
            class="btn btn-danger btn-sm"
            @click.stop="deleteIncident(incident.id)"
          >
            <Icon name="trash" :size="14" />
            Удалить
          </button>
        </div>
      </div>
      
      <!-- Пагинация -->
      <div v-if="hasMore" class="load-more">
        <button class="btn" @click="loadMore" :disabled="loadingMore">
          <Icon v-if="loadingMore" name="loader" :size="16" class="spinner" />
          {{ loadingMore ? 'Загрузка...' : 'Загрузить ещё' }}
        </button>
      </div>
    </div>

    <!-- Модальное окно с видео -->
    <div v-if="selectedIncident" class="modal" @click="closeModal">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>Инцидент #{{ selectedIncident.id }}</h3>
          <button class="btn-close" @click="closeModal">
            <Icon name="x" :size="20" />
          </button>
        </div>
        
        <div class="modal-body">
          <div class="video-player">
            <video 
              ref="videoPlayer"
              controls
              autoplay
              class="video-element"
            >
              <source :src="videoUrl" type="video/mp4" />
              Видео не поддерживается вашим браузером
            </video>
          </div>
          
          <div class="incident-details">
            <div class="detail-row">
              <span class="detail-label">Время:</span>
              <span class="detail-value">{{ formatTime(selectedIncident.timestamp) }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Тип нарушения:</span>
              <span class="detail-value">
                <span class="badge badge-danger">Отсутствует защитный жилет</span>
              </span>
            </div>
            <div class="detail-row">
              <span class="detail-label">Количество людей:</span>
              <span class="detail-value">{{ selectedIncident.person_count }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import Icon from './Icon.vue'

const incidents = ref([])
const loading = ref(true)
const loadingMore = ref(false)
const stats = ref({ total_incidents: 0 })
const selectedIncident = ref(null)
const videoPlayer = ref(null)
const limit = ref(20)
const offset = ref(0)
const hasMore = ref(false)

let videoUrl = ''

async function loadIncidents() {
  try {
    const response = await fetch(`/api/incidents?limit=${limit.value}&offset=${offset.value}`)
    const data = await response.json()

    if (offset.value === 0) {
      incidents.value = data.incidents
    } else {
      incidents.value = [...incidents.value, ...data.incidents]
    }

    hasMore.value = data.total > offset.value + data.incidents.length
    stats.value = { total_incidents: data.total }
    
    // Проверяем нужно ли открыть конкретный инцидент
    checkAutoOpenIncident()
  } catch (error) {
    console.error('Ошибка загрузки инцидентов:', error)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

async function loadMore() {
  loadingMore.value = true
  offset.value += limit.value
  await loadIncidents()
}

function selectIncident(incident) {
  selectedIncident.value = incident
  videoUrl = `/api/incidents/${incident.id}/video?t=${Date.now()}`
}

function checkAutoOpenIncident() {
  // Проверяем URL параметр incident=X
  const params = new URLSearchParams(window.location.search)
  const incidentId = params.get('incident')
  
  if (incidentId) {
    const incident = incidents.value.find(inc => inc.id === parseInt(incidentId))
    if (incident) {
      selectIncident(incident)
      // Очищаем параметр из URL
      window.history.replaceState({}, '', window.location.pathname + '?tab=violations')
    }
  }
}

function closeModal() {
  if (videoPlayer.value) {
    videoPlayer.value.pause()
  }
  selectedIncident.value = null
  videoUrl = ''
}

async function deleteIncident(id) {
  if (!confirm('Удалить этот инцидент? Видео будет удалено навсегда.')) {
    return
  }
  
  try {
    const response = await fetch(`/api/incidents/${id}`, {
      method: 'DELETE'
    })
    
    if (response.ok) {
      incidents.value = incidents.value.filter(inc => inc.id !== id)
      stats.value.total_incidents--
    }
  } catch (error) {
    console.error('Ошибка удаления инцидента:', error)
    alert('Не удалось удалить инцидент')
  }
}

function formatTime(timestamp) {
  const date = new Date(timestamp)
  return date.toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

onMounted(() => {
  loadIncidents()
})
</script>

<style scoped>
.violations-history {
  max-width: 1200px;
  margin: 0 auto;
}

.header-section {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--color-border);
}

.header-section h2 {
  font-size: 1.5rem;
  font-weight: 600;
  color: var(--color-text-primary);
}

.stats {
  display: flex;
  gap: 16px;
}

.stat-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.875rem;
  color: var(--color-text-secondary);
}

.loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 64px 24px;
  color: var(--color-text-secondary);
}

.spinner {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 64px 24px;
  text-align: center;
  color: var(--color-text-secondary);
}

.empty-state svg {
  color: var(--color-success);
  margin-bottom: 16px;
}

.empty-state h3 {
  font-size: 1.25rem;
  font-weight: 600;
  color: var(--color-text-primary);
  margin-bottom: 8px;
}

.incidents-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 16px;
}

.incident-card {
  background: var(--color-bg-secondary);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  padding: 16px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.incident-card:hover {
  border-color: var(--color-accent);
  box-shadow: var(--shadow-md);
  transform: translateY(-2px);
}

.incident-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.incident-time {
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--color-text-primary);
}

.incident-badge {
  display: flex;
  gap: 8px;
  align-items: center;
}

.person-count {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 0.75rem;
  color: var(--color-text-secondary);
}

.incident-thumbnail {
  width: 100%;
  height: 200px;
  border-radius: var(--radius-md);
  overflow: hidden;
  background: var(--color-bg-tertiary);
  margin-bottom: 12px;
}

.incident-thumbnail img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.no-thumbnail {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-text-tertiary);
}

.incident-actions {
  display: flex;
  gap: 8px;
}

.btn-sm {
  padding: 6px 12px;
  font-size: 0.8125rem;
}

.load-more {
  grid-column: 1 / -1;
  display: flex;
  justify-content: center;
  padding: 24px 0;
}

/* Модальное окно */
.modal {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.85);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 24px;
}

.modal-content {
  background: var(--color-bg-secondary);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  max-width: 900px;
  width: 100%;
  max-height: 90vh;
  overflow: auto;
  box-shadow: var(--shadow-lg);
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid var(--color-border);
}

.modal-header h3 {
  font-size: 1.125rem;
  font-weight: 600;
}

.btn-close {
  background: none;
  border: none;
  color: var(--color-text-secondary);
  cursor: pointer;
  padding: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--radius-md);
  transition: all 0.15s ease;
}

.btn-close:hover {
  background: var(--color-bg-hover);
  color: var(--color-text-primary);
}

.modal-body {
  padding: 20px;
}

.video-player {
  width: 100%;
  background: #000;
  border-radius: var(--radius-md);
  overflow: hidden;
  margin-bottom: 20px;
}

.video-element {
  width: 100%;
  max-height: 500px;
  display: block;
}

.incident-details {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.detail-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 0;
  border-bottom: 1px solid var(--color-border-secondary);
}

.detail-label {
  font-size: 0.875rem;
  color: var(--color-text-secondary);
  font-weight: 500;
}

.detail-value {
  font-size: 0.875rem;
  color: var(--color-text-primary);
}

@media (max-width: 768px) {
  .incidents-list {
    grid-template-columns: 1fr;
  }
  
  .header-section {
    flex-direction: column;
    align-items: flex-start;
    gap: 12px;
  }
  
  .modal-content {
    max-height: 95vh;
  }
}
</style>
