import { useState } from 'react'
import { Eye, EyeOff, LockKeyhole } from 'lucide-react'
import { brand } from '../brand'
import { authRequest, toSessionUser } from '../authApi'

export default function AuthPage({ mode, onAuthenticated, navigate, serviceError = '' }) {
  const registering = mode === 'register'
  const [username, setUsername] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [fieldError, setFieldError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setError('')
    setFieldError('')
    if (!username.trim()) {
      setFieldError(registering ? 'Choose a username.' : 'Enter your username or email.')
      return
    }
    if (!password) {
      setFieldError('Enter your password.')
      return
    }
    const normalizedUsername = username.trim().toLowerCase()
    if (registering && !/^[a-z0-9_]{3,30}$/.test(normalizedUsername)) {
      setFieldError('Choose 3–30 letters, numbers, or underscores for your username.')
      return
    }
    if (registering && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setFieldError('Enter a valid email address.')
      return
    }
    if (registering && (password.length < 12 || password.length > 128)) {
      setFieldError('Your password must be 12–128 characters long.')
      return
    }
    setBusy(true)
    try {
      const user = await authRequest(registering ? '/api/auth/register' : '/api/auth/login', {
        method: 'POST',
        body: registering
          ? { username: normalizedUsername, email: email.trim(), password }
          : { username_or_email: username.trim(), password },
      })
      await onAuthenticated(toSessionUser(user))
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  return <main className="auth-page">
    <header className="auth-brand"><span className="auth-mark">v</span><span>{brand.name}</span></header>
    <p className="auth-tagline">{brand.tagline}</p>
    <section className="auth-panel" aria-labelledby="auth-title">
      <div className="auth-intro"><span className="auth-icon"><LockKeyhole size={18}/></span><p>{registering ? 'A place for the moments you want to keep.' : 'Good to have you back.'}</p></div>
      <h1 id="auth-title">{registering ? 'Create your account' : 'Log in to Vibly'}</h1>
      <p className="auth-subtitle">{registering ? 'Join with a username and email. You can add more later.' : 'Pick up where you left off.'}</p>
      <form onSubmit={submit} noValidate>
        <label htmlFor="username">{registering ? 'Username' : 'Username or email'}</label>
        <input id="username" name="username" type="text" autoComplete={registering ? 'username' : 'username'} required minLength={3} maxLength={320} value={username} onChange={event => setUsername(event.target.value)} placeholder={registering ? 'your_name' : 'you@example.com'} aria-describedby={fieldError ? 'auth-error' : undefined}/>
        {registering && <><label htmlFor="email">Email address</label><input id="email" name="email" type="email" autoComplete="email" required maxLength={320} value={email} onChange={event => setEmail(event.target.value)} placeholder="you@example.com"/></>}
        <label htmlFor="password">Password</label>
        <div className="password-field"><input id="password" name="password" type={showPassword ? 'text' : 'password'} autoComplete={registering ? 'new-password' : 'current-password'} required minLength={registering ? 12 : 1} maxLength={128} value={password} onChange={event => setPassword(event.target.value)} placeholder={registering ? 'At least 12 characters' : 'Your password'}/><button type="button" className="password-toggle" aria-label={showPassword ? 'Hide password' : 'Show password'} onClick={() => setShowPassword(!showPassword)}>{showPassword ? <EyeOff size={18}/> : <Eye size={18}/>}</button></div>
        {(fieldError || error || serviceError) && <p id="auth-error" className="auth-error" role="alert">{fieldError || error || serviceError}</p>}
        <button className="auth-submit" type="submit" disabled={busy}>{busy ? <><span className="auth-spinner"/> {registering ? 'Creating account…' : 'Logging in…'}</> : registering ? 'Create account' : 'Log in'}</button>
      </form>
      <p className="auth-switch">{registering ? 'Already have an account?' : 'New to Vibly?'} <button onClick={() => navigate(registering ? 'login' : 'register')}>{registering ? 'Log in' : 'Create an account'}</button></p>
      <p className="auth-privacy">Your email is private and is never shown on your profile. Password recovery and email verification are not available yet.</p>
    </section>
    <footer className="auth-footer">Fictional sample posts may appear after login. Preview accounts are not real users.</footer>
  </main>
}
