<template>
  <div class="app">
    <header class="header">
      <div class="header-content">
        <div class="logo">
          <Icon name="target" :size="24" class="logo-icon" />
          <h1>Safety Vest Detection</h1>
        </div>

        <nav class="nav">
          <ul class="nav-list">
            <li
              v-for="tab in tabs"
              :key="tab.id"
              :class="['nav-item', { active: activeTab === tab.id }]"
              @click="activeTab = tab.id"
            >
              <Icon :name="tab.icon" :size="18" class="nav-icon" />
              <span class="nav-label">{{ tab.label }}</span>
            </li>
          </ul>
        </nav>

        <div class="header-status">
          <span :class="['status-dot', healthStatus ? 'online' : 'offline']"></span>
          <span class="status-text">{{ healthStatus ? 'Сервис онлайн' : 'Сервис офлайн' }}</span>
        </div>
      </div>
    </header>

    <main class="main-content">
      <component :is="currentComponent" />
    </main>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import Icon from './components/Icon.vue'
import ImageDetection from './components/ImageDetection.vue'
import VideoDetection from './components/VideoDetection.vue'
import LiveStream from './components/LiveStream.vue'
import ViolationsHistory from './components/ViolationsHistory.vue'
import ModelInfo from './components/ModelInfo.vue'

const activeTab = ref('image')

const tabs = [
  { id: 'image', label: 'Изображения', icon: 'image' },
  { id: 'video', label: 'Видео', icon: 'video' },
  { id: 'livestream', label: 'Потоковая детекция', icon: 'stream' },
  { id: 'violations', label: 'Нарушения', icon: 'alert-circle' },
  { id: 'model', label: 'О модели', icon: 'info' }
]

const currentComponent = computed(() => {
  const components = {
    image: ImageDetection,
    video: VideoDetection,
    livestream: LiveStream,
    violations: ViolationsHistory,
    model: ModelInfo
  }
  return components[activeTab.value]
})

const healthStatus = ref(false)
let healthInterval = null

async function checkHealth() {
  try {
    const response = await fetch('/health')
    const data = await response.json()
    healthStatus.value = data.status === 'ok' && data.model_loaded
  } catch (error) {
    healthStatus.value = false
  }
}

onMounted(() => {
  checkHealth()
  healthInterval = setInterval(checkHealth, 30000)
})

onUnmounted(() => {
  if (healthInterval) {
    clearInterval(healthInterval)
  }
})
</script>

<style>
:root {
  --color-bg-primary: #0d1117;
  --color-bg-secondary: #161b22;
  --color-bg-tertiary: #21262d;
  --color-bg-hover: #30363d;
  --color-bg-active: #388bfd26;
  --color-border: #30363d;
  --color-border-secondary: #21262d;
  --color-text-primary: #c9d1d9;
  --color-text-secondary: #8b949e;
  --color-text-tertiary: #6e7681;
  --color-accent: #58a6ff;
  --color-accent-hover: #79b8ff;
  --color-success: #3fb950;
  --color-success-bg: #23863626;
  --color-warning: #d29922;
  --color-warning-bg: #bb800926;
  --color-danger: #f85149;
  --color-danger-bg: #f8514926;
  --radius-sm: 6px;
  --radius-md: 8px;
  --radius-lg: 12px;
  --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.12), 0 1px 2px rgba(0, 0, 0, 0.08);
  --shadow-md: 0 3px 8px rgba(0, 0, 0, 0.15), 0 1px 3px rgba(0, 0, 0, 0.1);
  --shadow-lg: 0 8px 24px rgba(0, 0, 0, 0.2), 0 2px 8px rgba(0, 0, 0, 0.12);
}

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif;
  background: var(--color-bg-primary);
  color: var(--color-text-primary);
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

.app {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  position: relative;
}

/* Background grid pattern */
.app::before {
  content: '';
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background-image:
    linear-gradient(rgba(48, 54, 61, 0.3) 1px, transparent 1px),
    linear-gradient(90deg, rgba(48, 54, 61, 0.3) 1px, transparent 1px);
  background-size: 40px 40px;
  opacity: 0.7;
  pointer-events: none;
  z-index: 0;
}

.header {
  background: var(--color-bg-secondary);
  border-bottom: 1px solid var(--color-border);
  padding: 0 24px;
  position: sticky;
  top: 0;
  z-index: 100;
  box-shadow: var(--shadow-sm);
}

.header-content {
  max-width: 1400px;
  margin: 0 auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 24px;
  height: 64px;
}

