import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import type { Credentials, ReportPayload } from '../types'

const PERIOD_KEY = 'frx-report-days'
export const REPORT_PERIODS = [7, 30, 90] as const
export type ReportPeriod = (typeof REPORT_PERIODS)[number]

export function loadReportPeriod(): ReportPeriod {
  const raw = localStorage.getItem(PERIOD_KEY)
  const n = raw ? Number(raw) : 30
  return REPORT_PERIODS.includes(n as ReportPeriod) ? (n as ReportPeriod) : 30
}

export function saveReportPeriod(days: ReportPeriod) {
  localStorage.setItem(PERIOD_KEY, String(days))
}

export function useReport(
  creds: Credentials | null,
  days: ReportPeriod,
  autoRefresh: boolean,
  refreshMs: number,
) {
  const [report, setReport] = useState<ReportPayload | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const refresh = useCallback(async () => {
    if (!creds) return
    setLoading(true)
    try {
      const data = await api.get<ReportPayload>(`/report?days=${days}`, creds)
      setReport(data)
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }, [creds, days])

  useEffect(() => {
    refresh()
  }, [refresh])

  useEffect(() => {
    if (!creds || !autoRefresh) return
    const id = window.setInterval(refresh, refreshMs)
    return () => window.clearInterval(id)
  }, [creds, autoRefresh, refreshMs, refresh])

  return { report, error, loading, refresh }
}
