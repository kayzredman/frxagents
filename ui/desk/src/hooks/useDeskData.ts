import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type {
  Account,
  Assessment,
  ChartPayload,
  Credentials,
  Decision,
  PendingItem,
  Position,
  SystemStatus,
} from '../types'

export type DeskData = {
  status: SystemStatus
  account: Account
  assessment: Assessment
  decisions: Decision[]
  positions: Position[]
  pending: PendingItem[]
  chart: ChartPayload
}

const REFRESH_KEY = 'frx-auto-rerun'
const REFRESH_MS_KEY = 'frx-refresh-ms'
const DEFAULT_MS = 10_000

export function useDeskData(
  creds: Credentials | null,
  symbol: string,
  refreshMs: number,
  autoRefresh: boolean,
) {
  const [data, setData] = useState<DeskData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [lastFetch, setLastFetch] = useState<Date | null>(null)
  const credsRef = useRef(creds)
  credsRef.current = creds

  const refresh = useCallback(async () => {
    const c = credsRef.current
    if (!c) return
    setLoading(true)
    try {
      const [status, account, assessment, decisions, positions, pending, chart] =
        await Promise.all([
          api.get<SystemStatus>('/status', c),
          api.get<Account>('/account', c),
          api.get<Assessment>('/assessment', c),
          api.get<Decision[]>('/decisions?limit=30', c),
          api.get<Position[]>('/positions', c),
          api.get<PendingItem[]>('/pending', c),
          api.get<ChartPayload>(`/chart/${encodeURIComponent(symbol)}?count=150`, c),
        ])
      setData({ status, account, assessment, decisions, positions, pending, chart })
      setError(null)
      setLastFetch(new Date())
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e)
      if (msg === 'Unauthorized') {
        setError('auth')
      } else {
        setError(msg)
      }
    } finally {
      setLoading(false)
    }
  }, [symbol])

  useEffect(() => {
    if (!creds) return
    refresh()
  }, [creds, refresh])

  useEffect(() => {
    if (!creds || !autoRefresh) return
    const id = window.setInterval(refresh, refreshMs)
    return () => window.clearInterval(id)
  }, [creds, autoRefresh, refreshMs, refresh])

  return { data, error, loading, lastFetch, refresh }
}

export function loadAutoRefresh(): boolean {
  return localStorage.getItem(REFRESH_KEY) !== '0'
}

export function saveAutoRefresh(on: boolean) {
  localStorage.setItem(REFRESH_KEY, on ? '1' : '0')
}

export function loadRefreshMs(): number {
  const raw = localStorage.getItem(REFRESH_MS_KEY)
  const n = raw ? Number(raw) : DEFAULT_MS
  return Number.isFinite(n) && n >= 3000 ? n : DEFAULT_MS
}

export function saveRefreshMs(ms: number) {
  localStorage.setItem(REFRESH_MS_KEY, String(ms))
}

export { DEFAULT_MS as REFRESH_MS_DEFAULT }
