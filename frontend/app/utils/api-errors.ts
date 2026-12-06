export type AuthField = 'email' | 'username' | 'password' | 'new_password' | 'current_password'
export const AI_HOST_REQUIREMENTS = 'AI Host requires a working API key, available OpenAI credits, and an internet connection. Practice Mode works offline.'
const authFields = new Set<string>(['email', 'username', 'password', 'new_password', 'current_password'])

export class ApiError extends Error {
  readonly status: number
  readonly fields: ReadonlyArray<readonly ['body', AuthField]>
  constructor(status: number, message: string, fields: ReadonlyArray<readonly ['body', AuthField]> = []) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

const messages: Record<number, string> = {
  0: 'Connection interrupted. Check your connection and try again.',
  400: 'Check your details and try again.',
  401: 'Please sign in to continue.',
  403: 'This action could not be verified. Refresh and try again.',
  404: 'That record could not be found.',
  409: 'This action conflicts with the current state.',
  422: 'Check the highlighted requirements and try again.',
  424: AI_HOST_REQUIREMENTS,
  429: 'Too many requests. Wait a moment before trying again.',
  502: 'The game service is temporarily unavailable.',
  503: 'The game service is temporarily unavailable.',
}

export function friendlyError(error: unknown, overrides?: Record<number, string>): string {
  if (error instanceof ApiError) return overrides?.[error.status] ?? error.message
  return 'Something went wrong. Try again.'
}

export function toApiError(error: unknown): ApiError {
  const failure = error as { statusCode?: number; response?: { status?: number }; data?: { detail?: unknown; fields?: unknown } } | undefined
  const status = failure?.response?.status ?? failure?.statusCode ?? 0
  const detail = failure?.data?.detail
  const safeDetail = [400, 409, 422].includes(status) && typeof detail === 'string'
    && /^(Type between |Game Over|You have already|A hint unlocks|Submission ID|Email or username|Username is unavailable|Current password|Reset token)/.test(detail)
  const fields: Array<['body', AuthField]> = []
  if (status === 422 && Array.isArray(failure?.data?.fields)) {
    for (const path of failure.data.fields) {
      if (Array.isArray(path) && path.length === 2 && path[0] === 'body' && authFields.has(path[1])) {
        fields.push(['body', path[1]])
      }
    }
  }
  return new ApiError(status, safeDetail ? detail as string : (messages[status] ?? 'The game service could not complete this request.'), fields)
}
