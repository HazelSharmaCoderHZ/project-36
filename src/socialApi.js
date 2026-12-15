import { API_BASE, authRequest } from './authApi'

export function searchAccounts(query, { limit = 20, offset = 0 } = {}) {
  const params = new URLSearchParams({ q: query, limit: String(limit), offset: String(offset) })
  return authRequest(`/api/social/search?${params}`)
}

export function getIncomingRequests({ limit = 20, offset = 0 } = {}) {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  return authRequest(`/api/social/requests?${params}`)
}

export function getBlockedAccounts({ limit = 20, offset = 0 } = {}) {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  return authRequest(`/api/social/blocks?${params}`)
}

export function getAccountProfile(userId) {
  return authRequest(`/api/profile/users/${userId}`)
}

export function getAccountPosts(userId, { limit = 30, offset = 0 } = {}) {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  return authRequest(`/api/posts/users/${userId}?${params}`)
}

export function getAccountList(userId, kind, { limit = 20, offset = 0 } = {}) {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  return authRequest(`/api/social/users/${userId}/${kind}?${params}`)
}

export async function loadAuthorizedAvatar(userId) {
  const response = await fetch(`${API_BASE}/api/profile/users/${userId}/picture`, { credentials: 'include' })
  if (response.status === 404) return null
  if (!response.ok) throw new Error('Could not load the private profile picture.')
  return URL.createObjectURL(await response.blob())
}
