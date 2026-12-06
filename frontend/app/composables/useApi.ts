import type { Player, Stats } from '~/types/api'
import { ApiError, toApiError } from '~/utils/api-errors'

interface Options {
  method?: 'GET' | 'POST' | 'PATCH'
  body?: Record<string, unknown>
  query?: Record<string, number | string>
  public?: boolean
}

export function useApi() {
  const player = useState<Player | null>('vice:player', () => null)
  const csrf = useState<string | null>('vice:csrf', () => null)
  const known = useState('vice:session-known', () => false)
  const stats = useState<Stats | null>('vice:stats', () => null)
  const router = useRouter()
  const installed = useInstalled().status

  function clear() {
    player.value = null
    csrf.value = null
    stats.value = null
    known.value = true
  }

  async function raw<T>(path: string, options: Options = {}) {
    try {
      const res = await $fetch.raw<T>('/api' + path, {
        method: options.method ?? 'GET',
        body: options.body,
        query: options.query,
        credentials: 'same-origin',
        retry: 0,
        timeout: 32_000,
        headers: csrf.value && options.method && options.method !== 'GET' ? { 'X-CSRF-Token': csrf.value } : undefined,
      })
      const refreshed = res.headers.get('X-CSRF-Token')
      if (refreshed) csrf.value = refreshed
      return res._data as T
    } catch (error) {
      const response = (error as { response?: Response } | undefined)?.response
      if (installed.value && response?.status === 424 && response.headers.get('X-Twenty-Reconfigure') === '1') {
        installed.value.rejected = true
      }
      throw toApiError(error)
    }
  }

  async function refreshSession() {
    try {
      player.value = await raw<Player>('/auth/me')
      known.value = true
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) clear()
      else throw error
    }
    return player.value
  }

  async function request<T>(path: string, options: Options = {}): Promise<T> {
    const previousToken = csrf.value
    try {
      return await raw<T>(path, options)
    } catch (error) {
      if (!(error instanceof ApiError) || options.public) throw error
      if (error.status === 403 && options.method && options.method !== 'GET') {
        await refreshSession()
        if (player.value && csrf.value && csrf.value !== previousToken) return raw<T>(path, options)
      }
      if (error.status === 401 || !player.value) {
        clear()
        const next = router.currentRoute.value.path
        if (next !== '/login') await router.replace({ path: '/login', query: { expired: '1', next } })
      }
      throw error
    }
  }

  return { request, refreshSession, player, csrf, known, stats, clear }
}
