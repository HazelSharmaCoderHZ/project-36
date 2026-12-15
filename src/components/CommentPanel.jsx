import { useEffect, useState } from 'react'
import { LoaderCircle, Send } from 'lucide-react'
import { authRequest } from '../authApi'
import { displayPostTime, getPostComments } from '../postApi'
import Avatar from './Avatar'

const PAGE_SIZE = 20
const MAX_COMMENT_LENGTH = 1000

export default function CommentPanel({ post, onCountChange }) {
  const postId = post.id
  const [comments, setComments] = useState([])
  const [total, setTotal] = useState(0)
  const [hasMore, setHasMore] = useState(false)
  const [body, setBody] = useState('')
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [editingId, setEditingId] = useState(null)
  const [editingBody, setEditingBody] = useState('')
  const [savingId, setSavingId] = useState(null)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    getPostComments(postId, { limit: PAGE_SIZE, offset: 0 })
      .then(page => {
        if (!active) return
        setComments(page.items)
        setTotal(page.total)
        setHasMore(page.has_more)
        onCountChange(page.total)
      })
      .catch(requestError => { if (active) setError(requestError.message || 'Could not load comments.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [postId, onCountChange])

  async function loadMore() {
    setLoadingMore(true)
    setError('')
    try {
      const page = await getPostComments(postId, { limit: PAGE_SIZE, offset: comments.length })
      setComments(current => [...current, ...page.items])
      setTotal(page.total)
      setHasMore(page.has_more)
    } catch (requestError) {
      setError(requestError.message || 'Could not load more comments.')
    } finally {
      setLoadingMore(false)
    }
  }

  async function submit(event) {
    event.preventDefault()
    if (!body.trim() || sending) return
    setSending(true)
    setError('')
    try {
      const created = await authRequest(`/api/posts/${postId}/comments`, { method: 'POST', body: { body } })
      setComments(current => [...current, created])
      setTotal(current => current + 1)
      onCountChange(total + 1)
      setBody('')
    } catch (requestError) {
      setError(requestError.message || 'Could not add your comment.')
    } finally {
      setSending(false)
    }
  }

  async function saveEdit(commentId) {
    setSavingId(commentId)
    setError('')
    try {
      const updated = await authRequest(`/api/posts/comments/${commentId}`, { method: 'PATCH', body: { body: editingBody } })
      setComments(current => current.map(comment => comment.id === commentId ? updated : comment))
      setEditingId(null)
      setEditingBody('')
    } catch (requestError) {
      setError(requestError.message || 'Could not update this comment.')
    } finally {
      setSavingId(null)
    }
  }

  async function removeComment(commentId) {
    if (!window.confirm('Delete this comment? This cannot be undone.')) return
    setSavingId(commentId)
    setError('')
    try {
      await authRequest(`/api/posts/comments/${commentId}`, { method: 'DELETE' })
      setComments(current => current.filter(comment => comment.id !== commentId))
      setTotal(current => Math.max(0, current - 1))
      onCountChange(Math.max(0, total - 1))
    } catch (requestError) {
      setError(requestError.message || 'Could not delete this comment.')
    } finally {
      setSavingId(null)
    }
  }

  return <section className="comment-panel" aria-label="Post comments">
    {loading && <p className="comment-panel-state" role="status"><LoaderCircle className="spin" size={15}/> Loading comments…</p>}
    {error && <p className="comment-panel-error" role="alert">{error}</p>}
    {!loading && !error && comments.length === 0 && <p className="comment-panel-empty">No comments yet. Start the conversation.</p>}
    {!loading && comments.map(comment => <article className="comment-item" key={comment.id}>
      <Avatar src={comment.author.id === post.author.id ? post.avatar : null} name={comment.author.display_name}/>
      <div className="comment-content">
        <p><b>{comment.author.username}</b> <span>{comment.body}</span></p>
        <small>{displayPostTime(comment.created_at)}</small>
        {(comment.can_edit || comment.can_delete) && <div className="comment-owner-actions">
          {comment.can_edit && <button type="button" onClick={() => { setEditingId(comment.id); setEditingBody(comment.body); setError('') }}>Edit</button>}
          {comment.can_delete && <button type="button" className="comment-delete" onClick={() => removeComment(comment.id)} disabled={savingId === comment.id}>Delete</button>}
        </div>}
        {editingId === comment.id && <div className="comment-edit-form"><textarea aria-label="Edit comment" value={editingBody} maxLength={MAX_COMMENT_LENGTH} onChange={event => setEditingBody(event.target.value)}/><div><small>{editingBody.length}/{MAX_COMMENT_LENGTH}</small><button type="button" onClick={() => setEditingId(null)} disabled={savingId === comment.id}>Cancel</button><button type="button" onClick={() => saveEdit(comment.id)} disabled={savingId === comment.id || !editingBody.trim()}>{savingId === comment.id ? 'Saving…' : 'Save'}</button></div></div>}
      </div>
    </article>)}
    {hasMore && <button className="comment-load-more" onClick={loadMore} disabled={loadingMore}>{loadingMore ? 'Loading…' : 'Load more comments'}</button>}
    {!loading && total > 0 && <small className="comment-total">{comments.length} of {total} comments</small>}
    {post.can_comment ? <form className="comment-compose" onSubmit={submit}>
      <label className="sr-only" htmlFor={`new-comment-${postId}`}>Write a comment</label>
      <textarea id={`new-comment-${postId}`} value={body} maxLength={MAX_COMMENT_LENGTH} onChange={event => setBody(event.target.value)} placeholder="Write a comment…" rows={1}/>
      <small>{body.length}/{MAX_COMMENT_LENGTH}</small>
      <button type="submit" aria-label="Post comment" disabled={sending || !body.trim()}>{sending ? <LoaderCircle className="spin" size={16}/> : <Send size={16}/>}</button>
    </form> : <p className="comment-panel-empty">The post owner has turned off comments.</p>}
  </section>
}
