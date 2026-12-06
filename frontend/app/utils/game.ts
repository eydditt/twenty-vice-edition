import type { Game, Line } from '../types/api'

const answers = new Set(['yes', 'no', 'sometimes', 'unclear'])
const guessReports = new Set(['Congratulations! You have got it right!', "Nope, that's not it. Try harder."])

export function historyKind(lines: Line[], index: number): string {
  const line = lines[index]
  if (!line) return 'system'
  const next = lines[index + 1]
  const previous = lines[index - 1]
  if (line.who === 'you') {
    if (next && guessReports.has(next.text)) return 'guess'
    if (line.text === 'hint' && next?.who === 'host' && !answers.has(next.text)) return 'request'
    return 'question'
  }
  if (line.text.startsWith('Out of questions. It was ')) return 'system'
  if (answers.has(line.text)) return line.text
  if (previous?.who === 'you' && previous.text === 'hint' && !guessReports.has(line.text)) return 'hint'
  return 'system'
}

export function newerGame(current: Game | null, candidate: Game): Game {
  if (!current || current.id !== candidate.id) return candidate
  if (candidate.moves_used < current.moves_used) return current
  if (candidate.moves_used > current.moves_used) return candidate
  if (current.status !== 'playing' && candidate.status === 'playing') return current
  return Date.parse(candidate.updated_at) >= Date.parse(current.updated_at) ? candidate : current
}

export function safeReturnPath(value: unknown): string {
  if (typeof value !== 'string') return '/menu'
  return /^\/(?:menu|history|leaderboard|profile|how-to-play|campaign(?:\/progress)?|game\/[a-f0-9-]{36})$/i.test(value) ? value : '/menu'
}

export function gameDate(value: string): string {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}
