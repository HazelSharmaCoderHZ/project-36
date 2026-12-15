import { Bell, House, PlusSquare, Search, UserRound } from 'lucide-react'

export default function MobileNavigation({ active, navigate, create, unreadCount = 0 }) {
  const items = [['Home', House], ['Search', Search], ['Create', PlusSquare], ['Notifications', Bell], ['Profile', UserRound]]
  return <nav className="mobile-nav" aria-label="Mobile navigation">{items.map(([name, Icon]) => <button key={name} aria-label={name} className={active === name ? 'active' : ''} onClick={() => name === 'Create' ? create() : navigate(name)}>
    <Icon size={22}/>{name === 'Notifications' && unreadCount > 0 && <i className="nav-badge mobile-badge">{unreadCount > 9 ? '9+' : unreadCount}</i>}
  </button>)}</nav>
}
