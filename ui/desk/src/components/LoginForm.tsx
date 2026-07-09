import { useState } from 'react'
import type { Credentials } from '../types'

const CREDS_KEY = 'frx-desk-creds'

export function loadCredentials(): Credentials | null {
  try {
    const raw = sessionStorage.getItem(CREDS_KEY)
    if (!raw) return null
    return JSON.parse(raw) as Credentials
  } catch {
    return null
  }
}

export function saveCredentials(creds: Credentials) {
  sessionStorage.setItem(CREDS_KEY, JSON.stringify(creds))
}

export function clearCredentials() {
  sessionStorage.removeItem(CREDS_KEY)
}

type Props = {
  onLogin: (creds: Credentials) => void
  error?: string | null
}

export function LoginForm({ onLogin, error }: Props) {
  const [user, setUser] = useState('admin')
  const [password, setPassword] = useState('')

  return (
    <div className="login-screen">
      <form
        className="login-card"
        onSubmit={(e) => {
          e.preventDefault()
          onLogin({ user, password })
        }}
      >
        <h1>frxagents</h1>
        <p className="login-sub">Trading control plane</p>
        {error && <p className="login-error">{error}</p>}
        <label>
          User
          <input value={user} onChange={(e) => setUser(e.target.value)} autoComplete="username" />
        </label>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
          />
        </label>
        <button className="btn primary" type="submit">
          Sign in
        </button>
      </form>
    </div>
  )
}
