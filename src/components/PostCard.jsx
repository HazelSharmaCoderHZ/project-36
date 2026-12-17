import { useCallback, useState } from 'react'
import { Bookmark, Heart, MessageCircle, MoreHorizontal, Send, Sparkles } from 'lucide-react'
import { authRequest } from '../authApi'
import Avatar from './Avatar'
import CommentPanel from './CommentPanel'
import CommentPilotPanel from './CommentPilotPanel'

function PreviewPostCard({ post, commentPilot }) {
  const [liked, setLiked] = useState(false)
  const [saved, setSaved] = useState(false)
  const [notice, setNotice] = useState('')
  return <article className="post preview-post">
    <header className="post-header"><div className="identity"><Avatar src={post.avatar} name={post.name}/><span><b>{post.handle}</b><small>{post.location}</small></span></div><span className="preview-post-label">FICTIONAL</span></header>
    <img className="post-image" src={post.image} alt={post.alt}/>
    <div className="post-body">
      <div className="post-actions"><div><button aria-label="Preview like" className={liked?'liked':''} onClick={()=>setLiked(!liked)}><Heart size={23}/></button><button aria-label="Preview comments" disabled title="Preview only"><MessageCircle size={22}/></button><button aria-label="Preview share" disabled title="Preview only"><Send size={21}/></button></div><button aria-label="Preview save" className={saved?'liked':''} onClick={()=>setSaved(!saved)}><Bookmark size={21}/></button></div>
      <b className="likes">{post.likes+(liked?1:0)} fictional likes</b><p className="caption"><b>{post.handle}</b> {post.caption}</p><span className="muted">{post.comments} fictional comments</span>
      <button className="pilot" onClick={()=>commentPilot(post)}><Sparkles size={15}/> CommentPilot <span>Preview only</span></button>
      <small className="post-time">{post.time} · Fictional preview</small>
      {notice&&<p className="notice" role="status">{notice}</p>}
    </div>
  </article>
}

function RealPostCard({ post, currentUser, onChanged }) {
  const isOwner = post.author.id === currentUser?.id
  const [menu, setMenu] = useState(false)
  const [editing, setEditing] = useState(false)
  const [caption, setCaption] = useState(post.caption)
  const [liked, setLiked] = useState(post.liked_by_current_user)
  const [likeCount, setLikeCount] = useState(post.like_count)
  const [commentCount, setCommentCount] = useState(post.comment_count)
  const [liking, setLiking] = useState(false)
  const [commentsOpen, setCommentsOpen] = useState(false)
  const [commentPilotOpen, setCommentPilotOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const updateCommentCount = useCallback(value => setCommentCount(value), [])

  async function toggleLike() {
    if (liking) return
    setLiking(true)
    setError('')
    try {
      const result = await authRequest(`/api/posts/${post.id}/like`, { method: liked ? 'DELETE' : 'PUT' })
      setLiked(result.liked_by_current_user)
      setLikeCount(result.like_count)
    } catch (requestError) {
      setError(requestError.message || 'Could not update your like.')
    } finally {
      setLiking(false)
    }
  }

  async function saveCaption(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      const updated = await authRequest(`/api/posts/${post.id}`, { method: 'PATCH', body: { caption } })
      setCaption(updated.caption)
      setEditing(false)
      setMessage('Caption saved.')
      onChanged()
    } catch (requestError) {
      setError(requestError.message || 'Could not update this caption.')
    } finally {
      setSaving(false)
    }
  }

  async function deletePost() {
    setMenu(false)
    if (!window.confirm('Delete this post and its image? This cannot be undone.')) return
    setError('')
    try {
      await authRequest(`/api/posts/${post.id}`, { method: 'DELETE' })
      onChanged()
    } catch (requestError) {
      setError(requestError.message || 'Could not delete this post.')
    }
  }

  return <article className="post real-post" data-post-id={post.id}>
    <header className="post-header"><div className="identity"><Avatar src={post.avatar} name={post.name}/><span><b>{post.handle}</b><small>{post.name}</small></span></div>
      {isOwner && <button className="icon-button" aria-label="Post options" aria-expanded={menu} onClick={()=>setMenu(value=>!value)}><MoreHorizontal/></button>}
      {menu&&isOwner&&<div className="post-menu"><button onClick={()=>{setMenu(false);setError('');setEditing(true)}}>Edit caption</button><button className="danger-action" onClick={deletePost}>Delete post</button></div>}
    </header>
    <img className="post-image" src={post.image} alt={`Image posted by @${post.handle}`}/>
    <div className="post-body">
      <div className="post-actions"><div><button aria-label={liked ? 'Unlike post' : 'Like post'} aria-pressed={liked} className={liked ? 'liked' : ''} onClick={toggleLike} disabled={liking} title="Like"><Heart size={23} fill={liked ? 'currentColor' : 'none'}/></button><button aria-label={commentsOpen ? 'Hide comments' : `Show ${commentCount} comments`} aria-expanded={commentsOpen} onClick={() => setCommentsOpen(value => !value)} title="Comments"><MessageCircle size={22}/></button><button aria-label="Sharing is not available yet" disabled title="Sharing is planned for a later phase"><Send size={21}/></button></div><button aria-label="Saving posts is not available yet" disabled title="Saved posts are planned for a later phase"><Bookmark size={21}/></button></div>
      <b className="likes">{likeCount} likes</b>
      {editing
        ? <form className="caption-editor" onSubmit={saveCaption}><label className="sr-only" htmlFor={`caption-${post.id}`}>Edit caption</label><textarea id={`caption-${post.id}`} value={caption} maxLength={2200} onChange={event=>setCaption(event.target.value)}/><div><small>{caption.length}/2200</small><button type="button" onClick={()=>{setCaption(post.caption);setEditing(false)}} disabled={saving}>Cancel</button><button type="submit" disabled={saving}>{saving?'Saving…':'Save'}</button></div></form>
        : <p className="caption"><b>{post.handle}</b>{post.caption ? ` ${post.caption}` : ''}</p>}
      <button className="muted comment-count-button" onClick={() => setCommentsOpen(value => !value)}>{commentCount === 0 ? 'Add a comment' : `View all ${commentCount} comments`}</button>
      {commentsOpen && <CommentPanel post={post} onCountChange={updateCommentCount}/>}
      {isOwner && <button className="pilot" type="button" aria-expanded={commentPilotOpen} onClick={()=>setCommentPilotOpen(value => !value)}><Sparkles size={15}/> CommentPilot <span>{commentPilotOpen ? 'Close' : 'Analyze'}</span></button>}
      {isOwner && commentPilotOpen && <CommentPilotPanel key={post.id} post={post}/>}
      <small className="post-time">{post.time}</small>
      {message&&<p className="post-success" role="status">{message}</p>}
      {error&&<p className="post-error" role="alert">{error}</p>}
    </div>
  </article>
}

export default function PostCard({ post, currentUser, commentPilot, onChanged }) {
  return post.preview
    ? <PreviewPostCard post={post} commentPilot={commentPilot}/>
    : <RealPostCard post={post} currentUser={currentUser} onChanged={onChanged}/>
}
