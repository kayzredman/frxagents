import type { Credentials } from './types'

const API_BASE = import.meta.env.VITE_API_URL || '/api'

function authHeader(creds: Credentials): string {
  return `Basic ${btoa(`${creds.user}:${creds.password}`)}`
}

async function request<T>(
  path: string,
  creds: Credentials | null,
  init: RequestInit = {},
): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) }
  if (creds) {
    headers.Authorization = authHeader(creds)
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  })
  if (res.status === 401) {
    throw new Error('Unauthorized')
  }
  if (!res.ok) {
    const text = await res.text()
    throw new Error(text || `HTTP ${res.status}`)
  }
  if (res.status === 204) {
    return undefined as T
  }
  return res.json() as Promise<T>
}

export const api = {
  get: <T>(path: string, creds: Credentials) => request<T>(path, creds),
  getPublic: <T>(path: string) => request<T>(path, null),
  post: <T>(path: string, creds: Credentials, body?: unknown) =>
    request<T>(path, creds, {
      method: 'POST',
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    }),
  delete: <T>(path: string, creds: Credentials, body?: unknown) =>
    request<T>(path, creds, {
      method: 'DELETE',
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    }),
}
