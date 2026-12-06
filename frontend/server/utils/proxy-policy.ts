const paths: Record<string, readonly string[]> = {
  GET: ['/auth/me', '/campaign', '/games/latest', '/games/history', '/leaderboard', '/profile/stats', '/health', '/health/db'],
  POST: ['/auth/register', '/auth/login', '/auth/logout', '/auth/forgot-password', '/auth/reset-password', '/campaign/mission', '/games', '/profile/change-password'],
  PATCH: ['/profile/username'],
}
const game = /^\/games\/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i
const action = /^(.+)\/(ask|guess|hint)$/

export function allowedEndpoint(path: string, method: string): boolean {
  if (paths[method]?.includes(path)) return true
  if (method === 'GET') return game.test(path)
  const move = method === 'POST' && path.match(action)
  return Boolean(move && game.test(move[1] ?? ''))
}
