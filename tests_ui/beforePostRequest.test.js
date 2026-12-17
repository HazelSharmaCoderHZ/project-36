import test from 'node:test'
import assert from 'node:assert/strict'
import { createBeforePostRequestSequence, createRequestSequence } from '../src/beforePostRequest.js'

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

test('switching CommentPilot post invalidates the previous post response', () => {
  const requests = createRequestSequence()
  const firstPostAnalysis = requests.begin()
  requests.invalidate()
  const secondPostAnalysis = requests.begin()

  assert.equal(requests.isCurrent(firstPostAnalysis), false)
  assert.equal(requests.isCurrent(secondPostAnalysis), true)
})

test('refreshing CommentPilot analysis supersedes the in-flight request', () => {
  const requests = createRequestSequence()
  const firstAnalysis = requests.begin()
  const refresh = requests.begin()

  assert.equal(requests.isCurrent(firstAnalysis), false)
  assert.equal(requests.isCurrent(refresh), true)
})
