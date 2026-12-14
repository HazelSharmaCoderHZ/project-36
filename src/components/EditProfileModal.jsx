import { useEffect, useState } from 'react'
import { ImagePlus, X } from 'lucide-react'
import { authRequest, loadCurrentProfile } from '../authApi'
import Avatar from './Avatar'

const MAX_BYTES = 5 * 1024 * 1024

export default function EditProfileModal({ user, onClose, onSaved }) {
  const [displayName, setDisplayName] = useState(user.name)
  const [bio, setBio] = useState(user.bio || '')
  const [image, setImage] = useState(null)
  const [preview, setPreview] = useState('')
  const [removePicture, setRemovePicture] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!image) { setPreview(''); return undefined }
    const url = URL.createObjectURL(image)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [image])

  async function submit(event) {
    event.preventDefault()
    setError('')
    if (!displayName.trim()) { setError('Enter a display name.'); return }
    if (image && image.size > MAX_BYTES) { setError('Choose an image smaller than 5 MB.'); return }
    setBusy(true)
    try {
      await authRequest('/api/profile/me', {
        method: 'PATCH',
        body: { display_name: displayName, bio },
      })
      if (image) {
        const form = new FormData()
        form.append('file', image)
        await authRequest('/api/profile/picture', { method: 'PUT', body: form })
      } else if (removePicture) {
        await authRequest('/api/profile/picture', { method: 'DELETE' })
      }
      onSaved(await loadCurrentProfile())
    } catch (requestError) {
      setError(requestError.message || 'Could not save your profile. Try again.')
    } finally {
      setBusy(false)
    }
  }

  const avatar = preview || (removePicture ? null : user.avatar)

  return <div className="modal-backdrop profile-modal-backdrop" onMouseDown={event => event.target === event.currentTarget && !busy && onClose()}>
    <section className="profile-editor" role="dialog" aria-modal="true" aria-labelledby="edit-profile-title">
      <header className="profile-editor-header">
        <button aria-label="Close edit profile" onClick={onClose} disabled={busy}><X size={19}/></button>
        <h2 id="edit-profile-title">Edit profile</h2>
        <button className="profile-save" type="submit" form="profile-edit-form" disabled={busy}>{busy ? 'Saving…' : 'Save'}</button>
      </header>
      <form id="profile-edit-form" onSubmit={submit}>
        <div className="profile-picture-edit">
          <Avatar src={avatar} name={displayName || user.username} size="profile-editor-avatar"/>
          <div><b>@{user.username}</b><label className="profile-upload-link"><ImagePlus size={15}/> Change photo<input type="file" accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp" onChange={event => {
            const next = event.target.files?.[0]
            if (!next) return
            if (!['image/jpeg', 'image/png', 'image/webp'].includes(next.type)) { setError('Choose a JPEG, PNG, or WebP image.'); event.target.value = ''; return }
            setError(''); setImage(next); setRemovePicture(false)
          }}/></label>
          {(user.avatar || image) && <button type="button" className="profile-remove-photo" onClick={() => { setImage(null); setRemovePicture(true); setError('') }}>Remove photo</button>}</div>
        </div>
        <label htmlFor="profile-display-name">Display name</label>
        <input id="profile-display-name" value={displayName} maxLength={80} onChange={event => setDisplayName(event.target.value)} required/>
        <div className="profile-field-meta"><label htmlFor="profile-bio">Biography</label><small>{bio.length}/300</small></div>
        <textarea id="profile-bio" value={bio} maxLength={300} rows={4} onChange={event => setBio(event.target.value)} placeholder="Write a little about yourself"/>
        {error && <p className="profile-form-error" role="alert">{error}</p>}
        <p className="profile-editor-privacy">Your email and account details stay private. Profile photos are accessible only to your signed-in account in this phase.</p>
      </form>
    </section>
  </div>
}
