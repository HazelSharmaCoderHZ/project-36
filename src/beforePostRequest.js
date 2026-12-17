export function createRequestSequence() {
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

export const createBeforePostRequestSequence = createRequestSequence
