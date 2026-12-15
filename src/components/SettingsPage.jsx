import { useEffect, useState } from 'react'
import { Ban, Eye, EyeOff, LoaderCircle, LogOut, MessageCircle, UserRound } from 'lucide-react'
import { authRequest } from '../authApi'
import { getBlockedAccounts } from '../socialApi'
import Avatar from './Avatar'

export default function SettingsPage({ onEditProfile, onNavigate, onLogout }) {
  const [settings, setSettings] = useState(null)
  const [blocked, setBlocked] = useState([])
  const [blocksHasMore, setBlocksHasMore] = useState(false)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    Promise.all([authRequest('/api/settings/privacy'), getBlockedAccounts()])
      .then(([privacy, blockedPage]) => { if (active) { setSettings(privacy); setBlocked(blockedPage.items); setBlocksHasMore(blockedPage.has_more) } })
      .catch(err => { if (active) setError(err.message || 'Could not load settings.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  async function update(patch) {
    if (patch.is_private === false && settings?.is_private && !window.confirm('Make your account public? Any signed-in user in this local Vibly environment will be able to see your posts. Existing pending follow requests will be accepted.')) return
    setSaving(true); setError(''); setNotice('')
    try {
      const updated = await authRequest('/api/settings/privacy', { method: 'PATCH', body: patch })
      setSettings(updated); setNotice('Your settings have been saved.')
    } catch (err) { setError(err.message || 'Could not save this setting.') }
    finally { setSaving(false) }
  }

  async function unblock(account) {
    setSaving(true); setError('')
    try {
      await authRequest(`/api/social/users/${account.id}/block`, { method: 'DELETE' })
      setBlocked(current => current.filter(row => row.id !== account.id))
      setNotice(`@${account.username} has been unblocked.`)
    } catch (err) { setError(err.message || 'Could not unblock this account.') }
    finally { setSaving(false) }
  }

  async function loadMoreBlocked() {
    setSaving(true); setError('')
    try {
      const page = await getBlockedAccounts({ offset: blocked.length })
      setBlocked(current => [...current, ...page.items]); setBlocksHasMore(page.has_more)
    } catch (err) { setError(err.message || 'Could not load blocked accounts.') }
    finally { setSaving(false) }
  }

  return <main className="settings-page">
    <header className="feed-heading"><div><small>ACCOUNT</small><h1>Settings</h1></div></header>
    {error && <p className="settings-error" role="alert">{error}</p>}
    {notice && <p className="settings-notice" role="status">{notice}</p>}
    {loading ? <p className="settings-muted"><LoaderCircle className="spin" size={16}/> Loading settings…</p> : <>
      <section className="settings-section"><h2>Account</h2>
        <button className="settings-link" onClick={onEditProfile}><UserRound/><span><b>Edit profile</b><small>Change your name, biography, and profile picture.</small></span><span>›</span></button>
        <label className="settings-row settings-select"><span className="settings-row-icon">{settings?.is_private ? <EyeOff/> : <Eye/>}</span><span><b>Private account</b><small>{settings?.is_private ? 'Only approved followers can see your posts.' : 'Signed-in users in this local app can see your posts.'}{settings?.can_make_public ? '' : ' Public accounts are unavailable in this environment.'}</small></span><input aria-label="Private account" type="checkbox" checked={settings?.is_private ?? true} disabled={saving || (!settings?.can_make_public && settings?.is_private)} onChange={event => update({ is_private: event.target.checked })}/></label>
        <label className="settings-row settings-select"><MessageCircle/><span><b>Comments</b><small>Choose who can comment on your posts.</small></span><select value={settings?.comment_permission ?? 'followers'} disabled={saving} onChange={event => update({ comment_permission: event.target.value })}><option value="followers">Approved followers</option><option value="no_one">No one</option></select></label>
      </section>
      <section className="settings-section"><h2>Privacy</h2>
        <div className="settings-row"><Ban/><span><b>Blocked accounts</b><small>Blocked accounts cannot see or interact with your content.</small></span></div>
        {blocked.length === 0 && <p className="settings-muted">You have no blocked accounts.</p>}
        {blocked.map(account => <div className="social-account-row" key={account.id}><span className="social-account-identity"><Avatar name={account.display_name}/><span><b>{account.username}</b><small>{account.display_name}</small></span></span><button className="quiet-button" disabled={saving} onClick={() => unblock(account)}>Unblock</button></div>)}
        {blocksHasMore && <button className="feed-load-more" disabled={saving} onClick={loadMoreBlocked}>{saving ? 'Loading…' : 'Load more blocked accounts'}</button>}
      </section>
      <section className="settings-section"><h2>Activity</h2><button className="settings-link" onClick={() => onNavigate('Notifications')}><MessageCircle/><span><b>Follow requests</b><small>Review requests waiting for your response.</small></span><span>›</span></button></section>
      <button className="settings-link settings-logout" onClick={onLogout}><LogOut/><span><b>Log out</b><small>End your session on this device.</small></span><span>›</span></button>
    </>}
  </main>
}
