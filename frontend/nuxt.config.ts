export default defineNuxtConfig({
  compatibilityDate: '2026-07-01',
  ssr: false,
  devtools: { enabled: false },
  nitro: { timing: false },
  css: ['~/assets/css/vice.css', '~/assets/css/cinematic.css', '~/assets/css/campaign.css'],
  runtimeConfig: {
    backendOrigin: 'http://127.0.0.1:8401',
    frontendOrigin: 'http://127.0.0.1:3000',
  },
  app: {
    pageTransition: { name: 'page', mode: 'out-in' },
    head: {
      title: 'TWENTY: Vice Edition',
      titleTemplate: '%s',
      meta: [
        { name: 'description', content: '20 Questions. One Secret. A neon-noir guessing game.' },
        { name: 'theme-color', content: '#100C20' },
        { name: 'referrer', content: 'no-referrer' },
      ],
      link: [{ rel: 'icon', href: '/art/favicon.svg', type: 'image/svg+xml' }],
    },
  },
})
