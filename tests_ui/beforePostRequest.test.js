import test from 'node:test'
import assert from 'node:assert/strict'
import { createBeforePostRequestSequence } from '../src/beforePostRequest.js'

test('caption edits invalidate pending analyses and only latest response remains current', () => {
  const requests = createBeforePostRequestSequence()
  const oldRequest = requests.begin()
  requests.invalidate()
  const editedCaptionRequest = requests.begin()

  assert.equal(requests.isCurrent(oldRequest), false)
  assert.equal(requests.isCurrent(editedCaptionRequest), true)
})

test('a later request supersedes an earlier response and unmount invalidates it', () => {
  const requests = createBeforePostRequestSequence()
  const first = requests.begin()
  const second = requests.begin()

  assert.equal(requests.isCurrent(first), false)
  assert.equal(requests.isCurrent(second), true)
  requests.invalidate()
  assert.equal(requests.isCurrent(second), false)
})
