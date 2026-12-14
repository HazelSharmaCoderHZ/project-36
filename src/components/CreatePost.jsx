import { useEffect, useRef, useState } from 'react'
import { ImagePlus, Sparkles, X } from 'lucide-react'
import { authRequest } from '../authApi'
import Avatar from './Avatar'

const MAX_IMAGE_BYTES = 5 * 1024 * 1024
const MAX_CAPTION_LENGTH = 2200
const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp']

export default function CreatePost({ user, close, onPublished }) {
  const [caption, setCaption] = useState('')
  const [image, setImage] = useState(null)
  const [preview, setPreview] = useState('')
  const [busy, setBusy] = useState(false)
  const [published, setPublished] = useState(false)
  const [error, setError] = useState('')
  const input = useRef(null)

  useEffect(() => {
    if (!image) { setPreview(''); return undefined }
    const url = URL.createObjectURL(image)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [image])

  function selectImage(event) {
    const file = event.target.files?.[0]
    if (!file) return
    if (file.size > MAX_IMAGE_BYTES) {
      setError('Choose an image no larger than 5 MB.')
      event.target.value = ''
      return
    }
    if (file.type && !ACCEPTED_TYPES.includes(file.type)) {
      setError('Choose a JPEG, PNG, or WebP image.')
      event.target.value = ''
      return
    }
    setError('')
    setImage(file)
  }

  async function publish(event) {
    event.preventDefault()
    setError('')
    if (!image) { setError('Choose an image to publish.'); return }
    if (caption.length > MAX_CAPTION_LENGTH) { setError('Caption is too long.'); return }
    setBusy(true)
    try {
      const form = new FormData()
      form.append('file', image)
      form.append('caption', caption)
      await authRequest('/api/posts', { method: 'POST', body: form })
      setPublished(true)
      onPublished()
    } catch (requestError) {
      setError(requestError.message || 'Could not publish your post. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return <div className="modal-backdrop" onMouseDown={event => event.target === event.currentTarget && !busy && close()}>
    <section className="composer post-composer" role="dialog" aria-modal="true" aria-labelledby="compose-title">
      <header className="post-composer-header">
        <button aria-label="Close create post" onClick={close} disabled={busy}><X size={19}/></button>
        <h2 id="compose-title">Create a post</h2>
        <button className="accent-text" type="submit" form="create-post-form" disabled={busy || published || !image}>
          {busy ? 'Publishing…' : published ? 'Published' : 'Publish'}
        </button>
      </header>
      <form id="create-post-form" onSubmit={publish}>
        <div className="identity post-composer-author"><Avatar src={user.avatar} name={user.name}/><span><b>{user.handle}</b><small>Private to your account in this phase</small></span></div>
        {preview
          ? <div className="selected-post-image"><img src={preview} alt="Selected post preview"/><button type="button" aria-label="Remove selected image" onClick={() => { setImage(null); if (input.current) input.current.value = '' }}><X size={16}/></button></div>
          : <button className="post-image-picker" type="button" onClick={() => input.current?.click()}><span><ImagePlus size={26}/></span><b>Select an image</b><small>JPEG, PNG, or WebP · up to 5 MB</small></button>}
        <input ref={input} type="file" accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp" className="sr-only" onChange={selectImage}/>
        {image && <button type="button" className="replace-post-image" onClick={() => input.current?.click()}>Choose a different image</button>}
        <label htmlFor="post-caption" className="sr-only">Post caption</label>
        <textarea id="post-caption" maxLength={MAX_CAPTION_LENGTH} value={caption} onChange={event => setCaption(event.target.value)} placeholder="Write a caption…" disabled={published}/>
        <div className="composer-tools"><button type="button" onClick={() => input.current?.click()}><ImagePlus size={17}/> {image ? 'Change image' : 'Add image'}</button><small>{caption.length}/{MAX_CAPTION_LENGTH}</small></div>
        <section className="beforepost" aria-label="BeforePost placeholder">
          <div><Sparkles size={17}/><b>BeforePost</b><span>Planned</span></div>
          <p>Caption review will be added in a later phase. No text or image is sent to an AI service.</p>
          <button type="button" disabled>Preview guidance · coming later</button>
        </section>
        {error && <p className="create-post-error" role="alert">{error}</p>}
        {published && <p className="create-post-success" role="status">Your post is published in your private feed and profile.</p>}
        <div className="post-composer-footer"><button type="button" onClick={close}>{published ? 'Done' : 'Cancel'}</button><button type="submit" disabled={busy || published || !image}>{busy ? 'Publishing…' : published ? 'Published' : 'Publish post'}</button></div>
      </form>
    </section>
  </div>
}
