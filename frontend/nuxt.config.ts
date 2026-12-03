import tailwindcss from '@tailwindcss/vite'

export default defineNuxtConfig({
  compatibilityDate: '2026-10-18',
  devtools: { enabled: true },
  pages: true,

  // Frontend her zaman 3005'te açılsın (backend CORS ayarı da buna göre)
  devServer: { port: 3005 },

  css: ['~/assets/css/main.css', 'leaflet/dist/leaflet.css', '~/assets/css/kisi-b.css'],

  app: {
    head: {
      title: 'VoyageAI',
      link: [
        { rel: 'preconnect', href: 'https://fonts.googleapis.com' },
        { rel: 'preconnect', href: 'https://fonts.gstatic.com', crossorigin: '' },
        {
          rel: 'stylesheet',
          href: 'https://fonts.googleapis.com/css2?family=Nunito+Sans:opsz,wght@6..12,400;6..12,600;6..12,700;6..12,800&display=swap'
        }
      ]
    }
  },

  vite: {
    plugins: [tailwindcss()]
  },

  runtimeConfig: {
    fastapiUrl: process.env.FASTAPI_URL || 'http://127.0.0.1:8000'
  }
})
