import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { writeFile } from 'node:fs/promises'
import { levels } from '../../app/utils/world/levels.ts'
import { canTalk, walkable } from '../../app/utils/world/movement.ts'
import type { Vec, WorldLevel } from '../../app/utils/world/types.ts'

const run = process.env.VICE_E2E_ID!
const password = 'Synthetic district test password'
const slice = process.env.VICE_E2E_SLICE === '1'
const canvas = process.env.VICE_E2E_SQLITE === '1' && !slice
const walkButton = (page: Page) => page.getByRole('button', { name: 'Talk', exact: true })
const radarMarker = '#district-radar path'
const world = (page: Page) => page.locator('.world-view')

async function shot(page: Page, info: TestInfo, name: string) {
  await page.screenshot({ path: info.outputPath(name + '.png'), animations: 'disabled' })
}
async function register(page: Page, tag: string) {
  const email = 'e2e-' + run + '-' + tag + '@example.com'
  await page.goto('/register')
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Username', { exact: true }).fill('agent_' + tag + '_' + run)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByLabel('Confirm password').fill(password)
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByText('Account created. Sign in to start playing.')).toBeVisible()
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/menu$/)
}
async function position(page: Page): Promise<Vec> {
  const value = await page.locator(radarMarker).getAttribute('transform')
  const found = value?.match(/translate\(([^ ]+) ([^)]+)\)/)
  if (!found) throw new Error('The radar position is unavailable.')
  return { x: Number(found[1]), z: Number(found[2]) }
}
function routeTo(level: WorldLevel, start: Vec) {
  const size = .85
  const offsets = [[0,-1],[1,0],[0,1],[-1,0]] as const
  const point = (x: number, z: number) => ({ x: start.x + x * size, z: start.z + z * size })
  const nodes = [{ x: 0, z: 0, previous: -1, axis: '' }]
  const seen = new Set(['0,0'])
  let found = -1
  for (let i = 0; i < nodes.length; i++) {
    const current = nodes[i]!
    const here = point(current.x, current.z)
    const distance = Math.hypot(here.x - level.informant.x, here.z - level.informant.z)
    if (distance >= 1.15 && distance < 2.17) { found = i; break }
    for (const [dx, dz] of offsets) {
      const x = current.x + dx
      const z = current.z + dz
      const key = x + ',' + z
      if (seen.has(key)) continue
      const target = point(x, z)
      const clear = [0, .25, .5, .75, 1].every(ratio => [-.33, 0, .33].every(margin =>
        walkable(level, here.x + dx * size * ratio + dz * margin, here.z + dz * size * ratio + dx * margin)))
      if (!clear) continue
      seen.add(key)
      nodes.push({ x, z, previous: i, axis: dx ? 'x' : 'z' })
    }
  }
  if (found < 0) throw new Error('No walkable route through ' + level.id)
  const path: Array<{ goal: Vec; axis: string }> = []
  for (let i = found; nodes[i]!.previous >= 0; i = nodes[i]!.previous) {
    const node = nodes[i]!
    if (path[0]?.axis !== node.axis) path.unshift({ goal: point(node.x, node.z), axis: node.axis })
  }
  return path
}
async function walk(page: Page, level: WorldLevel, useArrows = false) {
  await world(page).focus()
  for (const leg of routeTo(level, await position(page))) {
    const current = await position(page)
    const axis = leg.axis as keyof Vec
    const delta = leg.goal[axis] - current[axis]
    if (Math.abs(delta) < .27) continue
    const key = axis === 'x' ? delta > 0 ? (useArrows ? 'ArrowRight' : 'd') : (useArrows ? 'ArrowLeft' : 'a')
      : delta > 0 ? (useArrows ? 'ArrowDown' : 's') : (useArrows ? 'ArrowUp' : 'w')
    await page.keyboard.down(key)
    try {
      await page.waitForFunction(({ index, target, sign }) => {
        const value = document.querySelector('#district-radar path')?.getAttribute('transform')?.match(/translate\(([^ ]+) ([^)]+)\)/)
        return Boolean(value && sign * (Number(value[index]) - target) >= -.22)
      }, { index: axis === 'x' ? 1 : 2, target: leg.goal[axis], sign: Math.sign(delta) }, { timeout: 15_000 })
    } finally { await page.keyboard.up(key) }
  }
  await expect(walkButton(page)).toBeEnabled()
  expect(canTalk(level, await position(page))).toBe(true)
}
async function openTalk(page: Page) {
  await world(page).focus()
  await page.keyboard.press('x')
  await expect(page.getByLabel('Question or guess')).toBeVisible()
}
async function action(page: Page, kind: 'Ask' | 'Guess', text: string, remaining: number) {
  await page.getByLabel('Question or guess').fill(text)
  await page.getByRole('button', { name: kind, exact: true }).click()
  await expect(page.getByRole('progressbar', { name: 'Moves remaining' })).toHaveAttribute('aria-valuenow', String(remaining))
}

