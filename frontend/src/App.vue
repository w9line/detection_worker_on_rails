<template>
  <div class="app">
    <div class="glass-canvas"></div>


    <header class="header">
      <div class="header-content">


        <nav class="nav">
          <ul class="nav-list">
            <li
              v-for="tab in tabs"
              :key="tab.id"
              :class="['nav-item', { active: activeTab === tab.id }]"
              @click="activeTab = tab.id"
            >
              <span class="nav-label">{{ tab.label }}</span>
            </li>
          </ul>
        </nav>

      </div>
    </header>

    <button class="theme-toggle" @click="toggleTheme" :title="theme === 'light' ? 'Включить темную тему' : 'Включить светлую тему'">
      <div class="theme-toggle-inner">
        <!-- Custom Sun SVG -->
        <svg v-if="theme === 'light'" class="theme-icon sun-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="4"></circle>
          <path d="M12 2v2"></path>
          <path d="M12 20v2"></path>
          <path d="m4.93 4.93 1.41 1.41"></path>
          <path d="m17.66 17.66 1.41 1.41"></path>
          <path d="M2 12h2"></path>
          <path d="M20 12h2"></path>
          <path d="m6.34 17.66-1.41 1.41"></path>
          <path d="m19.07 4.93-1.41 1.41"></path>
        </svg>
        <!-- Custom Moon SVG -->
        <svg v-else class="theme-icon moon-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"></path>
        </svg>
      </div>
    </button>

    <main class="main-content">
      <div class="content-container">
        <component :is="currentComponent" />
      </div>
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

const activeTab = ref('image')

const tabs = [
  { id: 'image', label: 'Изображения', icon: 'image' },
  { id: 'video', label: 'Видео', icon: 'video' },
  { id: 'livestream', label: 'Мониторинг', icon: 'stream' },
  { id: 'violations', label: 'Архив', icon: 'alert-circle' }
]

const currentComponent = computed(() => {
  const components = {
    image: ImageDetection,
    video: VideoDetection,
    livestream: LiveStream,
    violations: ViolationsHistory
  }
  return components[activeTab.value]
})

const healthStatus = ref(false)
let healthInterval = null

const theme = ref('light')

function toggleTheme() {
  theme.value = theme.value === 'light' ? 'dark' : 'light'
  document.documentElement.setAttribute('data-theme', theme.value)
  localStorage.setItem('sv-theme', theme.value)
}

function initTheme() {
  const savedTheme = localStorage.getItem('sv-theme')
  if (savedTheme) {
    theme.value = savedTheme
  } else if (window.matchMedia('(prefers-color-scheme: dark)').matches) {
    theme.value = 'dark'
  }
  document.documentElement.setAttribute('data-theme', theme.value)
}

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
  initTheme()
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
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Libre+Baskerville:wght@400;700&display=swap');

:root {
  /* Light Theme (Warm Paper) */
  --color-bg-primary: #fbf8f1;
  --color-bg-secondary: #ffffff;
  --color-bg-tertiary: #f3f0e8;
  --color-bg-hover: #ece9e0;
  --color-bg-active: #e5e0d8;
  --color-border: #e2ddd4;
  --color-border-secondary: #f0ede4;
  --color-text-primary: #1a1512;
  --color-text-secondary: #6b5d54;
  --color-text-tertiary: #8c7e74;
  --color-accent: #d97757;
  --color-accent-hover: #c46648;
  --color-success: #4a7c59;
  --color-success-bg: #4a7c5915;
  --color-warning: #c29545;
  --color-warning-bg: #c2954515;
  --color-danger: #a44a3f;
  --color-danger-bg: #a44a3f15;
  --radius-sm: 8px;
  --radius-md: 12px;
  --radius-lg: 16px;
  --radius-full: 99px;
  --shadow-sm: 0 1px 2px rgba(26, 21, 18, 0.05);
  --shadow-md: 0 4px 12px rgba(26, 21, 18, 0.08);
  --shadow-lg: 0 12px 32px rgba(26, 21, 18, 0.12);
  --shadow-elegant: 0 8px 32px 0 rgba(31, 38, 135, 0.15);
  
  --glass-bg: rgba(251, 248, 241, 0.4);
  --glass-card: rgba(255, 255, 255, 0.35);
  --glass-border: rgba(255, 255, 255, 0.18);
  --blur-amount: 14px;
  
  --font-serif: 'Libre Baskerville', serif;
  --font-sans: 'Inter', -apple-system, sans-serif;
  
  --mesh-opacity: 1;
}

