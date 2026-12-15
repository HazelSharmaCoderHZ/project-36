import { useEffect, useState } from 'react'
import { LoaderCircle, Search, UserRound } from 'lucide-react'
import { authRequest } from '../authApi'
import Avatar from './Avatar'
import { searchAccounts } from '../socialApi'

export default function SocialPage({ openProfile }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [total, setTotal] = useState(0)
  const [hasMore, setHasMore] = useState(false)
  const [loading, setLoading] = useState(false)
  const [busyId, setBusyId] = useState(null)
  const [error, setError] = useState('')
  const [searched, setSearched] = useState(false)

  useEffect(() => {
    const term = query.trim()
    if (term.length < 2) { setResults([]); setTotal(0); setHasMore(false); setSearched(false); setError(''); return }
    let active = true
    const timer = window.setTimeout(async () => {
      setLoading(true); setError('')
      try {
        const page = await searchAccounts(term)
        if (active) { setResults(page.items); setTotal(page.total); setHasMore(page.has_more); setSearched(true) }
      } catch (err) { if (active) { setError(err.message); setResults([]); setTotal(0); setHasMore(false); setSearched(true) } }
      finally { if (active) setLoading(false) }
    }, 300)
    return () => { active = false; window.clearTimeout(timer) }
  }, [query])

  async function loadMore() {
    setLoading(true); setError('')
    try {
      const page = await searchAccounts(query.trim(), { offset: results.length })
      setResults(current => [...current, ...page.items]); setTotal(page.total); setHasMore(page.has_more)
    } catch (err) { setError(err.message) }
    finally { setLoading(false) }
  }

  async function toggleFollow(account) {
    setBusyId(account.id); setError('')
    try {
      const response = await authRequest(`/api/social/follows/${account.id}`, { method: account.relationship_status === 'none' ? 'PUT' : 'DELETE' })
      setResults(rows => rows.map(row => row.id === account.id ? { ...row, relationship_status: response.state } : row))
    } catch (err) { setError(err.message || 'Could not update this follow.') }
    finally { setBusyId(null) }
  }

  function followLabel(account) {
    if (account.relationship_status === 'accepted') return 'Following'
    if (account.relationship_status === 'pending') return 'Requested'
    return 'Follow'
  }

  return <main className="social-page">
    <header className="feed-heading"><div><small>PEOPLE</small><h1>Search</h1></div></header>
    <form className="account-search" onSubmit={event => event.preventDefault()}>
      <Search size={18}/><label className="sr-only" htmlFor="account-search">Find accounts</label>
      <input id="account-search" value={query} onChange={event => setQuery(event.target.value)} maxLength={40} placeholder="Search people" autoComplete="off"/>
      {loading && <LoaderCircle className="spin" size={17}/>}
    </form>
    {error && <p className="social-error" role="alert">{error}</p>}
    {!query.trim() && <p className="social-muted">Find people by username or name.</p>}
    {query.trim().length === 1 && <p className="social-muted">Type at least two characters to search.</p>}
    {searched && !loading && results.length === 0 && !error && <p className="social-muted">No accounts found. Check the spelling and try again.</p>}
    {results.map(account => <div className="social-account-row" key={account.id}>
      <button className="social-account-identity" onClick={() => openProfile(account.id)}><Avatar name={account.display_name}/><span><b>{account.username}</b><small>{account.display_name}</small></span></button>
      <button className={account.relationship_status === 'none' ? 'follow-action' : 'quiet-button'} disabled={busyId === account.id} onClick={() => toggleFollow(account)}>{busyId === account.id ? 'Saving…' : followLabel(account)}</button>
    </div>)}
    {total > 0 && <small className="social-muted">{results.length} of {total} accounts</small>}
    {hasMore && <button className="feed-load-more" onClick={loadMore} disabled={loading}>{loading ? 'Loading…' : 'Load more'}</button>}
    {searched && results.length === 0 && !error && <div className="search-empty-icon"><UserRound size={24}/></div>}
  </main>
}
