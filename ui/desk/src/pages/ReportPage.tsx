import { useState } from 'react'
import { ReportCharts } from '../components/ReportCharts'
import { useDesk } from '../context/DeskContext'
import {
  REPORT_PERIODS,
  loadReportPeriod,
  saveReportPeriod,
  useReport,
  type ReportPeriod,
} from '../hooks/useReport'
import { formatMoney } from '../utils'

function formatClosed(ts: string) {
  try {
    return new Date(ts).toISOString().slice(5, 16).replace('T', ' ')
  } catch {
    return ts
  }
}

function Kpi({
  label,
  value,
  positive,
}: {
  label: string
  value: string
  positive?: boolean | null
}) {
  const cls =
    positive === true ? 'pos' : positive === false ? 'neg' : positive === null ? 'info' : ''
  return (
    <div className="report-kpi">
      <div className={`report-kpi-value ${cls}`}>{value}</div>
      <div className="report-kpi-label">{label}</div>
    </div>
  )
}

function BreakdownTable({
  title,
  rows,
}: {
  title: string
  rows: Array<{
    name: string
    trades: number
    win_rate_pct: number
    net_pnl: number
    avg_hold_min: number
  }>
}) {
  return (
    <div className="card report-table-card">
      <h3>{title}</h3>
      <table className="report-table">
        <thead>
          <tr>
            <th>Name</th>
            <th className="num">Trades</th>
            <th className="num">Win%</th>
            <th className="num">Net PnL</th>
            <th className="num">Avg hold</th>
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr>
              <td colSpan={5} className="muted">
                No closed trades in period
              </td>
            </tr>
          ) : (
            rows.map((r) => (
              <tr key={r.name}>
                <td>{r.name}</td>
                <td className="num">{r.trades}</td>
                <td className="num">{r.win_rate_pct}%</td>
                <td className={`num ${r.net_pnl >= 0 ? 'pos' : 'neg'}`}>
                  {r.net_pnl >= 0 ? '+' : ''}
                  {formatMoney(r.net_pnl)}
                </td>
                <td className="num">{r.avg_hold_min}m</td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  )
}

export function ReportPage() {
  const { creds, autoRefresh, refreshMs, theme, data } = useDesk()
  const [period, setPeriod] = useState<ReportPeriod>(() => loadReportPeriod())
  const { report, error, loading } = useReport(creds, period, autoRefresh, refreshMs)

  const s = report?.summary
  const assessment = data?.assessment

  return (
    <main className="report-page">
      <header className="report-header">
        <div>
          <h2>Report</h2>
          <p className="muted">Bot performance and account analytics</p>
        </div>
        <div className="report-toolbar">
          <div className="period-pills">
            {REPORT_PERIODS.map((d) => (
              <button
                key={d}
                type="button"
                className={`period-pill ${period === d ? 'active' : ''}`}
                onClick={() => {
                  setPeriod(d)
                  saveReportPeriod(d)
                }}
              >
                {d}d
              </button>
            ))}
          </div>
          {report ? (
            <span className="muted report-range">
              {report.period.from} – {report.period.to} UTC
            </span>
          ) : null}
          {loading ? <span className="muted">Updating…</span> : null}
        </div>
      </header>

      {error ? <p className="login-error report-error">{error}</p> : null}

      {report && s ? (
        <>
          <section className="report-kpi-grid">
            <Kpi
              label="Closed-trade PnL"
              value={`${s.closed_pnl >= 0 ? '+' : ''}${formatMoney(s.closed_pnl)}`}
              positive={s.closed_pnl >= 0}
            />
            <Kpi
              label="Equity change"
              value={
                s.equity_change != null
                  ? `${s.equity_change >= 0 ? '+' : ''}${formatMoney(s.equity_change)}`
                  : '—'
              }
              positive={s.equity_change != null ? s.equity_change >= 0 : undefined}
            />
            <Kpi label="Win rate" value={`${s.win_rate_pct}%`} />
            <Kpi
              label="Profit factor"
              value={s.profit_factor != null ? String(s.profit_factor) : '—'}
              positive={s.profit_factor != null ? s.profit_factor >= 1.2 : undefined}
            />
            <Kpi label="Trades closed" value={String(s.trades)} />
            <Kpi label="Max drawdown" value={`${s.max_drawdown_pct}%`} positive={null} />
          </section>

          <p className="report-callout">
            <strong>Two PnL numbers</strong> — Closed-trade PnL sums realized exits. Equity change
            includes mark-to-market on open positions.
          </p>

          <ReportCharts report={report} theme={theme} />

          <div className="report-split">
            <BreakdownTable title="By strategy" rows={report.by_strategy} />
            <BreakdownTable title="By symbol" rows={report.by_symbol} />
          </div>

          <div className="card report-funnel">
            <h3>Signal funnel</h3>
            <p>
              HOLD {report.signal_funnel.holds} · Signals {report.signal_funnel.signals} ·
              Approved {report.signal_funnel.approved} · Vetoed {report.signal_funnel.vetoed}
            </p>
            {report.signal_funnel.top_vetoes.length > 0 ? (
              <ul className="veto-list">
                {report.signal_funnel.top_vetoes.map((v) => (
                  <li key={v.reason}>
                    <code>{v.reason}</code> ({v.count})
                  </li>
                ))}
              </ul>
            ) : null}
          </div>

          <div className="card report-table-card">
            <h3>Closed trades</h3>
            <table className="report-table">
              <thead>
                <tr>
                  <th>Closed</th>
                  <th>Symbol</th>
                  <th>Strategy</th>
                  <th>Regime</th>
                  <th>Result</th>
                  <th className="num">PnL</th>
                  <th>Exit</th>
                  <th className="num">Hold</th>
                </tr>
              </thead>
              <tbody>
                {report.trades.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="muted">
                      No closed trades in period
                    </td>
                  </tr>
                ) : (
                  report.trades.map((t, i) => (
                    <tr key={`${t.ts}-${i}`} className={t.outcome === 'win' ? 'win' : 'loss'}>
                      <td>{formatClosed(t.ts)}</td>
                      <td>{t.symbol}</td>
                      <td>{t.strategy}</td>
                      <td>{t.regime}</td>
                      <td>{t.outcome}</td>
                      <td className={`num ${t.pnl >= 0 ? 'pos' : 'neg'}`}>
                        {t.pnl >= 0 ? '+' : ''}
                        {formatMoney(t.pnl)}
                      </td>
                      <td>{t.exit_reason || '—'}</td>
                      <td className="num">{t.hold_min}m</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="report-footer-grid">
            <div className="card">
              <h3>Reconciliation</h3>
              <p>
                <span className="pos">{report.reconciliation.ok_days} OK days</span>
                {' · '}
                <span className={report.reconciliation.drift_days ? 'neg' : ''}>
                  {report.reconciliation.drift_days} drift days
                </span>
              </p>
            </div>
            <div className="card">
              <h3>
                Soak gates <span className="muted">all-time</span>
              </h3>
              <p className="report-soak">
                {assessment?.gates_passed ?? '—'}/{assessment?.gates_total ?? '—'} passed
              </p>
            </div>
            <div className="card">
              <h3>Live status</h3>
              <p>
                Halt: {data?.status.halt ? 'engaged' : 'off'} · MT5:{' '}
                {data?.status.mt5_healthy ? 'healthy' : 'down'}
              </p>
            </div>
          </div>
        </>
      ) : null}
    </main>
  )
}