test('Ocean Drive vertical slice with movement, resume, loss and victory', async ({ page }, info) => {
  test.setTimeout(180_000)
  if (canvas) await page.addInitScript(() => {
    localStorage.setItem('vice:preferences', JSON.stringify({ quality: 'Low' }))
  })
  await register(page, 'slice')
  await shot(page, info, 'main-menu')
  await page.getByRole('link', { name: 'District Progress' }).click()
  await expect(page.getByRole('heading', { name: 'Vice City Campaign' })).toBeVisible()
  await expect(page.locator('.district-card')).toHaveCount(10)
  await shot(page, info, 'district-progress')
  await page.goto('/campaign?mode=practice')
  const level = levels['ocean-drive']!
  await expect(world(page)).toHaveAttribute('data-renderer', canvas ? 'canvas' : '3d')
  await expect(walkButton(page)).toBeDisabled()
  await world(page).focus()
  await page.keyboard.press('x')
  await expect(page.getByLabel('Question or guess')).not.toBeVisible()
  await page.keyboard.press('f')
  await expect.poll(() => page.evaluate(() => Boolean(document.fullscreenElement))).toBe(true)
  await page.getByRole('button', { name: 'Exit fullscreen' }).click()
  await expect.poll(() => page.evaluate(() => Boolean(document.fullscreenElement))).toBe(false)
  await world(page).focus()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog', { name: 'Exploration paused' })).toBeVisible()
  await page.getByRole('button', { name: 'Resume', exact: true }).click()
  await walk(page, level)
  await shot(page, info, 'ocean-drive-talk')
  await openTalk(page)
  await action(page, 'Ask', 'Is it an animal?', 19)
  await page.getByLabel('Question or guess').focus()
  await page.keyboard.press('z')
  await expect(page.getByLabel('Question or guess')).toBeVisible()
  await page.getByRole('button', { name: /Leave conversation/ }).focus()
  await page.keyboard.press('z')
  await expect(page.getByLabel('Question or guess')).not.toBeVisible()
  await openTalk(page)
  await expect(page.getByRole('progressbar', { name: 'Moves remaining' })).toHaveAttribute('aria-valuenow', '19')
  await expect(page.getByText('Informant · Yes')).toBeVisible()
  await shot(page, info, 'active-conversation')
  for (let left = 18; left >= 0; left--) await action(page, 'Guess', 'Pikachu', left)
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByText('MISSION FAILED')).toBeVisible()
  await shot(page, info, 'defeat')
  await dialog.getByRole('button', { name: 'Return to District' }).click()
  await expect(walkButton(page)).toBeDisabled()
  if (slice) {
    await page.getByRole('button', { name: 'Pause exploration' }).click()
    await page.getByRole('link', { name: 'Audio and graphics' }).click()
    await page.getByLabel('Graphics quality').selectOption('Low')
    await page.goto('/campaign?mode=practice')
    await expect(world(page)).toHaveAttribute('data-renderer', 'canvas')
    await shot(page, info, 'canvas-ocean-drive')
  }
  await walk(page, level, true)
  await openTalk(page)
  await expect(page.getByRole('progressbar', { name: 'Moves remaining' })).toHaveAttribute('aria-valuenow', '20')
  await action(page, 'Guess', 'Elephant', 19)
  await expect(dialog.getByText('MISSION PASSED')).toBeVisible()
  await shot(page, info, 'victory')
  await expect.poll(async () => (await page.request.get('/api/campaign')).json().then(r => r.current_level)).toBe(2)
})

