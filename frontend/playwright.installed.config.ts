
import { defineConfig, devices } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('..', import.meta.url))
const chrome = 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const python = process.env.VICE_GAME_PYTHON ?? 'python'
const origin = 'http://127.0.0.1:18449'
process.env.VICE_SETUP_FIXTURE ??= randomUUID().replaceAll('-', '') + 'fixturetest'

export default defineConfig({
  testDir: 'tests/installed',
  workers: 1,
  retries: 0,
  reporter: 'list',
  outputDir: 'test-results/installed',
  use: {
    ...devices['Desktop Chrome'],
    baseURL: origin,
    launchOptions: { executablePath: existsSync(chrome) ? chrome : undefined },
  },
  webServer: {
    command: '"' + python + '" -B frontend/tests/installed/backend.py',
    cwd: root,
    url: origin + '/api/health/db',
    reuseExistingServer: false,
    timeout: 60_000,
  },
})
