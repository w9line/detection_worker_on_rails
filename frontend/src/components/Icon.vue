<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
  >
    <!-- Target/Logo -->
    <template v-if="name === 'target'">
      <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2"/>
      <circle cx="12" cy="12" r="6" stroke="currentColor" stroke-width="2"/>
      <circle cx="12" cy="12" r="2" fill="currentColor"/>
    </template>

    <!-- Image -->
    <template v-else-if="name === 'image'">
      <rect x="3" y="3" width="18" height="18" rx="2" stroke="currentColor" stroke-width="2"/>
      <circle cx="8.5" cy="8.5" r="1.5" fill="currentColor"/>
      <path d="M21 15L16 10L5 21" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
    </template>

    <!-- Video -->
    <template v-else-if="name === 'video'">
      <rect x="2" y="4" width="15" height="16" rx="2" stroke="currentColor" stroke-width="2"/>
      <path d="M17 8L22 4V20L17 16" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
    </template>

    <!-- Live/Stream -->
    <template v-else-if="name === 'stream'">
      <rect x="2" y="3" width="20" height="14" rx="2" stroke="currentColor" stroke-width="2"/>
      <path d="M10 21H14" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M12 17V21" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <circle cx="12" cy="10" r="3" stroke="currentColor" stroke-width="2"/>
    </template>

    <!-- Info -->
    <template v-else-if="name === 'info'">
      <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2"/>
      <path d="M12 16V12" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M12 8H12.01" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
    </template>

    <!-- Upload -->
    <template v-else-if="name === 'upload'">
      <path d="M21 15V19C21 20.1 20.1 21 19 21H5C3.9 21 3 20.1 3 19V15" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M12 3V15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M7 8L12 3L17 8" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
    </template>

    <!-- Play -->
    <template v-else-if="name === 'play'">
      <polygon points="5,3 19,12 5,21" fill="currentColor"/>
    </template>

    <!-- Stop -->
    <template v-else-if="name === 'stop'">
      <rect x="4" y="4" width="16" height="16" rx="2" fill="currentColor"/>
    </template>

    <!-- Loading/Hourglass -->
    <template v-else-if="name === 'loading'">
      <path d="M5 12H2" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M22 12H19" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M12 2V5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M12 19V22" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <circle cx="12" cy="12" r="7" stroke="currentColor" stroke-width="2"/>
    </template>

    <!-- Search/Detect -->
    <template v-else-if="name === 'search'">
      <circle cx="11" cy="11" r="8" stroke="currentColor" stroke-width="2"/>
      <path d="M21 21L16.65 16.65" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
    </template>

    <!-- Close/X -->
    <template v-else-if="name === 'close'">
      <path d="M18 6L6 18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M6 6L18 18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
    </template>

    <!-- Check -->
    <template v-else-if="name === 'check'">
      <path d="M20 6L9 17L4 12" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
    </template>

    <!-- Camera -->
    <template v-else-if="name === 'camera'">
      <path d="M23 19C23 20.1 22.1 21 21 21H3C1.9 21 1 20.1 1 19V8C1 6.9 1.9 6 3 6H7L9 3H15L17 6H21C22.1 6 23 6.9 23 8V19Z" stroke="currentColor" stroke-width="2"/>
      <circle cx="12" cy="13" r="4" stroke="currentColor" stroke-width="2"/>
    </template>

    <!-- Rocket -->
    <template v-else-if="name === 'rocket'">
      <path d="M12 2C12 2 7 7 7 13C7 16 9 19 12 22C15 19 17 16 17 13C17 7 12 2 12 2Z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="12" cy="13" r="2" fill="currentColor"/>
    </template>

    <!-- Alert Circle -->
    <template v-else-if="name === 'alert-circle'">
      <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2"/>
      <path d="M12 8V12" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M12 16H12.01" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
    </template>

    <!-- Users -->
    <template v-else-if="name === 'users'">
      <path d="M17 21H3C3 18 5 16 8 16C11 16 13 18 13 21Z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="8" cy="11" r="4" stroke="currentColor" stroke-width="2"/>
      <path d="M21 21H17" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M18 8C18 10.2 19.8 12 22 12" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
    </template>

    <!-- Trash -->
    <template v-else-if="name === 'trash'">
      <path d="M3 6H21" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M8 6V4C8 3 9 2 10 2H14C15 2 16 3 16 4V6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M19 6L18 20C18 21 17 22 16 22H8C7 22 6 21 5 20L4 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
    </template>

    <!-- X (close) -->
    <template v-else-if="name === 'x'">
      <path d="M18 6L6 18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M6 6L18 18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
    </template>

    <!-- Loader (spinner) -->
    <template v-else-if="name === 'loader'">
      <path d="M12 2V6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M12 18V22" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M4.93 4.93L7.76 7.76" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M16.24 16.24L19.07 19.07" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M2 12H6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M18 12H22" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M4.93 19.07L7.76 16.24" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
      <path d="M16.24 7.76L19.07 4.93" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
    </template>

    <!-- Check Circle -->
    <template v-else-if="name === 'check-circle'">
      <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2"/>
      <path d="M8 12L11 15L16 9" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
    </template>

    <!-- Video Off -->
    <template v-else-if="name === 'video-off'">
      <rect x="2" y="4" width="15" height="16" rx="2" stroke="currentColor" stroke-width="2"/>
      <path d="M17 8L22 4V20L17 16" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M2 2L22 22" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
    </template>

    <!-- Default: show nothing -->
  </svg>
</template>

<script setup>
defineProps({
  name: {
    type: String,
    required: true
  },
  size: {
    type: Number,
    default: 20
  }
})
</script>
