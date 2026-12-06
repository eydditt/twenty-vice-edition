import assert from 'node:assert/strict'
import test from 'node:test'
import { allowedEndpoint } from '../../server/utils/proxy-policy.ts'
import { historyKind, newerGame, safeReturnPath } from '../../app/utils/game.ts'
import { passwordIssue, recoveryToken } from '../../app/utils/validation.ts'

const id = '62b3450b-7599-490d-ad2b-cfe48651e438'

test('proxy only permits known methods and backend paths', () => {
  assert.equal(allowedEndpoint('/auth/login', 'POST'), true)
  assert.equal(allowedEndpoint('/auth/login', 'GET'), false)
  assert.equal(allowedEndpoint('/games/latest', 'GET'), true)
  assert.equal(allowedEndpoint('/games/' + id + '/guess', 'POST'), true)
  for (const path of ['//example.org', '/auth/../../admin', '/games/%2fsecret', '/docs', '/games/' + id + '/guess/']) {
    assert.equal(allowedEndpoint(path, 'POST'), false, path)
  }
})

test('replayed and stale data cannot roll the current game back', () => {
  const initial = { id, moves_used: 11, status: 'playing', updated_at: '2026-12-03T12:00:00Z' }
  const won = { ...initial, moves_used: 12, status: 'won', updated_at: '2026-12-03T12:01:00Z' }
  assert.equal(newerGame(won, initial), won)
  assert.equal(newerGame(won, { ...won, status: 'playing' }), won)
  assert.equal(newerGame(initial, won), won)
})

test('game history keeps player guesses separate from server reveals and classifies answers', () => {
  const lines = [
    { who: 'you', text: 'Is it red?' }, { who: 'host', text: 'no' },
    { who: 'you', text: 'Is it elephant?' }, { who: 'host', text: "Nope, that's not it. Try harder." },
    { who: 'you', text: 'hint' }, { who: 'host', text: 'It is tall.' },
    { who: 'host', text: 'Out of questions. It was giraffe.' },
  ]
  assert.deepEqual(lines.map((_, i) => historyKind(lines, i)), ['question', 'no', 'guess', 'system', 'request', 'hint', 'system'])
})

test('return URLs and reset fragments are constrained', () => {
  assert.equal(safeReturnPath('/game/' + id), '/game/' + id)
  assert.equal(safeReturnPath('//example.org'), '/menu')
  assert.equal(safeReturnPath('/login'), '/menu')
  assert.equal(recoveryToken('#token=' + 'x'.repeat(43)), 'x'.repeat(43))
  assert.equal(recoveryToken('?token=wrong'), '')
  assert.match(passwordIssue('tiny', 'tiny'), /12/)
  assert.match(passwordIssue('long password 1', 'long password 2'), /match/)
  assert.equal(passwordIssue('long password 1', 'long password 1'), '')
})
