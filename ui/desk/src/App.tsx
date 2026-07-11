import { useCallback, useEffect, useMemo, useState } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { api } from './api'
import { LoginForm, clearCredentials, loadCredentials, saveCredentials } from './components/LoginForm'
import { DeskProvider } from './context/DeskContext'
import { DeskShell } from './layout/DeskShell'
import {
  loadAutoRefresh,
  loadRefreshMs,
  saveAutoRefresh,
  useDeskData,
} from './hooks/useDeskData'
import { useDocumentTheme } from './hooks/useDocumentTheme'
import {
  loadNotifyEnabled,
  saveNotifyEnabled,
  useDecisionNotifications,
  useNotifyBootstrap,
  useNotifyToggle,
} from './hooks/useNotifications'
import { HealthPage } from './pages/HealthPage'
import { MonitorPage } from './pages/MonitorPage'
import { ReportPage } from './pages/ReportPage'
import type { Credentials } from './types'

export default function App() {
  const [creds, setCreds] = useState<Credentials | null>(() => loadCredentials())
  const [loginError, setLoginError] = useState<string | null>(null)
  const [symbol, setSymbol] = useState('XAUUSDm')
  const [autoRefresh, setAutoRefresh] = useState(loadAutoRefresh)
  const [notifyEnabled, setNotifyEnabled] = useState(loadNotifyEnabled)
  const toggleNotify = useNotifyToggle(creds)
  const refreshMs = loadRefreshMs()
  const theme = useDocumentTheme()

  const { data, error, loading, refresh } = useDeskData(creds, symbol, refreshMs, autoRefresh)

  useNotifyBootstrap(creds, notifyEnabled)
  useDecisionNotifications(data?.decisions, notifyEnabled)

  useEffect(() => {
    if (error === 'auth' && creds) {
      clearCredentials()
      setCreds(null)
      setLoginError('Invalid credentials')
    }
  }, [error, creds])

  useEffect(() => {
    if (data?.status.symbols?.length && !data.status.symbols.includes(symbol)) {
      setSymbol(data.status.symbols[0])
    }
  }, [data, symbol])

  const onLogin = useCallback(async (next: Credentials) => {
    setLoginError(null)
    try {
      await api.get('/status', next)
      saveCredentials(next)
      setCreds(next)
    } catch {
      setLoginError('Invalid credentials')
    }
  }, [])

  const onHalt = useCallback(async () => {
    if (!creds) return
    await api.post('/halt', creds)
    refresh()
  }, [creds, refresh])

  const onClearHalt = useCallback(async () => {
    if (!creds) return
    await api.delete('/halt', creds)
    refresh()
  }, [creds, refresh])

  const onCloseAll = useCallback(async () => {
    if (!creds || !window.confirm('Close all bot positions?')) return
    await api.post('/positions/close-all', creds)
    refresh()
  }, [creds, refresh])

  const onApprove = useCallback(
    async (id: string, approve: boolean) => {
      if (!creds) return
      await api.post(`/pending/${id}/${approve ? 'approve' : 'reject'}`, creds)
      refresh()
    },
    [creds, refresh],
  )

  const onClearCache = () => {
    localStorage.removeItem('frx-cache-desk')
    refresh()
  }

  const dailyPnl = useMemo(() => {
    if (!data) return 0
    const equity = Number(data.account.equity || 0)
    const start = data.status.equity_day_start
    if (!start) return 0
    return equity - Number(start)
  }, [data])

  if (!creds) {
    return <LoginForm onLogin={onLogin} error={loginError} />
  }

  if (!data && error && error !== 'auth') {
    return (
      <div className="login-screen">
        <div className="login-card">
          <h1>frxagents</h1>
          <p className="login-error">API unreachable: {error}</p>
          <button className="btn" type="button" onClick={refresh}>
            Retry
          </button>
        </div>
      </div>
    )
  }

  return (
    <DeskProvider
      value={{
        creds,
        data,
        loading,
        refresh,
        symbol,
        setSymbol,
        autoRefresh,
        refreshMs,
        theme,
        dailyPnl,
        onHalt,
        onClearHalt,
        onCloseAll,
        onApprove,
      }}
    >
      <BrowserRouter>
        <Routes>
          <Route
            element={
              <DeskShell
                notifyEnabled={notifyEnabled}
                onToggleNotify={async () => {
                  const next = !notifyEnabled
                  try {
                    const on = await toggleNotify(next)
                    setNotifyEnabled(on)
                  } catch {
                    setNotifyEnabled(false)
                    saveNotifyEnabled(false)
                  }
                }}
                autoRefresh={autoRefresh}
                onToggleAuto={() => {
                  const next = !autoRefresh
                  setAutoRefresh(next)
                  saveAutoRefresh(next)
                }}
                onClearCache={onClearCache}
              />
            }
          >
            <Route index element={<MonitorPage />} />
            <Route path="health" element={<HealthPage />} />
            <Route path="report" element={<ReportPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </DeskProvider>
  )
}
