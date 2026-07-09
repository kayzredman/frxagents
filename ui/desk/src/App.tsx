import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from './api'
import { LoginForm, clearCredentials, loadCredentials, saveCredentials } from './components/LoginForm'
import { PriceChart } from './components/PriceChart'
import { SettingsMenu } from './components/SettingsMenu'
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
import { GATE_LABELS, type Credentials } from './types'
import { formatMoney, formatTime, heartbeatState, shortSymbol } from './utils'

function useClock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 1000)
    return () => window.clearInterval(id)
  }, [])
  return now.toISOString().slice(11, 19) + ' UTC'
}

export default function App() {
  const [creds, setCreds] = useState<Credentials | null>(() => loadCredentials())
  const [loginError, setLoginError] = useState<string | null>(null)
  const [symbol, setSymbol] = useState('XAUUSDm')
  const [autoRefresh, setAutoRefresh] = useState(loadAutoRefresh)
  const [notifyEnabled, setNotifyEnabled] = useState(loadNotifyEnabled)
  const toggleNotify = useNotifyToggle(creds)
  const refreshMs = loadRefreshMs()
  const clock = useClock()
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

  const onHalt = async () => {
    if (!creds) return
    await api.post('/halt', creds)
    refresh()
  }

  const onClearHalt = async () => {
    if (!creds) return
    await api.delete('/halt', creds)
    refresh()
  }

  const onCloseAll = async () => {
    if (!creds || !window.confirm('Close all bot positions?')) return
    await api.post('/positions/close-all', creds)
    refresh()
  }

  const onApprove = async (id: string, approve: boolean) => {
    if (!creds) return
    await api.post(`/pending/${id}/${approve ? 'approve' : 'reject'}`, creds)
    refresh()
  }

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

  const status = data?.status
  const mode = (status?.mode || 'demo').toUpperCase()
  const halted = status?.halt
  const symbols = status?.symbols || [symbol]
  const chart = data?.chart
  const regime = chart?.regime || status?.regimes?.[symbol] || '—'
  const last = chart?.last_decision
  const signal = last?.signal_action || '—'
  const strategy = last?.strategy_name || '—'
  const recon = status?.reconciliation || '—'
  const tickAge = status?.tick_age_sec ? `${status.tick_age_sec}s` : '—'
  const passed = data?.assessment.gates_passed ?? 0
  const total = data?.assessment.gates_total ?? 6
  const progress = total ? (passed / total) * 100 : 0
  const assessment = data?.assessment

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <h1>frxagents</h1>
          <span className={`badge ${mode === 'LIVE' ? 'live' : 'demo'}`}>{mode}</span>
          {halted ? (
            <span className="badge halt">HALT</span>
          ) : (
            <span className="badge muted">trading allowed</span>
          )}
        </div>

        <dl className="metrics">
          <div>
            <dt>Balance</dt>
            <dd>{formatMoney(Number(data?.account.balance || 0))}</dd>
          </div>
          <div>
            <dt>Equity</dt>
            <dd>{formatMoney(Number(data?.account.equity || 0))}</dd>
          </div>
          <div>
            <dt>Daily PnL</dt>
            <dd className={dailyPnl >= 0 ? 'pos' : 'neg'}>
              {dailyPnl >= 0 ? '+' : ''}
              {formatMoney(dailyPnl)}
            </dd>
          </div>
          <div>
            <dt>MT5</dt>
            <dd style={{ color: status?.mt5_healthy ? 'var(--green)' : 'var(--red)' }}>
              {status?.mt5_healthy ? 'OK' : 'DOWN'}
            </dd>
          </div>
          <div>
            <dt>Tick</dt>
            <dd>{tickAge}</dd>
          </div>
        </dl>

        <div className="topbar-right">
          <div className="panic">
            <button className="btn danger" type="button" onClick={onHalt}>
              Halt
            </button>
            <button className="btn" type="button" onClick={onClearHalt}>
              Clear halt
            </button>
            <button className="btn" type="button" onClick={onCloseAll}>
              Close all
            </button>
          </div>
          <div className="utils">
            <SettingsMenu
              autoRefresh={autoRefresh}
              refreshMs={refreshMs}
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
              onToggleAuto={() => {
                const next = !autoRefresh
                setAutoRefresh(next)
                saveAutoRefresh(next)
              }}
              onRerun={refresh}
              onClearCache={onClearCache}
            />
          </div>
        </div>
      </header>

      <main className="desk">
        <section className="chart-panel">
          <div className="chart-header">
            <div className="symbol-tabs">
              {symbols.map((sym) => (
                <button
                  key={sym}
                  type="button"
                  className={sym === symbol ? 'active' : ''}
                  onClick={() => setSymbol(sym)}
                >
                  {sym}
                </button>
              ))}
            </div>
            <div className="chart-meta">
              <span>{status?.timeframe || 'M5'}</span>
              <span className="pill ranging">{regime}</span>
              <span className="pill signal">
                Last: {signal} · {strategy}
              </span>
            </div>
          </div>

          <div className="chart-body">
            <PriceChart data={chart || null} theme={theme} />
          </div>

          <div className="chart-footer">
            <span>
              Reconciliation: {recon}
              {loading ? ' · updating…' : ''}
              {autoRefresh ? ` · Auto rerun ${refreshMs / 1000}s` : ' · Auto rerun off'}
            </span>
            <span>{clock}</span>
          </div>
        </section>

        <aside className="rail">
          <div className="card">
            <h2>Agents</h2>
            <div className="agents">
              {(['watchdog', 'supervisor', 'trader', 'reconciliation'] as const).map((name) => {
                const hb = heartbeatState(status?.heartbeats?.[name])
                return (
                  <div className="agent" key={name}>
                    <span className={`dot ${hb.state}`} />
                    {name}
                  </div>
                )
              })}
            </div>
          </div>

          <div className="card gates">
            <h2>
              Demo soak · {passed}/{total}
            </h2>
            <p className="assessment-verdict muted-sm">
              {assessment?.verdict === 'ready_for_human_review'
                ? 'Ready for your review — live still blocked'
                : assessment?.verdict === 'soak_early'
                  ? 'Early soak — keep demo running'
                  : 'Soak in progress — no live yet'}
            </p>
            <div className="progress">
              <div className="progress-fill" style={{ width: `${progress}%` }} />
            </div>
            <ul className="gate-list">
              {Object.entries(assessment?.gates || {}).map(([key, ok]) => (
                <li key={key}>
                  <span className={ok ? 'ok' : 'no'}>{ok ? '✓' : '⬜'}</span>
                  {GATE_LABELS[key] || key}
                </li>
              ))}
            </ul>
            {assessment?.blockers?.length ? (
              <ul className="blocker-list">
                {assessment.blockers.map((b) => (
                  <li key={b}>{b}</li>
                ))}
              </ul>
            ) : null}
            {assessment?.recommendation ? (
              <p className="assessment-note muted-sm">{assessment.recommendation}</p>
            ) : null}
          </div>

          <div className="card">
            <h2>Bot positions</h2>
            {!data?.positions.length ? (
              <p className="muted-sm">No open positions</p>
            ) : (
              data.positions.map((p) => (
                <div className="position-card" key={p.ticket ?? `${p.symbol}-${p.price_open}`}>
                  <div className="row">
                    <span className={p.type === 'BUY' ? 'buy' : 'sell'}>
                      {p.type} {p.symbol}
                    </span>
                    <span>{p.volume} lots</span>
                  </div>
                  <div className="row">
                    <span>Entry</span>
                    <span>{p.price_open}</span>
                  </div>
                  <div className="row">
                    <span>SL / TP</span>
                    <span>
                      {p.sl || '—'} / {p.tp || '—'}
                    </span>
                  </div>
                  <div className="row">
                    <span>PnL</span>
                    <span className={(p.profit || 0) >= 0 ? 'pos' : 'neg'}>
                      {formatMoney(Number(p.profit || 0))}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="card">
            <h2>Approve queue</h2>
            {!data?.pending.length ? (
              <p className="muted-sm">Empty</p>
            ) : (
              data.pending.map((item) => (
                <div className="approve-card" key={item.decision_id}>
                  <strong>
                    {item.action} {item.symbol}
                  </strong>{' '}
                  · {item.strategy_name} · {item.lots} lots
                  <div className="actions">
                    <button
                      className="btn primary"
                      type="button"
                      onClick={() => onApprove(item.decision_id, true)}
                    >
                      Approve
                    </button>
                    <button
                      className="btn"
                      type="button"
                      onClick={() => onApprove(item.decision_id, false)}
                    >
                      Reject
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="card compact-feed">
            <h2>Decision feed</h2>
            <div className="feed">
              <table>
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Sym</th>
                    <th>Signal</th>
                    <th>Risk</th>
                  </tr>
                </thead>
                <tbody>
                  {(data?.decisions || []).map((d) => (
                    <tr key={d.id}>
                      <td>{formatTime(d.ts)}</td>
                      <td>{shortSymbol(d.symbol)}</td>
                      <td
                        className={
                          d.signal_action === 'HOLD'
                            ? 'hold'
                            : d.risk_status === 'veto'
                              ? 'veto'
                              : ''
                        }
                      >
                        {d.signal_action}
                      </td>
                      <td>{d.risk_reason || d.risk_status || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </aside>
      </main>
    </div>
  )
}