async function stopAtBoundary(page: Page, level: WorldLevel) {
  const start = await position(page)
  const directions = [{ key: 'w', x: 0, z: -1 }, { key: 's', x: 0, z: 1 },
    { key: 'a', x: -1, z: 0 }, { key: 'd', x: 1, z: 0 }]
  const options = directions.map(direction => {
    let distance = 0
    while (walkable(level, start.x + direction.x * (distance + .05), start.z + direction.z * (distance + .05))) distance += .05
    return { ...direction, distance }
  }).filter(direction => direction.distance > .2).sort((a, b) => a.distance - b.distance)
  const target = options[0]!
  await world(page).focus()
  await page.keyboard.down(target.key)
  try {
    await page.waitForFunction(({ origin, limit, index }) => {
      const value = document.querySelector('#district-radar path')?.getAttribute('transform')?.match(/translate\(([^ ]+) ([^)]+)\)/)
      return Boolean(value && Math.abs(Number(value[index]) - origin) >= limit)
    }, { origin: target.x ? start.x : start.z, limit: target.distance - .17, index: target.x ? 1 : 2 }, { timeout: 12_000 })
    await page.waitForTimeout(260)
    const reached = await position(page)
    await page.waitForTimeout(220)
    const blocked = await position(page)
    expect(Math.hypot(blocked.x - reached.x, blocked.z - reached.z)).toBeLessThan(.08)
    expect(walkable(level, blocked.x, blocked.z)).toBe(true)
  } finally { await page.keyboard.up(target.key) }
  await page.getByRole('button', { name: 'Return to spawn' }).click()
}

