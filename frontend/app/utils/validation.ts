export const usernamePattern = /^[A-Za-z0-9_][A-Za-z0-9_-]{2,29}$/
export const usernameHelp = 'Use 3–30 letters, numbers, underscores or hyphens. Start with a letter, number or underscore.'

export function passwordIssue(password: string, confirmation: string): string {
  const length = [...password].length
  if (length < 12 || length > 128) return 'Use between 12 and 128 characters for the password.'
  if (password !== confirmation) return 'The passwords do not match.'
  return ''
}

export function recoveryToken(hash: string): string {
  const token = new URLSearchParams(hash.replace(/^#/, '')).get('token') ?? ''
  return /^[A-Za-z0-9_-]{43}$/.test(token) ? token : ''
}