[data-theme='dark'] {
  /* Dark Theme (Premium Slate) */
  --color-bg-primary: #121214;
  --color-bg-secondary: #1a1a1c;
  --color-bg-tertiary: #222224;
  --color-bg-hover: #2a2a2c;
  --color-bg-active: #323234;
  --color-border: #2d2d30;
  --color-border-secondary: #252528;
  --color-text-primary: #e0e0e0;
  --color-text-secondary: #a0a0a5;
  --color-text-tertiary: #71717a;
  --color-accent: #d97757;
  --color-accent-hover: #ef8a6a;
  --color-success: #5ebc7a;
  --color-success-bg: rgba(94, 188, 122, 0.12);
  --color-warning: #f1c40f;
  --color-warning-bg: rgba(241, 196, 15, 0.12);
  --color-danger: #e74c3c;
  --color-danger-bg: rgba(231, 76, 60, 0.12);
  
  --glass-bg: rgba(20, 20, 22, 0.7);
  --glass-card: rgba(255, 255, 255, 0.1);
  --glass-border: rgba(255, 255, 255, 0.05);
  
  --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.5);
  --shadow-md: 0 6px 16px rgba(0, 0, 0, 0.4);
  --shadow-lg: 0 16px 48px rgba(0, 0, 0, 0.5);
  --shadow-elegant: 0 10px 40px 0 rgba(0, 0, 0, 0.45);
  
  --mesh-opacity: 0.5;
}

* {
  margin: 0;
  padding: 0;
  }

body {
  font-family: var(--font-sans);
  background-color: var(--color-bg-primary);
  background-image: 
    radial-gradient(at 0% 0%, var(--bg-grad-1) 0, transparent 50%), 
    radial-gradient(at 50% 0%, var(--bg-grad-2) 0, transparent 50%), 
    radial-gradient(at 100% 0%, var(--bg-grad-3) 0, transparent 50%), 
    radial-gradient(at 0% 50%, var(--bg-grad-1) 0, transparent 50%), 
    radial-gradient(at 50% 50%, var(--bg-grad-2) 0, transparent 50%), 
    radial-gradient(at 100% 50%, var(--bg-grad-3) 0, transparent 50%), 
    radial-gradient(at 0% 100%, var(--bg-grad-1) 0, transparent 50%), 
    radial-gradient(at 50% 100%, var(--bg-grad-2) 0, transparent 50%), 
    radial-gradient(at 100% 100%, var(--bg-grad-3) 0, transparent 50%);
  --bg-grad-1: hsla(25, 100%, 96%, 1);
  --bg-grad-2: hsla(225, 39%, 95%, 1);
  --bg-grad-3: hsla(339, 49%, 95%, 1);
  background-attachment: fixed;
  color: var(--color-text-primary);
  line-height: 1.6;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  min-height: 100vh;
}

[data-theme='dark'] body {
  --bg-grad-1: hsla(250, 20%, 15%, 1);
  --bg-grad-2: hsla(280, 20%, 10%, 1);
  --bg-grad-3: hsla(220, 30%, 15%, 1);
}

[data-theme='dark'] .glass-canvas {
  background: rgba(0, 0, 0, 0.4);
}

h1, h2, h3, h4 {
  font-family: var(--font-serif);
  font-weight: 700;
  color: var(--color-text-primary);
}

.app {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  position: relative;
}

.glass-canvas {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: -1;
  background: rgba(255, 255, 255, 0.2);
  backdrop-filter: blur(40px);
  -webkit-backdrop-filter: blur(40px);
  pointer-events: none;
}

.glass-canvas::after {
  content: "";
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  opacity: 0.03;
  pointer-events: none;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noiseFilter'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.65' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noiseFilter)'/%3E%3C/svg%3E");
}

.header {
  background: var(--glass-bg);
  backdrop-filter: blur(var(--blur-amount));
  -webkit-backdrop-filter: blur(var(--blur-amount));
  border: 1px solid var(--glass-border);
  position: sticky;
  top: 24px;
  z-index: 100;
  max-width: fit-content;
  margin: 0 auto;
  border-radius: var(--radius-full);
  box-shadow: 
    0 4px 20px rgba(26, 21, 18, 0.1),
    inset 0 1px 0 rgba(255, 255, 255, 0.4);
}

.header-content {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 56px;
  position: relative;
  width: 100%;
}

.theme-toggle {
  position: fixed;
  bottom: 40px;
  left: 40px;
  background: var(--glass-card);
  border: 1px solid var(--glass-border);
  color: var(--color-text-primary);
  width: 52px;
  height: 52px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.5s cubic-bezier(0.34, 1.56, 0.64, 1);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  z-index: 1000;
  box-shadow: var(--shadow-lg);
  overflow: hidden;
}

.theme-toggle-inner {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  transition: transform 0.6s cubic-bezier(0.34, 1.56, 0.64, 1);
}

.theme-icon {
  transition: all 0.5s cubic-bezier(0.34, 1.56, 0.64, 1);
}

.theme-toggle:hover {
  background: var(--color-bg-hover);
  transform: scale(1.1);
  box-shadow: 0 12px 24px rgba(0, 0, 0, 0.15);
}

.theme-toggle:active {
  transform: scale(0.9);
}

