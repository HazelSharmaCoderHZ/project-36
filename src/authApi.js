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
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    headers['X-CSRF-Token'] = await fetchCsrfToken()
  }
  const response = await fetch(`${API_BASE}${path}`, {
    method,
    credentials: 'include',
    headers,
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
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
