export const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

export async function fetchCsrfToken() {
  const response = await fetch(`${API_BASE}/api/auth/csrf`, {
    credentials: 'include',
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) throw new Error('Could not start a secure session. Check the API connection.')
  return (await response.json()).csrf_token
}

export async function authRequest(path, { method = 'GET', body } = {}) {
  const headers = { Accept: 'application/json' }
  const multipart = typeof FormData !== 'undefined' && body instanceof FormData
  if (body !== undefined && !multipart) headers['Content-Type'] = 'application/json'
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    headers['X-CSRF-Token'] = await fetchCsrfToken()
  }
  const response = await fetch(`${API_BASE}${path}`, {
    method,
    credentials: 'include',
    headers,
    ...(body === undefined ? {} : { body: multipart ? body : JSON.stringify(body) }),
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = data.detail
    const message = Array.isArray(detail)
      ? detail.map(error => error.msg).join(' ')
      : typeof detail === 'string' ? detail : 'Something went wrong. Please try again.'
    throw new Error(message)
  }
  return data
}

export function toSessionUser(user) {
  return {
    id: user.id,
    username: user.username,
    handle: user.username,
    name: user.display_name,
    avatar: null,
    isPreview: false,
  }
}

export async function loadCurrentProfile() {
  const profile = await authRequest('/api/profile/me')
  let avatar = null
  if (profile.has_profile_picture) {
    const response = await fetch(`${API_BASE}/api/profile/picture`, { credentials: 'include' })
    if (!response.ok) throw new Error('Could not load your profile picture.')
    avatar = URL.createObjectURL(await response.blob())
  }
  return {
    ...profile,
    username: profile.username,
    handle: profile.username,
    name: profile.display_name,
    avatar,
    isPreview: false,
  }
}
