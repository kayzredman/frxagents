import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import type { Credentials, TrailEntry } from '../types'

export function useTrails(creds: Credentials | null, refreshMs: number, enabled: boolean) {
  const [trails, setTrails] = useState<TrailEntry[]>([])
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    if (!creds) return
    try {
      const rows = await api.get<TrailEntry[]>('/trails?limit=50', creds)
      setTrails(rows)
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }, [creds])

  useEffect(() => {
    if (!creds) return
    refresh()
  }, [creds, refresh])

  useEffect(() => {
    if (!creds || !enabled) return
    const id = window.setInterval(refresh, refreshMs)
    return () => window.clearInterval(id)
  }, [creds, enabled, refreshMs, refresh])

  return { trails, error, refresh }
}
