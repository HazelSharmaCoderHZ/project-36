import { useEffect, useState } from 'react'
import { X } from 'lucide-react'
import { authRequest } from '../authApi'
import { getAccountList } from '../socialApi'
import Avatar from './Avatar'

export default function SocialListModal({ userId, kind, isOwnProfile, openProfile, onClose, onChanged }) {
  const [page, setPage] = useState(null)
  const [error, setError] = useState('')
  const [busyId, setBusyId] = useState(null)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(false)
  useEffect(() => {
    let active = true
    getAccountList(userId, kind).then(data => { if (active) { setPage(data); setHasMore(data.has_more) } }).catch(requestError => { if (active) setError(requestError.message) })
    return () => { active = false }
  }, [userId, kind])
  async function loadMore() {
    if (!page || loadingMore) return
    setLoadingMore(true); setError('')
    try {
      const next = await getAccountList(userId, kind, { offset: page.items.length })
      setPage(current => ({ ...current, items: [...current.items, ...next.items] }))
      setHasMore(next.has_more)
    } catch (requestError) { setError(requestError.message) }
    finally { setLoadingMore(false) }
  }
  async function removeFollower(account) {
    setBusyId(account.id)
    setError('')
    try {
      await authRequest(`/api/social/followers/${account.id}`, { method: 'DELETE' })
      setPage(current => ({ ...current, items: current.items.filter(item => item.id !== account.id), total: current.total - 1 }))
      onChanged()
    } catch (requestError) { setError(requestError.message) }
    finally { setBusyId(null) }
  }
  return <div className="modal-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) onClose() }}>
    <section className="social-modal" role="dialog" aria-modal="true" aria-label={kind}>
      <header><h2>{kind === 'followers' ? 'Followers' : 'Following'}</h2><button aria-label="Close" onClick={onClose}><X size={19}/></button></header>
      {error && <p className="social-error" role="alert">{error}</p>}
      {!page && !error && <p className="social-muted">Loading…</p>}
      {page?.items.length === 0 && <p className="social-muted">No {kind} yet.</p>}
      {page?.items.map(account => <div className="social-account-row" key={account.id}>
        <button className="social-account-identity" onClick={() => { onClose(); openProfile(account.id) }}><Avatar name={account.display_name}/><span><b>{account.username}</b><small>{account.display_name}</small></span></button>
        {isOwnProfile && kind === 'followers' && <button className="quiet-button" disabled={busyId === account.id} onClick={() => removeFollower(account)}>{busyId === account.id ? 'Removing…' : 'Remove'}</button>}
      </div>)}
      {hasMore && <button className="feed-load-more" onClick={loadMore} disabled={loadingMore}>{loadingMore ? 'Loading…' : 'Load more'}</button>}
    </section>
  </div>
}
