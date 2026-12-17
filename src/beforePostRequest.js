export function createBeforePostRequestSequence() {
  let current = 0
  return {
    begin() {
      current += 1
      return current
    },
    invalidate() {
      current += 1
    },
    isCurrent(requestId) {
      return current === requestId
    },
  }
}
