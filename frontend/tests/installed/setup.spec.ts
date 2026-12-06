
import { expect, test } from '@playwright/test'

test('installed first run validates the exact model and key, then plays offline', async ({ page }, info) => {
  const faults: string[] = []
  page.on('pageerror', error => faults.push(error.message))
  const token = process.env.VICE_SETUP_FIXTURE!
  await page.goto('/login#setup=' + token)
  await expect(page).toHaveURL(/\/setup\/?$/)
  const key = page.getByLabel('OpenAI API key', { exact: true })
  const testKey = page.getByRole('button', { name: 'Test key', exact: true })
  const save = page.getByRole('button', { name: 'Save and play' })
  await expect(key).toHaveAttribute('type', 'password')
  await expect(save).toBeDisabled()
  await page.screenshot({ path: info.outputPath('first-run-setup.png'), animations: 'disabled', fullPage: true })
  await key.fill('fixture-wrong-key')
  await testKey.click()
  await expect(page.getByText('OpenAI could not validate this key and model.', { exact: false })).toBeVisible()
  await expect(save).toBeDisabled()
  await key.fill('fixture-good-key')
  await testKey.click()
  await expect(save).toBeEnabled()
  await page.getByText('Advanced model settings', { exact: true }).click()
  const model = page.getByLabel('OpenAI model', { exact: true })
  await model.fill('gpt-other')
  await expect(save).toBeDisabled()
  await model.fill('gpt-6-luna')
  await testKey.click()
  await expect(save).toBeEnabled()
  await save.click()
  await expect(page.getByText('Password reset is off. Add an email in Settings.')).toBeVisible()
  await page.getByRole('link', { name: 'Create an account', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Create your player' })).toBeVisible()
  const email = 'installed-player@example.com'
  const password = 'Offline test account password'
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Username', { exact: true }).fill('Bundled_Player')
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByLabel('Confirm password').fill(password)
  await page.getByRole('button', { name: 'Create account', exact: true }).click()
  await expect(page.getByText('Account created. Sign in to start playing.')).toBeVisible()
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/menu$/)

  async function launch(mode: 'practice' | 'ai') {
    return page.evaluate(async (mode) => {
    const me = await fetch('/api/auth/me')
    const game = await fetch('/api/games', {
      method: 'POST', headers: { 'content-type': 'application/json', 'x-csrf-token': me.headers.get('x-csrf-token') ?? '' },
      body: JSON.stringify({ mode }),
    })
    if (game.status !== 201) throw new Error('Game launch failed.')
    return (await game.json()).id as string
    }, mode)
  }
  const id = await launch('practice')
  await page.goto('/game/' + id)
  await page.getByLabel('Question or guess').fill('Is it an animal?')
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await expect(page.getByRole('progressbar', { name: 'Moves remaining' })).toHaveAttribute('aria-valuenow', '19')
  await page.getByLabel('Question or guess').fill('Elephant')
  await page.getByRole('button', { name: 'Guess', exact: true }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.goto('/campaign/progress')
  await expect(page.getByRole('heading', { name: 'Ocean Drive', exact: true })).toBeVisible()
  await page.goto('/campaign')
  await expect(page.locator('.world-view canvas:visible')).toBeVisible()
  await page.goto('/settings')
  await page.getByRole('link', { name: 'OpenAI and password recovery' }).click()
  await expect(key).toHaveValue('')
  await expect(key).toHaveAttribute('placeholder', /^••••.{4}$/)

  const aiId = await launch('ai')
  await page.goto('/game/' + aiId)
  await page.getByLabel('Question or guess').fill('Is this key revoked?')
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await expect(page).toHaveURL(/\/setup\?next=/)
  await expect(page.getByText('OpenAI rejected your key or model. Test and save an updated configuration.')).toBeVisible()
  await testKey.click()
  await expect(save).toBeEnabled()
  await save.click()
  await expect(page).toHaveURL(new RegExp('/game/' + aiId + '$'))
  await expect(page.getByRole('progressbar', { name: 'Moves remaining' })).toHaveAttribute('aria-valuenow', '19')
  expect(faults).toEqual([])
})
