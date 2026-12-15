import { useCallback, useEffect, useState } from 'react'
import { brand, suggestedUsers } from './brand'
import { API_BASE, authRequest, loadCurrentProfile } from './authApi'
import AuthPage from './components/AuthPage'
import Sidebar from './components/Sidebar'
import MobileNavigation from './components/MobileNavigation'
import Feed from './components/Feed'
import SuggestedUsers from './components/SuggestedUsers'
import CreatePost from './components/CreatePost'
import DevStatus from './components/DevStatus'
import Avatar from './components/Avatar'
import ProfilePage from './components/ProfilePage'
import SocialPage from './components/SocialPage'
import AccountProfilePage from './components/AccountProfilePage'
import SettingsPage from './components/SettingsPage'
import NotificationsPage from './components/NotificationsPage'
import { Home, Search, Settings, LogOut } from "lucide-react";
import './styles.css'

function App() {
  const [user, setUser] = useState(null)
  const [checkingSession, setCheckingSession] = useState(true)
  const [serviceError, setServiceError] = useState('')
  const [active, setActive] = useState('Home')
  const [demoPreview, setDemoPreview] = useState(false)
  const [creating, setCreating] = useState(false)
  const [postRefreshKey, setPostRefreshKey] = useState(0)
  const [notice, setNotice] = useState('')
  const [path, setPath] = useState(window.location.pathname)
  const [viewedProfileId, setViewedProfileId] = useState(null)
  const [openProfileEditor, setOpenProfileEditor] = useState(false)
  const [unreadCount, setUnreadCount] = useState(0)
  const [focusPostId, setFocusPostId] = useState(null)

  const installUser = useCallback((nextUser) => {
    setUser(previous => {
      if (previous?.avatar?.startsWith('blob:')) URL.revokeObjectURL(previous.avatar)
      return nextUser
    })
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    fetch(`${API_BASE}/api/auth/me`, { credentials: 'include', signal: controller.signal })
      .then(async response => {
        if (response.status === 401) return null
        if (!response.ok) throw new Error('Could not restore your session. Check the API connection.')
        return response.json()
      })
      .then(async data => {
        if (data) installUser(await loadCurrentProfile())
      })
      .catch(error => { if (error.name !== 'AbortError') setServiceError(error.message) })
      .finally(() => setCheckingSession(false))
    const onPopState = () => setPath(window.location.pathname)
    window.addEventListener('popstate', onPopState)
    return () => { controller.abort(); window.removeEventListener('popstate', onPopState) }
  }, [installUser])

  useEffect(() => () => {
    if (user?.avatar?.startsWith('blob:')) URL.revokeObjectURL(user.avatar)
  }, [user])

  const navigateAuth = useCallback((mode) => {
    const destination = mode === 'register' ? '/register' : '/login'
    window.history.pushState({}, '', destination)
    setPath(destination)
    setServiceError('')
  }, [])

  const authenticated = useCallback(async (nextUser) => {
    try {
      installUser(await loadCurrentProfile())
      window.history.replaceState({}, '', '/')
      setPath('/')
      setServiceError('')
    } catch (error) {
      setServiceError(error.message)
      throw error
    }
  }, [installUser])

  const refreshPostData = useCallback(() => {
    setPostRefreshKey(value => value + 1)
    loadCurrentProfile().then(installUser).catch(error => setServiceError(error.message))
  }, [installUser])

  const refreshUnreadCount = useCallback(() => {
    authRequest('/api/notifications/unread-count').then(result => setUnreadCount(result.count)).catch(() => {})
  }, [])

  useEffect(() => {
    if (!user) return undefined
    refreshUnreadCount()
    const timer = window.setInterval(refreshUnreadCount, 15000)
    return () => window.clearInterval(timer)
  }, [user?.id, refreshUnreadCount])

  async function logout() {
    try {
      await authRequest('/api/auth/logout', { method: 'POST' })
      installUser(null)
      setCreating(false)
      setActive('Home')
      setDemoPreview(false)
      setNotice('')
      setUnreadCount(0)
      navigateAuth('login')
    } catch (error) {
      setNotice(error.message || 'Could not log out. Please try again.')
    }
  }

  function navigatePreview(page) {
    if (page === 'Profile') setViewedProfileId(null)
    if (page === 'Home') setViewedProfileId(null)
    setActive(page)
    setNotice(['Home', 'Profile', 'Search', 'Settings', 'Notifications'].includes(page) ? '' : `${page} is planned for a later phase.`)
  }

  function openProfile(userId) {
    setViewedProfileId(userId === user.id ? null : userId)
    setActive('Profile')
    setNotice('')
  }

  function pilot(post) {
    setNotice(post.preview ? `CommentPilot is a fictional preview entry for @${post.handle}. No AI analysis was generated.` : 'CommentPilot is planned. No analysis was generated and no post content was sent to an AI service.')
  }

  function openNotifiedPost(postId) {
    setDemoPreview(false)
    setFocusPostId(postId)
    setActive('Home')
    setViewedProfileId(null)
  }

  if (checkingSession) return <main className="session-loading" aria-live="polite"><span className="auth-spinner"/> Restoring your Vibly session…</main>
  if (!user) {
    const mode = path === '/register' ? 'register' : 'login'
    return <AuthPage mode={mode} onAuthenticated={authenticated} navigate={navigateAuth} serviceError={serviceError}/>
  }

  return <div className="app-shell" style={{ '--accent': brand.colors.accent, '--soft': brand.colors.secondary, '--page': brand.colors.background, '--ink': brand.colors.text }}>
    <Sidebar active={active} navigate={navigatePreview} create={() => setCreating(true)} user={user} logout={logout} unreadCount={unreadCount}/>
    <header className="mobile-header"><span className="mobile-wordmark"><i>v</i>{brand.name}</span><div><button aria-label="Search accounts" onClick={() => navigatePreview('Search')}><Search/></button><button aria-label="Settings" onClick={() => navigatePreview('Settings')}><Settings/></button><button aria-label="Log out" onClick={logout}><LogOut/></button></div></header>
    <div className="workspace"><div className="mobile-tagline">{brand.tagline}</div><div className="layout">
      {active === 'Settings'
        ? <SettingsPage onEditProfile={() => { setViewedProfileId(null); setOpenProfileEditor(true); setActive('Profile') }} onNavigate={navigatePreview} onLogout={logout}/>
        : active === 'Notifications'
          ? <NotificationsPage unreadCount={unreadCount} onUnreadChanged={refreshUnreadCount} openProfile={openProfile} openPost={openNotifiedPost}/>
        : active === 'Search'
        ? <SocialPage openProfile={openProfile} onChanged={refreshPostData}/>
        : active === 'Profile' && viewedProfileId
          ? <AccountProfilePage key={viewedProfileId} userId={viewedProfileId} currentUser={user} onBack={() => { setViewedProfileId(null); setActive('Search') }} onChanged={refreshPostData} onOpenProfile={openProfile}/>
          : active === 'Profile'
            ? <ProfilePage user={user} onProfileUpdated={installUser} refreshKey={postRefreshKey} onChanged={refreshPostData} openProfile={openProfile} openEditor={openProfileEditor} onEditorOpened={() => setOpenProfileEditor(false)}/>
            : <Feed onCreate={() => setCreating(true)} onCommentPilot={pilot} currentUser={user} refreshKey={postRefreshKey} onPostChanged={refreshPostData} previewMode={demoPreview} onPreviewModeChange={setDemoPreview} focusPostId={focusPostId} onFocusHandled={() => setFocusPostId(null)}/>}
      <aside className="right-rail"><div className="current-user"><button className="identity" onClick={() => navigatePreview('Profile')}><Avatar src={user.avatar} name={user.name}/><span><b>{user.handle}</b><small>{user.name}</small></span></button></div>
        {active === 'Home' && demoPreview
          ? <><SuggestedUsers users={suggestedUsers} navigate={navigatePreview}/><p className="rail-note">Fictional preview accounts and sample posts. No live discovery is enabled.</p></>
          : active === 'Home' ? <p className="rail-note">Posts from you and the people you follow.</p> : null}
      </aside>
    </div></div>
    <DevStatus/><MobileNavigation active={active} navigate={navigatePreview} create={() => setCreating(true)} unreadCount={unreadCount}/>
    {notice && <div className="preview-banner" role="status"><span>{notice}</span><button onClick={() => setNotice('')}>Dismiss</button></div>}
    {creating && <CreatePost user={user} close={() => setCreating(false)} onPublished={refreshPostData}/>}
  </div>
}

export default App