.logo {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.logo-icon {
  color: var(--color-accent);
}

.logo h1 {
  font-size: 1.125rem;
  font-weight: 600;
  color: var(--color-text-primary);
  white-space: nowrap;
}

.nav {
  flex: 1;
  display: flex;
  justify-content: center;
}

.nav-list {
  list-style: none;
  display: flex;
  gap: 4px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  cursor: pointer;
  color: var(--color-text-secondary);
  font-size: 0.875rem;
  font-weight: 500;
  transition: all 0.15s ease;
  border-radius: var(--radius-md);
  white-space: nowrap;
}

.nav-item:hover {
  background: var(--color-bg-hover);
  color: var(--color-text-primary);
}

.nav-item.active {
  background: var(--color-bg-active);
  color: var(--color-accent);
}

.nav-icon {
  flex-shrink: 0;
}

.nav-label {
  flex: 1;
}

.header-status {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.8125rem;
  color: var(--color-text-secondary);
  flex-shrink: 0;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--color-text-tertiary);
}

.status-dot.online {
  background: var(--color-success);
  box-shadow: 0 0 8px var(--color-success);
}

.status-dot.offline {
  background: var(--color-danger);
}

.main-content {
  flex: 1;
  padding: 24px;
  max-width: 1400px;
  width: 100%;
  margin: 0 auto;
  position: relative;
  z-index: 1;
}

/* Scrollbar */
::-webkit-scrollbar {
  width: 10px;
  height: 10px;
}

::-webkit-scrollbar-track {
  background: var(--color-bg-primary);
}

::-webkit-scrollbar-thumb {
  background: var(--color-bg-tertiary);
  border-radius: 5px;
}

::-webkit-scrollbar-thumb:hover {
  background: var(--color-bg-hover);
}

/* Buttons */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px 16px;
  font-size: 0.875rem;
  font-weight: 500;
  line-height: 20px;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border);
  cursor: pointer;
  transition: all 0.15s ease;
  background: var(--color-bg-tertiary);
  color: var(--color-text-primary);
  box-shadow: var(--shadow-sm);
}

.btn:hover:not(:disabled) {
  background: var(--color-bg-hover);
  border-color: var(--color-text-tertiary);
  box-shadow: var(--shadow-md);
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-primary {
  background: var(--color-success);
  border-color: var(--color-success);
  color: #ffffff;
}

.btn-primary:hover:not(:disabled) {
  background: #2ea043;
  border-color: #2ea043;
}

.btn-accent {
  background: var(--color-accent);
  border-color: var(--color-accent);
  color: #ffffff;
}

.btn-accent:hover:not(:disabled) {
  background: var(--color-accent-hover);
  border-color: var(--color-accent-hover);
}

.btn-danger {
  background: var(--color-danger);
  border-color: var(--color-danger);
  color: #ffffff;
}

.btn-danger:hover:not(:disabled) {
  background: #da3633;
  border-color: #da3633;
}

/* Cards */
.card {
  background: var(--color-bg-secondary);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  padding: 20px;
  margin-bottom: 16px;
  box-shadow: var(--shadow-sm);
  transition: box-shadow 0.15s ease;
}

.card:hover {
  box-shadow: var(--shadow-md);
}

.card-title {
  font-size: 1rem;
  font-weight: 600;
  margin-bottom: 12px;
  color: var(--color-text-primary);
}

/* Inputs */
.input {
  width: 100%;
  padding: 8px 12px;
  font-size: 0.875rem;
  line-height: 20px;
  color: var(--color-text-primary);
  background: var(--color-bg-primary);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  outline: none;
  transition: all 0.15s ease;
  box-shadow: var(--shadow-sm);
}

.input:focus {
  border-color: var(--color-accent);
  box-shadow: 0 0 0 3px var(--color-bg-active), var(--shadow-md);
}

.input::placeholder {
  color: var(--color-text-tertiary);
}

/* Badges */
.badge {
  display: inline-block;
  padding: 2px 10px;
  font-size: 0.75rem;
  font-weight: 500;
  line-height: 18px;
  border-radius: 20px;
  border: 1px solid;
}

.badge-success {
  color: var(--color-success);
  background: var(--color-success-bg);
  border-color: #238636;
}

.badge-warning {
  color: var(--color-warning);
  background: var(--color-warning-bg);
  border-color: #9e6a03;
}

.badge-danger {
  color: var(--color-danger);
  background: var(--color-danger-bg);
  border-color: #da3633;
}

.badge-info {
  color: var(--color-accent);
  background: var(--color-bg-active);
  border-color: #1f6feb;
}

@media (max-width: 1024px) {
  .header-content {
    flex-wrap: wrap;
    height: auto;
    padding: 12px 0;
    gap: 12px;
  }

  .nav {
    order: 3;
    width: 100%;
  }

  .nav-list {
    overflow-x: auto;
    width: 100%;
    padding-bottom: 4px;
  }

  .main-content {
    padding: 16px;
  }
}

@media (max-width: 640px) {
  .logo h1 {
    font-size: 1rem;
  }

  .nav-label {
    display: none;
  }

  .nav-item {
    padding: 8px 12px;
  }
}
</style>
