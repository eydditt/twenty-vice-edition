import type { Player, Stats } from '~/types/api'

export function useSession() {
  const api = useApi()

  async function ensure() {
    return api.known.value ? api.player.value : api.refreshSession()
  }

  async function login(email: string, password: string) {
    const player = await api.request<Player>('/auth/login', { method: 'POST', body: { email, password }, public: true })
    api.player.value = player
    api.known.value = true
    api.stats.value = null
  }

  async function logout() {
    await api.request('/auth/logout', { method: 'POST' })
    api.clear()
    await navigateTo('/login')
  }

  async function refreshStats() {
    const stats = await api.request<Stats>('/profile/stats')
    api.stats.value = stats
    return stats
  }

  return { ...api, ensure, login, logout, refreshStats }
}
