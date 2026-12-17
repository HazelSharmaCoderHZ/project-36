import { useEffect, useRef, useState } from 'react'
import { ImagePlus, LoaderCircle, Sparkles, X } from 'lucide-react'
import { authRequest } from '../authApi'
import { createBeforePostRequestSequence } from '../beforePostRequest'
import Avatar from './Avatar'

const MAX_IMAGE_BYTES = 5 * 1024 * 1024
const MAX_CAPTION_LENGTH = 2200
const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const SCORE_LABELS = [
  ['positive', 'Positive'],
  ['neutral', 'Neutral'],
  ['negative', 'Negative'],
]

function writingSuggestions(value) {
  const suggestions = []
  if (value.length > 500) suggestions.push('A long caption may be easier to read with paragraph breaks.')
  if (/!{3,}/.test(value)) suggestions.push('Several exclamation marks can make a sentence feel especially emphatic.')
  if (value.includes('?')) suggestions.push('A question is one way to invite a conversation.')
  return suggestions
}

export default function CreatePost({ user, close, onPublished }) {
  const [caption, setCaption] = useState('')
  const [image, setImage] = useState(null)
  const [preview, setPreview] = useState('')
  const [busy, setBusy] = useState(false)
  const [published, setPublished] = useState(false)
  const [error, setError] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [analysisError, setAnalysisError] = useState('')
  const [analyzing, setAnalyzing] = useState(false)
  const requestSequence = useRef(null)
  const dialog = useRef(null)
  const closeButton = useRef(null)
  const closeRef = useRef(close)
  const busyRef = useRef(busy)
  closeRef.current = close
  busyRef.current = busy
  if (!requestSequence.current) requestSequence.current = createBeforePostRequestSequence()
  const input = useRef(null)

  useEffect(() => {
    if (!image) { setPreview(''); return undefined }
    const url = URL.createObjectURL(image)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [image])

  useEffect(() => {
    const previouslyFocused = document.activeElement
    closeButton.current?.focus()
    function handleDialogKeys(event) {
      if (event.key === 'Escape' && !busyRef.current) {
        event.preventDefault()
        closeRef.current()
        return
      }
      if (event.key !== 'Tab') return
      const focusable = dialog.current?.querySelectorAll(
        'button:not(:disabled), textarea:not(:disabled), input:not(:disabled), [href], [tabindex]:not([tabindex="-1"])',
      )
      if (!focusable?.length) return
      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }
    document.addEventListener('keydown', handleDialogKeys)
    return () => {
      requestSequence.current.invalidate()
      document.removeEventListener('keydown', handleDialogKeys)
      if (previouslyFocused instanceof HTMLElement && previouslyFocused.isConnected) previouslyFocused.focus()
    }
  }, [])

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

  function changeCaption(event) {
    requestSequence.current.invalidate()
    setCaption(event.target.value)
    setAnalysis(null)
    setAnalysisError('')
    setAnalyzing(false)
  }

  async function analyzeCaption() {
    setAnalysisError('')
    if (!caption.trim()) {
      setAnalysis(null)
      setAnalysisError('Write a caption before analyzing it.')
      return
    }
    if (caption.length > MAX_CAPTION_LENGTH) {
      setAnalysis(null)
      setAnalysisError(`Caption must be ${MAX_CAPTION_LENGTH} characters or fewer.`)
      return
    }
    const currentRequest = requestSequence.current.begin()
    setAnalysis(null)
    setAnalyzing(true)
    try {
      const result = await authRequest('/api/beforepost/analyze', {
        method: 'POST',
        body: { caption },
      })
      if (requestSequence.current.isCurrent(currentRequest)) setAnalysis(result)
    } catch (requestError) {
      if (requestSequence.current.isCurrent(currentRequest)) {
        setAnalysisError(requestError.message || 'Caption analysis is unavailable. Please try again.')
      }
    } finally {
      if (requestSequence.current.isCurrent(currentRequest)) setAnalyzing(false)
    }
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

  const suggestions = analysis ? writingSuggestions(caption) : []

  return <div className="modal-backdrop" onMouseDown={event => event.target === event.currentTarget && !busy && close()}>
    <section ref={dialog} className="composer post-composer" role="dialog" aria-modal="true" aria-labelledby="compose-title">
      <header className="post-composer-header">
        <button ref={closeButton} aria-label="Close create post" onClick={close} disabled={busy}><X size={19}/></button>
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
        <textarea id="post-caption" aria-describedby="caption-counter" maxLength={MAX_CAPTION_LENGTH} value={caption} onChange={changeCaption} placeholder="Write a caption…" disabled={published}/>
        <div className="composer-tools"><button type="button" onClick={() => input.current?.click()}><ImagePlus size={17}/> {image ? 'Change image' : 'Add image'}</button><small id="caption-counter">{caption.length}/{MAX_CAPTION_LENGTH}</small></div>

        <section className="beforepost" aria-labelledby="beforepost-title" aria-busy={analyzing}>
          <div className="beforepost-heading"><Sparkles size={17}/><b id="beforepost-title">BeforePost</b><span>Private preview</span></div>
          <p>Review sentiment cues in your caption before you decide whether to publish. Caption text is analyzed locally by Vibly and is not saved by this preview.</p>
          <button className="beforepost-analyze" type="button" onClick={analyzeCaption} disabled={analyzing || published || !caption.trim()}>
            {analyzing ? <><LoaderCircle size={15} className="beforepost-spinner"/> Analyzing caption…</> : 'Analyze caption'}
          </button>
          {!caption.trim() && <p className="beforepost-empty-hint">Add a caption to enable sentiment preview.</p>}
          {analysisError && <p className="beforepost-error" role="alert">{analysisError}</p>}
          {analysis && <div className="beforepost-result" aria-live="polite" aria-atomic="true">
            <div className="beforepost-result-title"><span>Sentiment cue</span><strong className={`sentiment-label sentiment-${analysis.label}`}>{analysis.label}</strong></div>
            <p className="beforepost-explanation">{analysis.explanation}</p>
            <div className="beforepost-score-list" role="group" aria-label="VADER score components; values are not probabilities">
              {SCORE_LABELS.map(([key, label]) => <div className="beforepost-score" key={key}>
                <span>{label}</span><span className="beforepost-score-track" aria-hidden="true"><i style={{ width: `${Math.round(analysis.scores[key] * 100)}%` }}/></span>
                <output aria-label={`${label} score`}>{analysis.scores[key].toFixed(3)}</output>
              </div>)}
            </div>
            <small className="beforepost-engine">VADER {analysis.engine_version} · score components (0–1), not probabilities</small>
            {suggestions.length > 0 && <div className="beforepost-suggestions"><b>Optional writing checks</b><ul>{suggestions.map(suggestion => <li key={suggestion}>{suggestion}</li>)}</ul><small>Suggestions are simple writing heuristics, not generated text.</small></div>}
          </div>}
          <p className="beforepost-publish-note">This is automated text analysis, not a guaranteed reader reaction. You can publish normally without using BeforePost.</p>
        </section>

        {error && <p className="create-post-error" role="alert">{error}</p>}
        {published && <p className="create-post-success" role="status">Your post is published in your private feed and profile.</p>}
        <div className="post-composer-footer"><button type="button" onClick={close}>{published ? 'Done' : 'Cancel'}</button><button type="submit" disabled={busy || published || !image}>{busy ? 'Publishing…' : published ? 'Published' : 'Publish post'}</button></div>
      </form>
    </section>
  </div>
}
