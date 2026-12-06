import type { Game, Mode, Page } from '~/types/api'
import { ApiError } from '~/utils/api-errors'

export function useGameLaunch() {
  const { request } = useApi()

  async function start(mode: Mode) {
    return request<Game>('/games', { method: 'POST', body: { mode } })
  }

  async function unfinished() {
    try {
      const latest = await request<Game>('/games/latest')
      if (latest.status === 'playing' && !latest.campaign) return latest
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null
      throw error
    }
    for (let offset = 0; ; offset += 50) {
      const page = await request<Page<Game>>('/games/history', { query: { limit: 50, offset } })
      const saved = page.items.find(game => game.status === 'playing' && !game.campaign)
      if (saved || !page.has_more) return saved ?? null
    }
  }

  return { start, unfinished }
}
