import { defineConfig, devices } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { existsSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('..', import.meta.url))
const frontend = fileURLToPath(new URL('.', import.meta.url))
const id = process.env.VICE_E2E_ID ?? randomUUID().replaceAll('-', '').slice(0, 12)
const capture = process.env.VICE_E2E_CAPTURE ?? join(tmpdir(), 'twenty-vice-' + id + '.txt')
process.env.VICE_E2E_ID = id
process.env.VICE_E2E_CAPTURE = capture
const python = process.env.VICE_GAME_PYTHON
const useSQLite = process.env.VICE_E2E_SQLITE === '1'
const portShift = Number(process.env.VICE_E2E_PORT_SHIFT ?? 0)
if (!Number.isInteger(portShift) || portShift < 0 || portShift > 100) throw new Error('Invalid browser-test port shift.')
const frontPort = String((useSQLite ? 3003 : 3001) + portShift)
const backPort = String((useSQLite ? 18403 : 18401) + portShift)
const origin = 'http://127.0.0.1:' + frontPort
const backend = 'http://127.0.0.1:' + backPort
const chrome = 'C:/Program Files/Google/Chrome/Application/chrome.exe'

export default defineConfig({
  testDir: 'tests/e2e',
  globalTeardown: './tests/e2e/cleanup.ts',
  workers: 1,
  timeout: 120_000,
  reporter: 'list',
  outputDir: 'test-results/' + (useSQLite ? 'sqlite' : 'postgres') + (portShift ? '-' + portShift : ''),
  use: {
    ...devices['Desktop Chrome'],
    baseURL: origin,
    viewport: { width: 1440, height: 900 },
    launchOptions: { executablePath: existsSync(chrome) ? chrome : undefined },
  },
  webServer: [
    {
      command: (python ? '"' + python + '"' : 'conda run --no-capture-output -n game python') + ' -s -B frontend/tests/e2e/backend.py',
      cwd: root,
      url: backend + '/health/db',
      timeout: 90_000,
      env: { VICE_E2E_ID: id, VICE_E2E_CAPTURE: capture, VICE_E2E_SQLITE: process.env.VICE_E2E_SQLITE ?? '0', VICE_E2E_BACK_PORT: backPort },
      reuseExistingServer: false,
    },
    {
      command: 'node .output/server/index.mjs',
      cwd: frontend,
      url: origin,
      timeout: 90_000,
      env: { NUXT_BACKEND_ORIGIN: backend, NUXT_FRONTEND_ORIGIN: origin, NITRO_HOST: '127.0.0.1', NITRO_PORT: frontPort },
      reuseExistingServer: false,
    },
  ],
})
