export function filterCommentPilotComments(comments, { sentiment = 'all', intent = 'all' } = {}) {
  return comments.filter(comment => {
    const matchesSentiment = sentiment === 'all' || comment.sentiment === sentiment
    const matchesIntent = intent === 'all'
      || comment.primary_intent === intent
      || (Array.isArray(comment.additional_intents) && comment.additional_intents.includes(intent))
    return matchesSentiment && matchesIntent
  })
}
