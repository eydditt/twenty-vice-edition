
interface InstalledStatus {
  ready: boolean
  mail: boolean
  ai_configured: boolean
  rejected: boolean
  preferences: unknown
}

export function useInstalled() {
  const status = useState<InstalledStatus | null>('vice:installed', () => null)
  const checked = useState('vice:installed-checked', () => false)
  const token = useState('vice:setup-token', () => '')
  const aiAvailable = computed(() => !status.value || (status.value.ai_configured && !status.value.rejected))

  async function refresh() {
    try {
      status.value = await $fetch<InstalledStatus>('/api/setup/status', { retry: 0, timeout: 4000 })
    } catch {
      status.value = null
    } finally {
      checked.value = true
    }
  }

  function capture() {
    if (location.hash.startsWith('#setup=')) {
      const candidate = location.hash.slice(7)
      if (/^[A-Za-z0-9_-]{43}$/.test(candidate)) {
        token.value = candidate
        try { sessionStorage.setItem('vice:setup-token', candidate) } catch {}
      }
      history.replaceState(history.state, '', location.pathname + location.search)
    } else if (!token.value) {
      try { token.value = sessionStorage.getItem('vice:setup-token') ?? '' } catch {}
    }
  }

  async function request<T>(action: string, body: Record<string, unknown>) {
    return await $fetch<T>('/api/setup/' + action, {
      method: 'POST', body, headers: { 'X-Setup-Token': token.value }, retry: 0, timeout: 30_000,
    })
  }

  return { status, checked, token, aiAvailable, refresh, capture, request }
}
