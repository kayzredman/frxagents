import { useEffect, useState } from 'react'
import { BotTrails } from '../components/BotTrails'
import { PriceChart } from '../components/PriceChart'
import { useDesk } from '../context/DeskContext'
import { useTrails } from '../hooks/useTrails'
import { formatMoney, formatTime, shortSymbol } from '../utils'

function useClock() {
  const [clock, setClock] = useState(() => new Date().toISOString().slice(11, 19) + ' UTC')
  useEffect(() => {
    const id = window.setInterval(() => {
      setClock(new Date().toISOString().slice(11, 19) + ' UTC')
    }, 1000)
    return () => window.clearInterval(id)
  }, [])
  return clock
}

export function MonitorPage() {
  const {
    creds,
    data,
    symbol,
    setSymbol,
    autoRefresh,
    refreshMs,
    theme,
    loading,
    onApprove,
  } = useDesk()
  const { trails } = useTrails(creds, refreshMs, autoRefresh)
  const clock = useClock()
  const status = data?.status
  const symbols = status?.symbols || [symbol]
  const chart = data?.chart
  const regime = chart?.regime || status?.regimes?.[symbol] || '—'
  const last = chart?.last_decision
  const signal = last?.signal_action || '—'
  const strategy = last?.strategy_name || '—'
  const recon = status?.reconciliation || '—'

  return (
    <main className="desk desk-monitor">
      <BotTrails trails={trails} />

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
  )
}
