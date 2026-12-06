<script setup lang="ts">
import { Gamepad2, Menu, UserRound, X } from 'lucide-vue-next'
const { player, ensure } = useSession()
const route = useRoute()
const installed = useInstalled().status
const expanded = ref(false)
const year = new Date().getFullYear()
const { reduced, settings } = usePreferences()
const sound = useSound()
let cleanup: (() => void) | undefined
watch(() => route.path, () => { expanded.value = false })
watch(() => installed.value?.rejected, (rejected) => {
  if (rejected && route.path !== '/setup') {
    void navigateTo({ path: '/setup', query: { next: route.path } })
  }
}, { immediate: true, flush: 'post' })
onMounted(() => {
  const unmountPreferences = mountPreferences()
  const unmountSound = sound.mount()
  cleanup = () => { unmountPreferences(); unmountSound() }
  void ensure().catch(() => {})
})
onBeforeUnmount(() => cleanup?.())
</script>

<template>
  <div class="site" :class="{ 'site--landing': route.path === '/', 'site--world': route.path === '/campaign', 'site--mission': route.path.startsWith('/game/'), 'reduce-motion': reduced, 'static-environment': !settings.animate }">
    <a class="skip-link" href="#main-content">Skip to main content</a>
    <header class="topbar">
      <div class="topbar-inner">
        <NuxtLink to="/" class="home-link" aria-label="TWENTY: Vice Edition home"><BrandMark /></NuxtLink>
        <button class="icon-button nav-toggle" type="button" :aria-expanded="expanded" aria-controls="primary-nav" :aria-label="expanded ? 'Close navigation' : 'Open navigation'" @click="expanded = !expanded">
          <X v-if="expanded" :size="24" /><Menu v-else :size="24" />
        </button>
        <nav id="primary-nav" class="topnav" :class="{ 'topnav--open': expanded }" aria-label="Main navigation">
          <NuxtLink v-if="player" to="/menu">Game menu</NuxtLink>
          <NuxtLink to="/how-to-play">How to play</NuxtLink>
          <NuxtLink v-if="player" to="/leaderboard">Leaderboard</NuxtLink>
          <NuxtLink to="/settings">Settings</NuxtLink>
          <NuxtLink v-if="player" to="/profile" class="top-action"><UserRound :size="16" /> {{ player.username }}</NuxtLink>
          <template v-else>
            <NuxtLink to="/login">Sign in</NuxtLink>
            <NuxtLink to="/register" class="top-action"><Gamepad2 :size="17" /> Join the city</NuxtLink>
          </template>
        </nav>
      </div>
    </header>
    <main id="main-content" class="site-main" tabindex="-1">
      <StatusPanel v-if="installed?.rejected && route.path !== '/setup'" message="OpenAI rejected the AI Host settings. Update them to resume live answers." error>
        <NuxtLink to="/setup" class="text-link">Open local setup</NuxtLink>
      </StatusPanel>
      <slot />
    </main>
    <footer class="site-footer"><span>TWENTY · VICE EDITION</span><span>© {{ year }} · Twenty Questions project</span></footer>
  </div>
</template>
