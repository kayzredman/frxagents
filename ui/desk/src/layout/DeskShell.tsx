import { NavLink, Outlet } from 'react-router-dom'
import { SettingsMenu } from '../components/SettingsMenu'
import { useDesk } from '../context/DeskContext'
import { formatMoney } from '../utils'

export function DeskShell({
  notifyEnabled,
  onToggleNotify,
  autoRefresh,
  onToggleAuto,
  onClearCache,
}: {
  notifyEnabled: boolean
  onToggleNotify: () => Promise<void>
  autoRefresh: boolean
  onToggleAuto: () => void
  onClearCache: () => void
}) {
  const {
    data,
    refresh,
    refreshMs,
    dailyPnl,
    onHalt,
    onClearHalt,
    onCloseAll,
  } = useDesk()

  const status = data?.status
  const mode = (status?.mode || 'demo').toUpperCase()
  const halted = status?.halt
  const tickAge = status?.tick_age_sec ? `${status.tick_age_sec}s` : '—'

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <h1>frxagents</h1>
          <nav className="topbar-nav">
            <NavLink to="/" end>
              Monitor
            </NavLink>
            <NavLink to="/health">Health</NavLink>
            <NavLink to="/report">Report</NavLink>
          </nav>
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
              onToggleNotify={onToggleNotify}
              onToggleAuto={onToggleAuto}
              onRerun={refresh}
              onClearCache={onClearCache}
            />
          </div>
        </div>
      </header>

      <Outlet />
    </div>
  )
}
