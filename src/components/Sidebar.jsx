import { Bookmark, Compass, Heart, House, MessageCircle, PlusSquare, Search, Settings, Bell, LogOut } from 'lucide-react'
import Avatar from './Avatar'

const items = [['Home', House], ['Search', Search], ['Explore', Compass], ['Notifications', Bell], ['Create', PlusSquare], ['Saved', Bookmark], ['Profile', null], ['CommentPilot', MessageCircle]]

export default function Sidebar({ active, navigate, create, user, logout, unreadCount = 0 }) {
  return <aside className="sidebar">
    <a className="wordmark" href="#home" onClick={event => { event.preventDefault(); navigate('Home') }}><b>v</b> Vibly</a>
    <nav className="sidebar-nav" aria-label="Main navigation">{items.map(([label, Icon]) => <button key={label} className={active === label ? 'active' : ''} onClick={() => label === 'Create' ? create() : navigate(label)}>
      {label === 'Profile' ? <Avatar src={user.avatar} name={user.name} size="nav"/> : <Icon size={20}/>}
      <span>{label}</span>{label === 'CommentPilot' && <small>AI</small>}{label === 'Notifications' && unreadCount > 0 && <i className="nav-badge">{unreadCount > 99 ? '99+' : unreadCount}</i>}
    </button>)}</nav>
    <div className="sidebar-footer">
      <button className={active === 'Settings' ? 'active' : ''} onClick={() => navigate('Settings')}><Settings size={20}/><span>Settings</span></button>
      <button onClick={logout}><LogOut size={20}/><span>Log out</span></button>
      <p className="tagline">Share better.<br/>Connect smarter.</p>
    </div>
  </aside>
}
