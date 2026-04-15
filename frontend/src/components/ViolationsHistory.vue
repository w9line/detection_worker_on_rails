<template>
  <div class="violations-history">
    <div class="header-section">
      <h2 class="page-title">Архив происшествий</h2>
      <div class="stats-overview">
        <span class="stat-bubble">
          {{ stats.total_incidents }} записей
        </span>
      </div>
    </div>

    <!-- Список инцидентов -->
    <div v-if="loading" class="loading-state">
      <div class="spinner"></div>
      <p>Синхронизация архива...</p>
    </div>

    <div v-else-if="incidents.length === 0" class="empty-state">
      <div class="empty-icon-wrapper">
        <Icon name="check-circle" :size="48" />
      </div>
      <h3>Нарушений не зафиксировано</h3>
      <p>В архиве пока нет записей о несоблюдении техники безопасности.</p>
    </div>

    <div v-else class="archive-container">
      <div class="incidents-grid">
        <div 
          v-for="incident in incidents" 
          :key="incident.id"
          class="incident-card"
          @click="selectIncident(incident)"
        >
          <div class="card-media">
            <img 
              v-if="incident.thumbnail_path"
              :src="`/api/incidents/${incident.id}/thumbnail`"
              alt="Thumbnail"
              class="thumbnail"
            />
            <div v-else class="no-thumbnail">
              <Icon name="video-off" :size="24" />
            </div>
            <div class="card-overlay">
              <div class="play-indicator">
                <Icon name="play" :size="20" />
              </div>
            </div>
          </div>
          
          <div class="card-content">
            <div class="incident-meta">
              <span class="incident-date">{{ formatTime(incident.timestamp) }}</span>
              <span class="person-tag">
                <Icon name="users" :size="12" />
                {{ incident.person_count }} чел.
              </span>
            </div>
            <h4 class="incident-title">Отсутствие спецзащиты</h4>
            <div class="card-footer">
              <span class="severity-badge">Нарушение</span>
              <button 
                class="delete-btn"
                @click.stop="deleteIncident(incident.id)"
                title="Удалить запись"
              >
                <Icon name="trash" :size="14" />
              </button>
            </div>
          </div>
        </div>
      </div>
      
      <!-- Пагинация -->
      <div v-if="hasMore" class="load-more-container">
        <button class="btn btn-secondary" @click="loadMore" :disabled="loadingMore">
          <Icon v-if="loadingMore" name="loader" :size="16" class="spinner" />
          {{ loadingMore ? 'Загрузка...' : 'Загрузить ещё' }}
        </button>
      </div>
    </div>

    <!-- Модальное окно с видео -->
    <div v-if="selectedIncident" class="modal-overlay" @click="closeModal">
      <div class="modal-container" @click.stop>
        <div class="modal-header">
          <div class="modal-title-group">
            <span class="modal-id">Инцидент #{{ selectedIncident.id }}</span>
            <h3>Детальный отчет</h3>
          </div>
          <button class="close-btn" @click="closeModal">
            <Icon name="x" :size="20" />
          </button>
        </div>
        
        <div class="modal-body">
          <div class="video-vault">
            <video 
              ref="videoPlayer"
              controls
              autoplay
              class="vault-video"
            >
            <source :src="videoUrl" type="video/mp4" />
            Видео не поддерживается
          </video>
        </div>
        
        <div class="report-details">
          <div class="report-section">
            <h5 class="section-label">Время</h5>
            <p class="section-value">{{ formatTime(selectedIncident.timestamp) }}</p>
          </div>
          <div class="report-section">
            <h5 class="section-label">Тип нарушения</h5>
            <p class="section-value danger-text">Отсутствует защитный жилет</p>
          </div>
          <div class="report-section">
            <h5 class="section-label">Объекты</h5>
            <p class="section-value">{{ selectedIncident.person_count }} человек(а)</p>
          </div>
          <div class="report-section">
            <h5 class="section-label">ID Записи</h5>
            <p class="section-value">#{{ selectedIncident.id }}</p>
          </div>
        </div>
      </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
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
  const params = new URLSearchParams(window.location.search)
  const incidentId = params.get('incident')
  
  if (incidentId) {
    const incident = incidents.value.find(inc => inc.id === parseInt(incidentId))
    if (incident) {
      selectIncident(incident)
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
  if (!confirm('Удалить эту запись?')) return
  
  try {
    const response = await fetch(`/api/incidents/${id}`, {
      method: 'DELETE'
    })
    
    if (response.ok) {
      incidents.value = incidents.value.filter(inc => inc.id !== id)
      stats.value.total_incidents--
    }
  } catch (error) {
    console.error('Ошибка удаления:', error)
  }
}

function formatTime(timestamp) {
  const date = new Date(timestamp)
  return date.toLocaleString('ru-RU', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  })
}

onMounted(() => {
  loadIncidents()
})
</script>

<style scoped>
.violations-history {
  animation: fadeIn 0.4s ease-out;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.header-section {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 60px;
  border-bottom: 1px solid var(--color-border);
  padding-bottom: 24px;
}

.page-title {
  font-size: 2.5rem;
  color: var(--color-text-primary);
}

.stat-bubble {
  font-size: 0.8125rem;
  font-weight: 700;
  color: var(--color-text-tertiary);
  text-transform: uppercase;
  letter-spacing: 0.1em;
}

.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 24px;
  padding: 100px 0;
  color: var(--color-text-tertiary);
}

