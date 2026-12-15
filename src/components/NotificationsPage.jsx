import { useEffect, useRef, useState } from 'react'
import { Bell, Check, LoaderCircle } from 'lucide-react'
import { API_BASE, authRequest } from '../authApi'
import Avatar from './Avatar'
import { displayPostTime } from '../postApi'

const labels = {
  like: 'liked your post',
  comment: 'commented on your post',
  follow_request: 'requested to follow you',
  follow_accepted: 'accepted your follow request',
  new_follower: 'started following you',
}

export default function NotificationsPage({ unreadCount, onUnreadChanged, openProfile, openPost }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState(null)
  const [error, setError] = useState('')
  const avatarUrls = useRef(new Set())

  async function load() {
    setError('')
    for (const url of avatarUrls.current) URL.revokeObjectURL(url)
    avatarUrls.current.clear()
    const page = await authRequest('/api/notifications?limit=50&offset=0')
    const hydrated = await Promise.all(page.items.map(async item => {
      if (!item.actor.has_profile_picture) return { ...item, avatar: null }
      try {
        const response = await fetch(`${API_BASE}/api/profile/users/${item.actor.id}/picture`, { credentials: 'include' })
        if (!response.ok) return { ...item, avatar: null }
        const url = URL.createObjectURL(await response.blob())
        avatarUrls.current.add(url)
        return { ...item, avatar: url }
      } catch { return { ...item, avatar: null } }
    }))
    setItems(hydrated)
  }

  useEffect(() => {
    let active = true
    authRequest('/api/notifications?limit=50&offset=0').then(async page => {
      const hydrated = await Promise.all(page.items.map(async item => {
        if (!item.actor.has_profile_picture) return { ...item, avatar: null }
        try {
          const response = await fetch(`${API_BASE}/api/profile/users/${item.actor.id}/picture`, { credentials: 'include' })
          if (!response.ok) return { ...item, avatar: null }
          const url = URL.createObjectURL(await response.blob())
          if (active) avatarUrls.current.add(url); else URL.revokeObjectURL(url)
          return { ...item, avatar: url }
        } catch { return { ...item, avatar: null } }
      }))
      if (active) setItems(hydrated)
    }).catch(err => { if (active) setError(err.message || 'Could not load notifications.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false; for (const url of avatarUrls.current) URL.revokeObjectURL(url); avatarUrls.current.clear() }
  }, [])

  useEffect(() => {
    const timer = window.setInterval(() => {
      load().catch(err => setError(err.message || 'Could not refresh notifications.'))
    }, 15000)
    return () => window.clearInterval(timer)
  }, [])

  async function markRead(item) {
    if (item.is_read) return
    await authRequest(`/api/notifications/${item.id}/read`, { method: 'PATCH' })
    setItems(current => current.map(row => row.id === item.id ? { ...row, is_read: true } : row))
    onUnreadChanged()
  }

  async function markAllRead() {
    setError('')
    try {
      await authRequest('/api/notifications/read-all', { method: 'PATCH' })
      setItems(current => current.map(row => ({ ...row, is_read: true })))
      onUnreadChanged()
    } catch (err) { setError(err.message || 'Could not update notifications.') }
  }

  async function decide(item, action) {
    setBusyId(item.id); setError('')
    try {
      await markRead(item)
      await authRequest(`/api/social/follows/${item.actor.id}/${action}`, { method: 'POST' })
      await load()
      onUnreadChanged()
    } catch (err) { setError(err.message || 'This request is no longer available.') }
    finally { setBusyId(null) }
  }

  async function open(item) {
    try {
      await markRead(item)
      if (item.post_id) openPost(item.post_id)
      else openProfile(item.actor.id)
    } catch (err) { setError(err.message || 'This activity is no longer available.') }
  }

  return <main className="notifications-page">
    <header className="feed-heading"><div><small>ACTIVITY</small><h1>Notifications</h1></div>{unreadCount > 0 && <button className="quiet-button" onClick={markAllRead}><Check size={15}/> Mark all read</button>}</header>
    {error && <p className="social-error" role="alert">{error}</p>}
    {loading && <p className="settings-muted"><LoaderCircle className="spin" size={16}/> Loading activity…</p>}
    {!loading && items.length === 0 && <section className="notification-empty"><Bell size={26}/><h2>You're all caught up</h2><p>New likes, comments, and follow activity will appear here.</p></section>}
    {items.map(item => <article className={`notification-row ${item.is_read ? '' : 'unread'}`} key={item.id}>
      <button className="notification-main" onClick={() => open(item)}>
        <Avatar src={item.avatar} name={item.actor.display_name}/>
        <span className="notification-copy"><span><b>{item.actor.username}</b> {labels[item.type] || 'interacted with you'}</span>{item.comment_preview && <small className="notification-preview">“{item.comment_preview}”</small>}<small>{displayPostTime(item.created_at)}</small></span>
        {!item.is_read && <i className="notification-dot"/>}
      </button>
      {item.type === 'follow_request' && <div className="notification-actions"><button className="follow-action" disabled={busyId === item.id} onClick={() => decide(item, 'accept')}>Accept</button><button className="quiet-button" disabled={busyId === item.id} onClick={() => decide(item, 'decline')}>Decline</button></div>}
    </article>)}
  </main>
}
