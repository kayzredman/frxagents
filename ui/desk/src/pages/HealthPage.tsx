import { AgentsPanel, SoakPanel } from '../components/HealthPanels'
import { useDesk } from '../context/DeskContext'
import { formatMoney } from '../utils'

export function HealthPage() {
  const { data } = useDesk()
  const status = data?.status
  const metrics = data?.assessment?.metrics

  return (
    <main className="health-page">
      <div className="health-grid">
        <AgentsPanel />
        <SoakPanel />

        <div className="card health-stats">
          <h2>Runtime</h2>
          <dl className="health-dl">
            <div>
              <dt>Mode</dt>
              <dd>{status?.mode || '—'}</dd>
            </div>
            <div>
              <dt>Reconciliation</dt>
              <dd>{status?.reconciliation || '—'}</dd>
            </div>
            <div>
              <dt>MT5 bridge</dt>
              <dd className={status?.mt5_healthy ? 'pos' : 'neg'}>
                {status?.mt5_healthy ? 'Healthy' : 'Down'}
              </dd>
            </div>
            <div>
              <dt>Tick age</dt>
              <dd>{status?.tick_age_sec ? `${status.tick_age_sec}s` : '—'}</dd>
            </div>
            <div>
              <dt>Closed trades</dt>
              <dd>{metrics?.trades ?? '—'}</dd>
            </div>
            <div>
              <dt>Profit factor</dt>
              <dd>{metrics?.profit_factor ?? '—'}</dd>
            </div>
            <div>
              <dt>Max drawdown</dt>
              <dd>
                {metrics?.max_drawdown_pct != null
                  ? `${metrics.max_drawdown_pct}%`
                  : '—'}
              </dd>
            </div>
            <div>
              <dt>Equity</dt>
              <dd>{formatMoney(Number(data?.account.equity || 0))}</dd>
            </div>
          </dl>
        </div>
      </div>
    </main>
  )
}