/* Animation trigger on theme change */
[data-theme='dark'] .theme-toggle-inner {
  transform: rotate(360deg);
}

[data-theme='dark'] .theme-icon {
  color: #f1c40f;
  filter: drop-shadow(0 0 8px rgba(241, 196, 15, 0.5));
}

[data-theme='light'] .theme-icon {
  color: #d97757;
  filter: drop-shadow(0 0 8px rgba(217, 119, 87, 0.3));
}

.logo {
  position: absolute;
  left: 0;
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
  transition: opacity 0.2s ease;
}

.logo:hover {
  opacity: 0.8;
}

.logo-icon {
  color: var(--color-accent);
}

.logo h1 {
  font-size: 1.25rem;
  letter-spacing: -0.02em;
}

.nav-list {
  list-style: none;
  display: flex;
  gap: 32px;
  background: rgba(26, 21, 18, 0.03);
  padding: 6px;
  border-radius: var(--radius-full);
  border: 1px solid var(--color-border);
}

.nav-item {
  cursor: pointer;
  color: var(--color-text-secondary);
  font-size: 0.875rem;
  font-weight: 600;
  transition: all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1);
  position: relative;
  padding: 10px 24px;
  border-radius: var(--radius-full);
}

.nav-item:hover {
  color: var(--color-text-primary);
  background: rgba(255, 255, 255, 0.5);
}

.nav-item.active {
  color: var(--color-text-primary);
  background: var(--glass-card);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  box-shadow: 
    0 4px 12px -2px rgba(26, 21, 18, 0.1),
    inset 0 1px 0 rgba(255, 255, 255, 0.5),
    inset 0 -1px 0 rgba(26, 21, 18, 0.05);
  border: 1px solid var(--glass-border);
}

.nav-item:active {
  transform: scale(0.96);
}



.main-content {
  flex: 1;
  padding: 60px 24px;
  max-width: 1200px;
  width: 100%;
  margin: 0 auto;
}



/* Cards (Base styles for components) */
.card {
  background: var(--glass-card);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-md);
  padding: 32px;
  margin-bottom: 24px;
  box-shadow: var(--shadow-elegant);
  transition: transform 0.3s cubic-bezier(0.34, 1.56, 0.64, 1), box-shadow 0.3s ease;
  position: relative;
  overflow: hidden;
}

.card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 100%;
  background: linear-gradient(135deg, rgba(255,255,255,0.2) 0%, rgba(255,255,255,0) 50%);
  pointer-events: none;
  border-radius: inherit;
  z-index: -1;
}

.card-title {
  font-size: 1.25rem;
  margin-bottom: 20px;
  color: var(--color-text-primary);
  position: relative;
}

/* Buttons */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 12px 28px;
  font-size: 0.875rem;
  font-weight: 600;
  border-radius: var(--radius-full);
  border: 1px solid rgba(255, 255, 255, 0.3);
  cursor: pointer;
  transition: all 0.4s cubic-bezier(0.34, 1.56, 0.64, 1);
  background: rgba(255, 255, 255, 0.2);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  color: var(--color-text-primary);
  font-family: var(--font-sans);
  box-shadow: 
    0 2px 8px -2px rgba(26, 21, 18, 0.05),
    inset 0 0 0 1px rgba(255, 255, 255, 0.3);
  position: relative;
  overflow: hidden;
}

.btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.4);
  border-color: rgba(255, 255, 255, 0.5);
  transform: scale(1.05) translateY(-2px);
  box-shadow: 
    0 12px 24px -10px rgba(26, 21, 18, 0.1),
    inset 0 0 0 1px rgba(255, 255, 255, 0.4);
}

.btn:active:not(:disabled) {
  transform: scale(0.98) translateY(0);
}

.btn-primary {
  background: rgba(26, 21, 18, 0.8);
  color: #ffffff;
  border-color: rgba(26, 21, 18, 0.1);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
}

.btn-primary:hover:not(:disabled) {
  background: rgba(26, 21, 18, 0.9);
  border-color: rgba(26, 21, 18, 1);
  color: #ffffff;
}

.btn-accent {
  background: var(--color-accent);
  border-color: var(--color-accent);
  color: white;
}

.btn-accent:hover:not(:disabled) {
  background: var(--color-accent-hover);
  border-color: var(--color-accent-hover);
}

/* Scrollbar */
::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

::-webkit-scrollbar-track {
  background: var(--color-bg-primary);
}

::-webkit-scrollbar-thumb {
  background: var(--color-border);
  border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
  background: var(--color-text-tertiary);
}

@media (max-width: 1024px) {
  .header {
    padding: 0 24px;
  }
}

@media (max-width: 768px) {
  .header-content {
    flex-direction: column;
    height: auto;
    padding: 20px 0;
    gap: 20px;
  }
  
  .nav-list {
    gap: 20px;
  }
  
  .main-content {
    padding: 40px 16px;
  }
}
</style>
