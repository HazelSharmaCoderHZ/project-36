import { useEffect, useRef, useState } from 'react'
import { LoaderCircle, Plus } from 'lucide-react'
import { demoPosts } from '../brand'
import { displayPostTime, getHomeFeed, loadPrivatePostImage } from '../postApi'
import { loadAuthorizedAvatar } from '../socialApi'
import Avatar from './Avatar'
import PostCard from './PostCard'

const PAGE_SIZE = 12

export default function Feed({ onCreate, onCommentPilot, currentUser, refreshKey, onPostChanged, previewMode, onPreviewModeChange, focusPostId, onFocusHandled }) {
  const [posts, setPosts] = useState([])
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(false)
  const [total, setTotal] = useState(0)
  const [error, setError] = useState('')
  const imageUrls = useRef(new Set())
  const avatarCache = useRef(new Map())

  useEffect(() => {
    if (!focusPostId || loading) return
    const target = document.querySelector(`[data-post-id="${focusPostId}"]`)
    if (!target && hasMore) { if (!loadingMore) loadMore(); return }
    const timer = window.setTimeout(() => {
      target?.scrollIntoView({ behavior: 'smooth', block: 'center' })
      onFocusHandled?.()
    }, 150)
    return () => window.clearTimeout(timer)
  }, [focusPostId, loading, posts, hasMore, loadingMore, onFocusHandled])

  async function hydratePost(post) {
    const image = await loadPrivatePostImage(post.image_url)
    let avatar = currentUser.id === post.author.id ? currentUser.avatar : null
    if (!avatar && currentUser.id !== post.author.id) {
      if (!avatarCache.current.has(post.author.id)) {
        avatarCache.current.set(post.author.id, loadAuthorizedAvatar(post.author.id).then(url => {
          if (url) imageUrls.current.add(url)
          return url
        }).catch(() => null))
      }
      avatar = await avatarCache.current.get(post.author.id)
    }
    return { ...post, image, name: post.author.display_name, handle: post.author.username, avatar, time: displayPostTime(post.created_at), preview: false }
  }

  useEffect(() => {
    let active = true
    for (const url of imageUrls.current) URL.revokeObjectURL(url)
    imageUrls.current.clear()
    avatarCache.current.clear()
    setPosts([])
    setLoading(true)
    setError('')
    getHomeFeed({ limit: PAGE_SIZE, offset: 0 })
      .then(async page => {
        const hydrated = await Promise.all(page.items.map(hydratePost))
        for (const post of hydrated) imageUrls.current.add(post.image)
        if (active) {
          setPosts(hydrated)
          setTotal(page.total)
          setHasMore(page.has_more)
        } else {
          for (const post of hydrated) URL.revokeObjectURL(post.image)
        }
      })
      .catch(requestError => { if (active) setError(requestError.message || 'Could not load your private feed.') })
      .finally(() => { if (active) setLoading(false) })
    return () => {
      active = false
      for (const url of imageUrls.current) URL.revokeObjectURL(url)
      imageUrls.current.clear()
      avatarCache.current.clear()
    }
  }, [refreshKey, currentUser.avatar, currentUser.id])

  async function loadMore() {
    setLoadingMore(true)
    setError('')
    try {
      const page = await getHomeFeed({ limit: PAGE_SIZE, offset: posts.length })
      const hydrated = await Promise.all(page.items.map(hydratePost))
      for (const post of hydrated) imageUrls.current.add(post.image)
      setPosts(existing => [...existing, ...hydrated])
      setHasMore(page.has_more)
      setTotal(page.total)
    } catch (requestError) {
      setError(requestError.message || 'Could not load more posts.')
    } finally {
      setLoadingMore(false)
    }
  }

  return <main className="feed">
    <header className="feed-heading">
      <div><small>YOUR ACCOUNT</small><h1>Home</h1></div>
      <button className="create-button" onClick={onCreate}><Plus size={17}/> Create</button>
    </header>
    <div className="feed-mode-tabs" role="group" aria-label="Feed mode">
      <button type="button" className={!previewMode ? 'selected' : ''} aria-pressed={!previewMode} onClick={() => onPreviewModeChange(false)}>Your feed</button>
      <button type="button" className={previewMode ? 'selected' : ''} aria-pressed={previewMode} onClick={() => onPreviewModeChange(true)}>Fictional preview</button>
    </div>

    {previewMode
      ? <>
          <div className="preview-disclosure">Fictional preview · synthetic posts and accounts · interactions are not saved</div>
          <div className="stories"><button onClick={onCreate}><span className="story-avatar add"><Avatar src={currentUser.avatar} name={currentUser.name}/></span><small>Your story</small></button>{demoPosts.map((post,index)=><button key={post.id} onClick={()=>document.getElementById(post.id)?.scrollIntoView({behavior:'smooth'})}><span className={'story-avatar ring ring-'+index}><Avatar src={post.avatar} name={post.name}/></span><small>{post.handle}</small></button>)}</div>
          <div className="feed-label"><b>Fictional examples</b><span/></div>
          {demoPosts.map(post=><div id={post.id} key={post.id}><PostCard post={{...post,preview:true,owned:false}} commentPilot={onCommentPilot}/></div>)}
        </>
      : <>
          <div className="private-feed-note">Posts from you and the people you follow.</div>
          {loading && <p className="feed-loading" role="status"><LoaderCircle className="spin" size={17}/> Loading your posts…</p>}
          {error && <p className="feed-error" role="alert">{error}</p>}
          {!loading && !error && posts.length === 0 && <section className="feed-empty"><div className="feed-empty-icon"><Plus size={24}/></div><h2>Your feed starts here</h2><p>Share an image and it will appear in your private feed.</p><button onClick={onCreate}>Create your first post</button></section>}
          {posts.map(post=><PostCard key={post.id} post={post} currentUser={currentUser} commentPilot={onCommentPilot} onChanged={onPostChanged}/>)}
          {!loading && posts.length > 0 && <p className="feed-count">Showing {posts.length} of {total} posts</p>}
          {hasMore && <button className="feed-load-more" onClick={loadMore} disabled={loadingMore}>{loadingMore ? 'Loading…' : 'Load more posts'}</button>}
        </>}
  </main>
}