test('complete every district through the browser and preserve campaign authority', async ({ page }, info) => {
  test.skip(slice, 'Ocean Drive gate only')
  test.setTimeout(430_000)
  if (canvas) {
    await page.addInitScript(() => {
      const context = HTMLCanvasElement.prototype.getContext
      Object.defineProperty(HTMLCanvasElement.prototype, 'getContext', {
        value(type: string, ...options: unknown[]) {
          return type === 'webgl2' ? null : Reflect.apply(context, this, [type, ...options])
        },
      })
    })
  }
  await register(page, 'full')
  await page.getByRole('link', { name: 'Start Campaign' }).click()
  for (let index = 0; index < 10; index++) {
    const state = await (await page.request.get('/api/campaign')).json()
    expect(state.current_level).toBe(index + 1)
    expect(state.completed_count).toBe(index)
    const level = levels[state.current_district.id]!
    await expect(page.getByRole('heading', { name: level.name, exact: true })).toBeVisible()
    await expect(world(page)).toHaveAttribute('data-renderer', canvas ? 'canvas' : '3d')
    const dimension = [[1920,1080],[1440,900],[1366,768]][index % 3]!
    await page.setViewportSize({ width: dimension[0]!, height: dimension[1]! })
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight)).toBe(true)
    await expect(walkButton(page)).toBeDisabled()
    if (index === 0 && !canvas) {
      const metrics = await page.evaluate(async () => {
        const node = document.querySelector<HTMLCanvasElement>('.world-view[data-renderer="3d"] canvas')
        const gl = node?.getContext('webgl2')
        if (!gl) throw new Error('The 3D canvas did not provide WebGL.')
        const identity = gl.getExtension('WEBGL_debug_renderer_info')
        const renderer = identity ? String(gl.getParameter(identity.UNMASKED_RENDERER_WEBGL)) : 'Renderer identifier unavailable'
        const clear = gl.clear
        let frames = 0
        gl.clear = function (mask) { frames++; return clear.call(this, mask) }
        const started = performance.now()
        try { await new Promise(done => setTimeout(done, 1250)) }
        finally { gl.clear = clear }
        return { renderer, frames, elapsedMs: Math.round(performance.now() - started), width: innerWidth, height: innerHeight }
      })
      expect(metrics.frames).toBeGreaterThan(0)
      await writeFile(info.outputPath('ocean-drive-render.json'), JSON.stringify(metrics, null, 2))
    }
    await stopAtBoundary(page, level)
    await walk(page, level, index % 2 === 1)
    await shot(page, info, (canvas ? 'canvas-' : 'district-') + String(index + 1).padStart(2, '0') + '-' + level.id)
    if (index === 0) {
      await page.route('**/api/campaign/mission', route => route.fulfill({
        status: 409, json: { detail: 'Campaign progress changed. Refresh and try again.' },
      }), { times: 1 })
      await world(page).focus()
      await page.keyboard.press('x')
      await expect(page.getByText('Campaign state refreshed. Approach the Informant and try again.')).toBeVisible()
    }
    await openTalk(page)
    if (index === 0) {
      const before = await (await page.request.get('/api/campaign')).json()
      await action(page, 'Ask', 'Is it an animal?', 19)
      await page.reload()
      await expect(walkButton(page)).toBeEnabled()
      await openTalk(page)
      await expect(page.getByText('AI Host', { exact: true }).last()).toBeVisible()
      const after = await (await page.request.get('/api/campaign')).json()
      expect(after.active_mission_id).toBe(before.active_mission_id)
      expect(after.active_mission_mode).toBe('ai')
      let submission = ''
      await page.route('**/api/games/**/ask', async route => {
        submission = route.request().postDataJSON().submission_id
        await route.fulfill({ status: 503, json: { detail: 'Database unavailable.' } })
      }, { times: 1 })
      await page.getByLabel('Question or guess').fill('Does it live on land?')
      await page.getByRole('button', { name: 'Ask', exact: true }).click()
      await expect(page.getByRole('button', { name: 'Retry move' })).toBeVisible()
      const retry = page.waitForRequest(request => request.url().endsWith('/ask') && request.method() === 'POST')
      await page.getByRole('button', { name: 'Retry move' }).click()
      expect((await retry).postDataJSON().submission_id).toBe(submission)
      await expect(page.getByRole('progressbar', { name: 'Moves remaining' })).toHaveAttribute('aria-valuenow', '18')
    }
    let remaining = index === 0 ? 17 : 19
    if (index === 9) {
      await action(page, 'Ask', 'Is it an animal?', 19)
      for (let left = 18; left >= 10; left--) await action(page, 'Guess', 'Pikachu', left)
      await page.getByRole('button', { name: 'Hint', exact: true }).click()
      await expect(page.getByRole('progressbar', { name: 'Moves remaining' })).toHaveAttribute('aria-valuenow', '9')
      for (let left = 8; left >= 1; left--) await action(page, 'Guess', 'Pikachu', left)
      remaining = 0
    }
    await action(page, 'Guess', 'Elephant', remaining)
    const result = page.getByRole('dialog')
    await expect(result.getByText('MISSION PASSED')).toBeVisible()
    await expect.poll(async () => (await page.request.get('/api/campaign')).json().then(r => r.completed_count)).toBe(index + 1)
    await result.getByRole('button', { name: index === 9 ? 'View Finale' : 'Continue to Next District' }).click()
    if (index < 9) {
      await expect(page.getByText('DISTRICT UNLOCKED')).toBeVisible()
      if (index === 0) await shot(page, info, canvas ? 'canvas-transition' : 'district-transition')
      await page.getByRole('button', { name: 'Enter District' }).click()
    }
  }
  await expect(page.getByRole('heading', { name: 'Vice Legend' })).toBeVisible()
  await expect(page.getByText('10 / 10 districts completed')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Skip cinematic' })).toBeVisible()
  await shot(page, info, canvas ? 'canvas-finale' : 'vice-legend-finale')
  await page.getByRole('button', { name: 'Skip cinematic' }).click()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Vice Legend' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Skip cinematic' })).toHaveCount(0)
  const finished = await (await page.request.get('/api/campaign')).json()
  expect(finished).toMatchObject({ completed_count: 10, current_level: null, current_district: null, status: 'completed' })
})

