import assert from 'node:assert/strict'
import test from 'node:test'
import { categoryInfo, modeName, nearLatest } from '../../app/utils/mission.ts'
import { toApiError } from '../../app/utils/api-errors.ts'
import { defaults, readPreferences, qualityLevels } from '../../app/utils/preferences.ts'

test('all eight catalog categories supply distinct icons and nonempty example questions', () => {
  const entries = ['animal', 'Public Figure', 'meme', 'fictional character', 'food', 'object', 'place', 'Gaming'].map(categoryInfo)
  assert.equal(new Set(entries.map(category => category.icon)).size, 8)
  assert(entries.every(category => category.question.endsWith('?')))
  assert.equal(categoryInfo('constructor').question, '')
  assert.equal(modeName('ai'), 'AI Host')
  assert.equal(modeName('practice'), 'Practice Mode')
})

test('log follows near its bottom and retains the reading position above the threshold', () => {
  assert.equal(nearLatest({ clientHeight: 390, scrollTop: 120, scrollHeight: 560 }), true)
  assert.equal(nearLatest({ clientHeight: 390, scrollTop: 100, scrollHeight: 560 }), false)
})

test('backend validation preserves only recognized body paths and generic conflicts stay at form level', () => {
  const validation = toApiError({
    statusCode: 422,
    data: { detail: 'Invalid request.', fields: [['body', 'email'], ['body', 'username'], ['body', 'password'], ['query', 'email'], ['body', 'token'], ['body', 'email', 'inner']] },
  })
  assert.deepEqual(validation.fields, [['body', 'email'], ['body', 'username'], ['body', 'password']])
  assert.equal(toApiError({ statusCode: 409, data: { detail: 'Email or username is unavailable.' } }).fields.length, 0)
})

test('preferences restore safe defaults, retain known options, and clamp volumes', () => {
  assert.deepEqual(readPreferences(null), defaults)
  const saved = readPreferences({ quality: 'Ultra', station: 'neon', musicVolume: 3, effectsVolume: -1, animate: false, token: 'ignored' })
  assert.equal(saved.quality, 'Ultra')
  assert.equal(saved.station, 'neon')
  assert.equal(saved.musicVolume, 1)
  assert.equal(saved.effectsVolume, 0)
  assert.equal(saved.animate, false)
  assert.equal(Object.hasOwn(saved, 'token'), false)
  assert.equal(readPreferences({ quality: '__proto__', station: '?' }).quality, 'Medium')
  assert.equal(new Set(Object.values(qualityLevels).map(level => level.density)).size, 4)
})