.spinner {
  border: 2px solid var(--color-border);
  border-top: 2px solid var(--color-text-primary);
  border-radius: 50%;
  width: 40px;
  height: 40px;
  animation: spin 1s cubic-bezier(0.4, 0, 0.2, 1) infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 100px 24px;
  color: var(--color-text-tertiary);
}

.empty-icon-wrapper {
  margin-bottom: 32px;
  color: var(--color-success);
  opacity: 0.8;
}

.empty-state h3 {
  font-family: var(--font-serif);
  font-size: 1.5rem;
  color: var(--color-text-primary);
  margin-bottom: 12px;
}

.incidents-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 32px;
}

.incident-card {
  background: var(--glass-card);
  backdrop-filter: blur(var(--blur-amount));
  -webkit-backdrop-filter: blur(var(--blur-amount));
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  overflow: hidden;
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: var(--shadow-elegant);
}

.incident-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 20px 60px -15px rgba(26, 21, 18, 0.15);
}

.card-media {
  position: relative;
  height: 200px;
  background: var(--color-bg-tertiary);
  overflow: hidden;
}

.thumbnail {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.5s ease;
}

.incident-card:hover .thumbnail {
  transform: scale(1.05);
}

.no-thumbnail {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-text-tertiary);
}

.card-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(26, 21, 18, 0.4);
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0;
  transition: opacity 0.3s ease;
}

.incident-card:hover .card-overlay {
  opacity: 1;
}

.play-indicator {
  width: 48px;
  height: 48px;
  background: white;
  color: black;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  transform: translateY(10px);
  transition: transform 0.3s ease;
}

.incident-card:hover .play-indicator {
  transform: translateY(0);
}

.card-content {
  padding: 24px;
}

.incident-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  font-size: 0.75rem;
  color: var(--color-text-tertiary);
}

.person-tag {
  display: flex;
  align-items: center;
  gap: 6px;
  background: var(--color-bg-tertiary);
  padding: 2px 8px;
  border-radius: 4px;
}

.incident-title {
  font-family: var(--font-serif);
  font-size: 1.125rem;
  margin-bottom: 20px;
  color: var(--color-text-primary);
}

.card-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.severity-badge {
  font-size: 0.75rem;
  font-weight: 700;
  text-transform: uppercase;
  color: var(--color-danger);
  letter-spacing: 0.05em;
}

.delete-btn {
  background: none;
  border: none;
  color: var(--color-text-tertiary);
  cursor: pointer;
  padding: 8px;
  border-radius: 4px;
  transition: all 0.2s ease;
}

.delete-btn:hover {
  background: var(--color-danger-bg);
  color: var(--color-danger);
}

.load-more-container {
  margin-top: 60px;
  display: flex;
  justify-content: center;
}

/* Modal */
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(10, 10, 10, 0.4);
  backdrop-filter: blur(24px);
  -webkit-backdrop-filter: blur(24px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 40px 24px;
  animation: modalFade 0.3s ease-out;
}

@keyframes modalFade {
  from { opacity: 0; backdrop-filter: blur(0); }
  to { opacity: 1; backdrop-filter: blur(24px); }
}

.modal-container {
  background: var(--glass-bg);
  backdrop-filter: blur(32px);
  -webkit-backdrop-filter: blur(32px);
  border: 1px solid var(--glass-border);
  max-width: 1200px;
  width: 100%;
  border-radius: var(--radius-lg);
  overflow: hidden;
  box-shadow: 
    0 40px 100px rgba(0, 0, 0, 0.4),
    inset 0 1px 1px rgba(255, 255, 255, 0.2);
  display: flex;
  flex-direction: column;
  animation: modalSlide 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}

@keyframes modalSlide {
  from { transform: translateY(30px) scale(0.98); opacity: 0; }
  to { transform: translateY(0) scale(1); opacity: 1; }
}

.modal-header {
  padding: 32px;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  background: var(--color-bg-primary);
  border-bottom: 1px solid var(--color-border);
}

.modal-id {
  font-size: 0.8125rem;
  font-weight: 700;
  color: var(--color-text-tertiary);
  text-transform: uppercase;
  letter-spacing: 0.1em;
  margin-bottom: 8px;
  display: block;
}

.modal-header h3 {
  font-size: 1.5rem;
}

.close-btn {
  background: none;
  border: none;
  color: var(--color-text-secondary);
  cursor: pointer;
  padding: 8px;
}

.modal-body {
  padding: 0; /* Reset for video centering */
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 100%;
}

.video-vault {
  background: #000;
  width: 100%;
  max-height: 70vh;
  display: flex;
  justify-content: center;
  overflow: hidden;
}

.vault-video {
  max-width: 100%;
  max-height: 70vh;
  object-fit: contain;
}

.report-details {
  display: flex;
  width: 100%;
  padding: 40px;
  gap: 40px;
  background: var(--color-bg-primary);
  border-top: 1px solid var(--color-border);
  justify-content: center;
  flex-wrap: wrap;
}

.report-section {
  flex: 0 1 auto;
  text-align: center;
  min-width: 150px;
}

.section-label {
  font-size: 0.75rem;
  font-weight: 700;
  text-transform: uppercase;
  color: var(--color-text-tertiary);
  margin-bottom: 12px;
  letter-spacing: 0.1em;
}

.section-value {
  font-size: 1.125rem;
  font-weight: 500;
  color: var(--color-text-primary);
}

.danger-text {
  color: var(--color-danger);
  font-weight: 600;
}

@media (max-width: 900px) {
  .modal-body {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .header-section {
    flex-direction: column;
    gap: 16px;
  }
  
  .page-title {
    font-size: 2rem;
  }
}
</style>
