import { useEffect, useRef, useState } from 'react'
import { CalendarDays, Grid3X3, LoaderCircle, UserRoundX, LockKeyhole } from 'lucide-react'
import { authRequest } from '../authApi'
import { displayPostTime, loadPrivatePostImage } from '../postApi'
import Avatar from './Avatar'
import SocialListModal from './SocialListModal'
import { getAccountPosts, getAccountProfile, loadAuthorizedAvatar } from '../socialApi'

function joined(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? 'Member' : new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' }).format(date)
}

export default function AccountProfilePage({ userId, currentUser, onBack, onChanged, onOpenProfile }) {
  const [profile, setProfile] = useState(null)
  const [posts, setPosts] = useState([])
  const [avatar, setAvatar] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [listKind, setListKind] = useState('')
  const avatarRef = useRef(null)
  const imageRefs = useRef(new Set())

  useEffect(() => {
    let active = true
    setLoading(true); setError(''); setProfile(null); setPosts([])
    getAccountProfile(userId)
      .then(async nextProfile => {
        const canViewPosts = !nextProfile.is_private || nextProfile.relationship_status === 'accepted' || nextProfile.relationship_status === 'self'
        const page = canViewPosts ? await getAccountPosts(userId) : { items: [] }
        const [nextAvatar, hydrated] = await Promise.all([
          loadAuthorizedAvatar(userId).catch(() => null),
          Promise.all(page.items.map(async post => {
            try {
              const image = await loadPrivatePostImage(post.image_url)
              if (active) imageRefs.current.add(image)
              else URL.revokeObjectURL(image)
              return { ...post, image, time: displayPostTime(post.created_at) }
            } catch { return { ...post, image: '' } }
          })),
        ])
        if (!active) { if (nextAvatar) URL.revokeObjectURL(nextAvatar); return }
        avatarRef.current = nextAvatar
        setAvatar(nextAvatar)
        setProfile(nextProfile)
        setPosts(hydrated)
      })
      .catch(err => { if (active) setError(err.message || 'This private profile is unavailable.') })
      .finally(() => { if (active) setLoading(false) })
    return () => {
      active = false
      if (avatarRef.current) URL.revokeObjectURL(avatarRef.current)
      avatarRef.current = null
      for (const image of imageRefs.current) URL.revokeObjectURL(image)
      imageRefs.current.clear()
    }
  }, [userId])

  async function toggleFollow() {
    if (!profile || busy) return
    setBusy(true); setError('')
    try {
      const method = profile.relationship_status === 'none' ? 'PUT' : 'DELETE'
      const next = await authRequest(`/api/social/follows/${profile.id}`, { method })
      const refreshed = await getAccountProfile(userId)
      setProfile(refreshed)
      onChanged()
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }

  async function block() {
    if (!profile || !window.confirm(`Block @${profile.username}? This removes follow access in both directions.`)) return
    setBusy(true); setError('')
    try {
      await authRequest(`/api/social/users/${profile.id}/block`, { method: 'PUT' })
      onChanged(); onBack()
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }

  return <main className="profile-page account-profile-page">
    <button className="profile-back" onClick={onBack}>← Back</button>
    {loading && <p className="profile-grid-state"><LoaderCircle className="spin" size={17}/> Loading private profile…</p>}
    {error && <p className="profile-grid-error" role="alert">{error}</p>}
    {!loading && profile && <>
      <header className="profile-summary">
        <Avatar src={avatar} name={profile.display_name} size="profile-avatar"/>
        <div className="profile-details">
          <div className="profile-title-row"><h1>{profile.username}</h1>
            {profile.relationship_status !== 'self' && <button className={profile.relationship_status === 'accepted' ? 'quiet-button' : 'profile-edit-button'} onClick={toggleFollow} disabled={busy}>{busy ? 'Saving…' : profile.relationship_status === 'accepted' ? 'Following' : profile.relationship_status === 'pending' ? 'Requested' : 'Follow'}</button>}
            {profile.relationship_status !== 'self' && <button className="profile-settings" aria-label="Block account" title="Block account" onClick={block} disabled={busy}><UserRoundX size={18}/></button>}
          </div>
          <div className="profile-counts" aria-label="Profile statistics"><span><b>{profile.post_count}</b> posts</span>{(!profile.is_private || profile.relationship_status === 'accepted') ? <><button onClick={() => setListKind('followers')}><b>{profile.follower_count}</b> followers</button><button onClick={() => setListKind('following')}><b>{profile.following_count}</b> following</button></> : <><span><b>{profile.follower_count}</b> followers</span><span><b>{profile.following_count}</b> following</span></>}</div>
          <div className="profile-bio"><b>{profile.display_name}</b>{profile.bio && <p>{profile.bio}</p>}</div>
          <div className="profile-joined"><CalendarDays size={14}/> Joined {joined(profile.created_at)}</div>
        </div>
      </header>
      {profile.is_private && profile.relationship_status !== 'accepted' && profile.relationship_status !== 'self'
        ? <section className="private-profile-notice"><LockKeyhole size={23}/><b>This account is private.</b><span>Follow this account to see their photos and posts.</span></section>
        : <><div className="profile-grid-heading"><Grid3X3 size={17}/><span>POSTS</span></div>
          {posts.length === 0 && <section className="profile-empty"><span className="profile-empty-icon"><Grid3X3 size={25}/></span><h2>No posts yet</h2><p>This account has not shared any posts.</p></section>}
          {posts.length > 0 && <div className="profile-post-grid">{posts.map(post => <figure className="profile-post-tile" key={post.id}>{post.image ? <img src={post.image} alt={post.caption ? `Post by @${profile.username}: ${post.caption}` : `Image post by @${profile.username}`}/> : <span className="profile-image-missing">Image unavailable</span>}<figcaption><span>{post.caption || 'Image post'}</span><small>{post.time}</small></figcaption></figure>)}</div>}
        </>}
    </>}
    {listKind && profile && <SocialListModal userId={profile.id} kind={listKind} isOwnProfile={profile.id === currentUser.id} openProfile={onOpenProfile} onChanged={onChanged} onClose={() => setListKind('')}/>}
  </main>
}
