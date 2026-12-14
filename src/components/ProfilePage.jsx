import { useState } from 'react'
import { CalendarDays, Grid3X3, Settings2 } from 'lucide-react'
import Avatar from './Avatar'
import EditProfileModal from './EditProfileModal'

function joinedLabel(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Member'
  return new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' }).format(date)
}

export default function ProfilePage({ user, onProfileUpdated }) {
  const [editing, setEditing] = useState(false)
  const [notice, setNotice] = useState('')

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
          <button className="profile-settings" aria-label="Profile settings are not available yet" title="Settings are planned for a later phase"><Settings2 size={19}/></button>
        </div>
        <div className="profile-counts" aria-label="Profile statistics">
          <span><b>{user.post_count}</b> posts</span>
          <span><b>{user.follower_count}</b> followers</span>
          <span><b>{user.following_count}</b> following</span>
        </div>
        <div className="profile-bio"><b>{user.name}</b>{user.bio && <p>{user.bio}</p>}</div>
        <div className="profile-joined"><CalendarDays size={14}/> Joined {joinedLabel(user.created_at)}</div>
      </div>
    </header>
    {notice && <p className="profile-success" role="status">{notice}</p>}
    <div className="profile-grid-heading"><Grid3X3 size={17}/><span>POSTS</span></div>
    {user.post_count === 0
      ? <section className="profile-empty" aria-label="No posts yet">
          <span className="profile-empty-icon"><Grid3X3 size={25}/></span>
          <h2>No posts yet</h2>
          <p>Photos you share will appear here.</p>
        </section>
      : <section className="profile-empty"><h2>Your post grid is being prepared</h2><p>Post browsing will be available in a later phase.</p></section>}
    {editing && <EditProfileModal user={user} onClose={() => setEditing(false)} onSaved={saveProfile}/>}
  </main>
}
