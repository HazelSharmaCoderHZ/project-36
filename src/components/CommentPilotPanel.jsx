import { useEffect, useRef, useState } from 'react'
import { LoaderCircle, RefreshCw, Sparkles } from 'lucide-react'
import { authRequest } from '../authApi'
import { createRequestSequence } from '../beforePostRequest'
import { displayPostTime } from '../postApi'
import { filterCommentPilotComments } from '../commentPilotFilters'
import Avatar from './Avatar'

const SENTIMENTS = ['positive', 'neutral', 'negative']
const INTENTS = ['Question', 'Appreciation', 'Suggestion', 'Complaint', 'General']

export default function CommentPilotPanel({ post }) {
  const [result, setResult] = useState(null)
  const [sentimentFilter, setSentimentFilter] = useState('all')
  const [intentFilter, setIntentFilter] = useState('all')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const requestSequence = useRef(null)
  if (!requestSequence.current) requestSequence.current = createRequestSequence()
  const postId = post.id
  const activePostId = useRef(postId)
  activePostId.current = postId

  useEffect(() => {
    requestSequence.current.invalidate()
    setResult(null)
    setSentimentFilter('all')
    setIntentFilter('all')
    setLoading(false)
    setError('')
    return () => requestSequence.current.invalidate()
  }, [postId])

  async function analyze() {
    const activeRequest = requestSequence.current.begin()
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const analysis = await authRequest(`/api/posts/${postId}/commentpilot/analyze`, { method: 'POST' })
      if (activePostId.current === postId && requestSequence.current.isCurrent(activeRequest)) setResult(analysis)
    } catch (requestError) {
      if (activePostId.current === postId && requestSequence.current.isCurrent(activeRequest)) setError(requestError.message || 'Could not analyze these comments.')
    } finally {
      if (activePostId.current === postId && requestSequence.current.isCurrent(activeRequest)) setLoading(false)
    }
  }

  const currentResult = result?.post_id === postId ? result : null
  const visibleComments = filterCommentPilotComments(currentResult?.comments || [], {
    sentiment: sentimentFilter,
    intent: intentFilter,
  })

  return <section className="commentpilot-panel" aria-label="CommentPilot comment sentiment analysis">
    <div className="commentpilot-heading">
      <div><Sparkles size={16}/><b>CommentPilot</b><span>Private analysis</span></div>
      <button type="button" className="commentpilot-analyze" onClick={analyze} disabled={loading}>
        {loading ? <LoaderCircle className="spin" size={14}/> : currentResult ? <RefreshCw size={14}/> : <Sparkles size={14}/>}
        {loading ? 'Analyzing…' : currentResult ? 'Refresh analysis' : 'Analyze comments'}
      </button>
    </div>
    <p className="commentpilot-disclaimer">Automated sentiment labels can misinterpret context, sarcasm, or mixed opinions. They do not measure a commenter’s intent.</p>
    {loading && <p className="commentpilot-state" role="status"><LoaderCircle className="spin" size={15}/> Analyzing eligible comments on this post…</p>}
    {error && <p className="commentpilot-error" role="alert">{error}</p>}
    {!loading && currentResult && <>
      <div className="commentpilot-counts" aria-label="Analysis coverage">
        <span><b>{currentResult.total_eligible_comments}</b> eligible comments</span>
        <span><b>{currentResult.analyzed_comments}</b> analyzed</span>
        {!currentResult.complete && <span className="commentpilot-partial">Partial analysis</span>}
      </div>
      {!currentResult.complete && <p className="commentpilot-partial-note">Showing the oldest 500 eligible comments, ordered by creation time then comment ID.</p>}
      {currentResult.analyzed_comments === 0
        ? <p className="commentpilot-empty">No eligible comments are available to analyze.</p>
        : <>
          <div className="commentpilot-distribution" aria-label="Sentiment distribution">
            {SENTIMENTS.map(label => {
              const item = currentResult.distribution[label]
              return <div className={`commentpilot-metric ${label}`} key={label}>
                <div><span>{label}</span><b>{item.count} · {item.percentage}%</b></div>
                <div className="commentpilot-track" aria-hidden="true"><span style={{ width: `${item.percentage}%` }}/></div>
              </div>
            })}
          </div>
          <p className="commentpilot-summary">{currentResult.summary}</p>
          <section className="commentpilot-intents" aria-label="Primary intent overview">
            <h3>Primary intent <small>one category per analyzed comment</small></h3>
            <div className="commentpilot-intent-overview">
              {INTENTS.map(category => {
                const item = currentResult.primary_intent_distribution[category]
                return <button type="button" key={category} aria-pressed={intentFilter === category} className={intentFilter === category ? 'selected' : ''} onClick={() => setIntentFilter(intentFilter === category ? 'all' : category)}>
                  <span>{category}</span><b>{item.count} · {item.percentage}%</b>
                </button>
              })}
            </div>
          </section>
          <h3 className="commentpilot-overlap-heading">Detected review cues <small>overlapping categories; counts may include the same comment</small></h3>
          <div className="commentpilot-action-groups" aria-label="Intent cues to review">
            <button type="button" aria-pressed={intentFilter === 'Question'} onClick={() => setIntentFilter(intentFilter === 'Question' ? 'all' : 'Question')}><b>Questions to review</b><span>{currentResult.question_count} detected</span></button>
            <button type="button" aria-pressed={intentFilter === 'Suggestion'} onClick={() => setIntentFilter(intentFilter === 'Suggestion' ? 'all' : 'Suggestion')}><b>Suggestions</b><span>{currentResult.suggestion_count} detected</span></button>
            <button type="button" aria-pressed={intentFilter === 'Complaint'} onClick={() => setIntentFilter(intentFilter === 'Complaint' ? 'all' : 'Complaint')}><b>Complaints</b><span>{currentResult.complaint_count} detected</span></button>
          </div>
          <p className="commentpilot-actionable-summary">{currentResult.actionable_summary}</p>
          <div className="commentpilot-filters" role="group" aria-label="Filter by sentiment">
            <button type="button" aria-pressed={sentimentFilter === 'all'} className={sentimentFilter === 'all' ? 'selected' : ''} onClick={() => setSentimentFilter('all')}>All sentiments</button>
            {SENTIMENTS.map(label => <button type="button" key={label} aria-pressed={sentimentFilter === label} className={`${sentimentFilter === label ? 'selected ' : ''}${label}`} onClick={() => setSentimentFilter(sentimentFilter === label ? 'all' : label)}>{label}</button>)}
          </div>
          <div className="commentpilot-filters commentpilot-intent-filters" role="group" aria-label="Filter by intent category">
            <button type="button" aria-pressed={intentFilter === 'all'} className={intentFilter === 'all' ? 'selected' : ''} onClick={() => setIntentFilter('all')}>All categories</button>
            {INTENTS.map(category => <button type="button" key={category} aria-pressed={intentFilter === category} className={intentFilter === category ? 'selected' : ''} onClick={() => setIntentFilter(intentFilter === category ? 'all' : category)}>{category}</button>)}
          </div>
          <div className="commentpilot-comments" aria-live="polite">
            {visibleComments.map(comment => <article className="commentpilot-comment" key={comment.comment_id}>
              <Avatar src={comment.author_id === post.author.id ? post.avatar : null} name={comment.display_name}/>
              <div className="commentpilot-comment-content">
                <p><b>{comment.username}</b> <span>{comment.body}</span></p>
                <small>{displayPostTime(comment.created_at)}</small>
              </div>
              <div className="commentpilot-labels">
                <span className={`commentpilot-label ${comment.sentiment}`}>{comment.sentiment}</span>
                <span className="commentpilot-intent-label">{comment.primary_intent}</span>
                {comment.additional_intents.map(category => <span className="commentpilot-intent-extra" key={category}>{category}</span>)}
              </div>
            </article>)}
            {visibleComments.length === 0 && <p className="commentpilot-empty">No comments match this filter.</p>}
          </div>
        </>}
      <small className="commentpilot-engine">Rule-based VADER {currentResult.engine_version} · labels are not probabilities · no results are saved</small>
    </>}
  </section>
}
