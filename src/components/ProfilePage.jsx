import { useEffect, useRef, useState } from 'react'
import { CalendarDays, Grid3X3, LoaderCircle } from 'lucide-react'
import { displayPostTime, getCurrentPosts, loadPrivatePostImage } from '../postApi'
import Avatar from './Avatar'
import EditProfileModal from './EditProfileModal'
import SocialListModal from './SocialListModal'

const PAGE_SIZE = 50

function joinedLabel(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Member'
  return new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' }).format(date)
}

export default function ProfilePage({ user, onProfileUpdated, refreshKey, onChanged, openProfile, openEditor = false, onEditorOpened }) {
  const [editing, setEditing] = useState(false)
  const [notice, setNotice] = useState('')
  const [posts, setPosts] = useState([])
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(false)
  const [error, setError] = useState('')
  const [listKind, setListKind] = useState('')
  const imageUrls = useRef(new Set())

  useEffect(() => { if (openEditor) { setNotice(''); setEditing(true); onEditorOpened?.() } }, [openEditor, onEditorOpened])

  useEffect(() => {
    let active = true
    for (const url of imageUrls.current) URL.revokeObjectURL(url)
    imageUrls.current.clear()
    setPosts([])
    setLoading(true)
    setError('')
    getCurrentPosts({ limit: PAGE_SIZE, offset: 0 })
      .then(async page => {
        const hydrated = await Promise.all(page.items.map(async post => {
          try {
            const image = await loadPrivatePostImage(post.image_url)
            imageUrls.current.add(image)
            return { ...post, image, time: displayPostTime(post.created_at) }
          } catch {
            return { ...post, image: '' }
          }
        }))
        if (active) {
          setPosts(hydrated)
          setHasMore(page.has_more)
        } else {
          for (const post of hydrated) if (post.image) URL.revokeObjectURL(post.image)
        }
      })
      .catch(requestError => { if (active) setError(requestError.message || 'Could not load your post grid.') })
      .finally(() => { if (active) setLoading(false) })
    return () => {
      active = false
      for (const url of imageUrls.current) URL.revokeObjectURL(url)
      imageUrls.current.clear()
    }
  }, [refreshKey])

  async function loadMore() {
    setLoadingMore(true)
    try {
      const page = await getCurrentPosts({ limit: PAGE_SIZE, offset: posts.length })
      const hydrated = await Promise.all(page.items.map(async post => {
        try {
          const image = await loadPrivatePostImage(post.image_url)
          imageUrls.current.add(image)
          return { ...post, image, time: displayPostTime(post.created_at) }
        } catch {
          return { ...post, image: '' }
        }
      }))
      setPosts(existing => [...existing, ...hydrated])
      setHasMore(page.has_more)
    } catch (requestError) {
      setError(requestError.message || 'Could not load more posts.')
    } finally {
      setLoadingMore(false)
    }
  }

  function saveProfile(updated) {
    onProfileUpdated(updated)
    setEditing(false)
    setNotice('Your profile was updated.')
  }

  return <main className="profile-page" aria-labelledby="profile-title">
    <header className="profile-summary">
      <Avatar src={user.avatar} name={user.name} size="profile-avatar"/>
      <div className="profile-details">
        <div className="profile-title-row">
          <h1 id="profile-title">{user.username}</h1>
          <button className="profile-edit-button" onClick={() => { setNotice(''); setEditing(true) }}>Edit profile</button>
        </div>
        <div className="profile-counts" aria-label="Profile statistics">
          <span><b>{user.post_count}</b> posts</span>
          <button onClick={() => setListKind('followers')}><b>{user.follower_count}</b> followers</button>
          <button onClick={() => setListKind('following')}><b>{user.following_count}</b> following</button>
        </div>
        <div className="profile-bio"><b>{user.name}</b>{user.bio && <p>{user.bio}</p>}</div>
        <div className="profile-joined"><CalendarDays size={14}/> Joined {joinedLabel(user.created_at)}</div>
      </div>
    </header>
    {notice && <p className="profile-success" role="status">{notice}</p>}
    <div className="profile-grid-heading"><Grid3X3 size={17}/><span>POSTS</span></div>
    {loading && <p className="profile-grid-state" role="status"><LoaderCircle className="spin" size={17}/> Loading your posts…</p>}
    {error && <p className="profile-grid-error" role="alert">{error}</p>}
    {!loading && !error && posts.length === 0 && <section className="profile-empty" aria-label="No posts yet">
      <span className="profile-empty-icon"><Grid3X3 size={25}/></span>
      <h2>No posts yet</h2>
      <p>Photos you share will appear here.</p>
    </section>}
    {posts.length > 0 && <div className="profile-post-grid">{posts.map(post=><figure className="profile-post-tile" key={post.id}>
      {post.image ? <img src={post.image} alt={post.caption ? `Your post: ${post.caption}` : 'Your image post'}/> : <span className="profile-image-missing">Image unavailable</span>}
      <figcaption><span>{post.caption || 'Image post'}</span><small>{post.time}</small></figcaption>
    </figure>)}</div>}
    {hasMore && <button className="feed-load-more" onClick={loadMore} disabled={loadingMore}>{loadingMore ? 'Loading…' : 'Load more posts'}</button>}
    {editing && <EditProfileModal user={user} onClose={() => setEditing(false)} onSaved={saveProfile}/>}
    {listKind && <SocialListModal userId={user.id} kind={listKind} isOwnProfile openProfile={openProfile} onChanged={onChanged} onClose={() => setListKind('')}/>}
  </main>
}
