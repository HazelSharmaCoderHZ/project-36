import { API_BASE, authRequest } from './authApi'

export function getHomeFeed({ limit = 12, offset = 0 } = {}) {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  return authRequest(`/api/posts/feed?${query}`)
}

export function getCurrentPosts({ limit = 50, offset = 0 } = {}) {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  return authRequest(`/api/posts/me?${query}`)
}

export function getPostComments(postId, { limit = 20, offset = 0 } = {}) {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  return authRequest(`/api/posts/${postId}/comments?${query}`)
}

export async function loadPrivatePostImage(imageUrl) {
  const response = await fetch(`${API_BASE}${imageUrl}`, { credentials: 'include' })
  if (!response.ok) throw new Error('Could not load a private post image.')
  return URL.createObjectURL(await response.blob())
}

export function displayPostTime(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}