test('mobile touch exploration and conversation', async ({ page }, info) => {
  test.skip(slice, 'Ocean Drive gate only')
  await page.addInitScript(() => {
    localStorage.setItem('vice:preferences', JSON.stringify({ quality: 'Low', reduced: true }))
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await register(page, 'mobile')
  await page.goto('/campaign?mode=practice')
  const level = levels['ocean-drive']!
  await expect(world(page)).toHaveAttribute('data-renderer', 'canvas')
  await expect(page.getByRole('group', { name: 'Touch movement' })).toBeVisible()
  const start = await position(page)
  const north = await page.getByRole('button', { name: 'Move north' }).boundingBox()
  const cdp = await page.context().newCDPSession(page)
  const point = { x: north!.x + north!.width / 2, y: north!.y + north!.height / 2 }
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [point] })
  await expect.poll(async () => (await position(page)).z).toBeLessThan(start.z - .6)
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
  await shot(page, info, 'mobile-exploration')
  await walk(page, level)
  await walkButton(page).click()
  await expect(page.getByLabel('Question or guess')).toBeVisible()
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await shot(page, info, 'mobile-conversation')
  await page.getByRole('button', { name: /Leave conversation/ }).click()
  await expect(walkButton(page)).toBeEnabled()
})

test('a campaign HUD reconciles a victory committed by another client', async ({ page }, info) => {
  test.skip(slice, 'Ocean Drive gate only')
  await page.addInitScript(low => {
    localStorage.setItem('vice:preferences', JSON.stringify({ quality: low ? 'Low' : 'Medium', reduced: true }))
  }, canvas)
  await register(page, 'parallel')
  await page.getByRole('link', { name: 'District Progress' }).click()
  await expect(page.locator('.district-card')).toHaveCount(10)
  await shot(page, info, 'district-progress')
  await page.goto('/campaign?mode=practice')
  await expect(world(page)).toHaveAttribute('data-renderer', canvas ? 'canvas' : '3d')
  const spawn = await position(page)
  await world(page).focus()
  await page.keyboard.down('w')
  try {
    await expect.poll(async () => (await position(page)).z).toBeLessThan(spawn.z - .45)
    await page.evaluate(() => window.dispatchEvent(new Event('blur')))
    await page.waitForTimeout(180)
    const stopped = await position(page)
    await page.waitForTimeout(180)
    expect(await position(page)).toEqual(stopped)
  } finally { await page.keyboard.up('w') }
  if (!canvas) {
    const beforeFallback = await position(page)
    await world(page).locator('canvas').first().dispatchEvent('webglcontextlost', { cancelable: true })
    await expect(world(page)).toHaveAttribute('data-renderer', 'canvas')
    expect(await position(page)).toEqual(beforeFallback)
  }
  await walk(page, levels['ocean-drive']!)
  await openTalk(page)
  const state = await (await page.request.get('/api/campaign')).json()
  const auth = await page.request.get('/api/auth/me')
  const remote = await page.request.post('/api/games/' + state.active_mission_id + '/guess', {
    headers: { 'X-CSRF-Token': auth.headers()['x-csrf-token']! },
    data: { submission_id: crypto.randomUUID(), text: 'Elephant' },
  })
  expect(remote.ok()).toBe(true)
  await page.getByLabel('Question or guess').fill('Pikachu')
  await page.getByRole('button', { name: 'Guess', exact: true }).click()
  await page.getByRole('button', { name: 'View result' }).click()
  const outcome = page.getByRole('dialog')
  await expect(outcome.getByText('MISSION PASSED')).toBeVisible()
  await outcome.getByRole('button', { name: 'Continue to Next District' }).click()
  await expect(page.getByText('DISTRICT UNLOCKED')).toBeVisible()
  await page.getByRole('button', { name: 'Enter District' }).click()
  await expect(page.getByRole('heading', { name: 'Neon Downtown' })).toBeVisible()
})
