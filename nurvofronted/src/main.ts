import './assets/main.css'
import 'primeicons/primeicons.css'

// Self-hosted Inter font (replaces the Google Fonts CDN — AppScan #2)
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import '@fontsource/inter/700.css'
import '@fontsource/inter/800.css'

import { createApp } from 'vue'
import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Aura from '@primeuix/themes/aura'
import { definePreset } from '@primeuix/themes'

import App from './App.vue'
import router from './router'
import { useAuthStore } from './stores/authStore'

const NurvoPreset = definePreset(Aura, {
  semantic: {
    primary: {
      50: '{blue.50}',
      100: '{blue.100}',
      200: '{blue.200}',
      300: '{blue.300}',
      400: '{blue.400}',
      500: '{blue.500}',
      600: '{blue.600}',
      700: '{blue.700}',
      800: '{blue.800}',
      900: '{blue.900}',
      950: '{blue.950}',
    },
  },
})

const app = createApp(App)

app.use(createPinia())
app.use(router)
app.use(PrimeVue, {
  theme: {
    preset: NurvoPreset,
    options: {
      prefix: 'p',
      darkModeSelector: false,
      cssLayer: false,
    },
  },
})

// Restore login state from localStorage before first render.
// Load-bearing for the router's role guard: mounting before init() resolves would
// leave authStore.user null on the first navigation, bouncing admins to home on
// every hard refresh. Do not "optimize" this into a fire-and-forget call.
const authStore = useAuthStore()
authStore.init().then(() => app.mount('#app'))
