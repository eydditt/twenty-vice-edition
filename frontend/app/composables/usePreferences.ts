import { defaults, readPreferences } from '~/utils/preferences'

export function usePreferences() {
  const settings = useState('vice:preferences', () => ({ ...defaults }))
  const systemReduced = useState('vice:system-motion', () => false)
  const reduced = computed(() => settings.value.reduced || systemReduced.value)
  return { settings, reduced, systemReduced, restore: () => { settings.value = { ...defaults } } }
}

export function mountPreferences() {
  const { settings, systemReduced } = usePreferences()
  const query = matchMedia('(prefers-reduced-motion: reduce)')
  const syncMotion = () => { systemReduced.value = query.matches }
  const local = useInstalled().status
  if (local.value) settings.value = readPreferences(local.value.preferences)
  else {
    try { settings.value = readPreferences(JSON.parse(localStorage.getItem('vice:preferences') ?? 'null')) } catch {}
  }
  let timer: ReturnType<typeof setTimeout> | undefined
  const stop = watch(settings, value => {
    if (local.value) {
      local.value.preferences = { ...value }
      clearTimeout(timer)
      timer = setTimeout(() => {
        void $fetch('/api/preferences', { method: 'POST', body: readPreferences(value), retry: 0, timeout: 4000 }).catch(() => {})
      }, 180)
      return
    }
    try { localStorage.setItem('vice:preferences', JSON.stringify(value)) } catch {}
  }, { deep: true })
  syncMotion()
  query.addEventListener('change', syncMotion)
  return () => {
    stop()
    query.removeEventListener('change', syncMotion)
  }
}
