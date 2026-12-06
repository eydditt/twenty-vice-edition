import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

export default function cleanup() {
  const root = fileURLToPath(new URL('../../..', import.meta.url))
  const script = 'frontend/tests/e2e/backend.py'
  const python = process.env.VICE_GAME_PYTHON
  const run = python
    ? spawnSync(python, ['-s', '-B', script, '--cleanup'], { cwd: root, timeout: 20_000 })
    : spawnSync('conda run -n game python -s -B ' + script + ' --cleanup', { cwd: root, shell: true, timeout: 20_000 })
  if (run.status !== 0) throw new Error('The dedicated browser-test fixtures could not be cleaned up.')
}
