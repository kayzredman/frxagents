import { GATE_LABELS } from '../types'
import { heartbeatState } from '../utils'
import { useDesk } from '../context/DeskContext'

export function AgentsPanel() {
  const { data } = useDesk()
  const status = data?.status

  return (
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
  )
}

export function SoakPanel() {
  const { data } = useDesk()
  const assessment = data?.assessment
  const passed = assessment?.gates_passed ?? 0
  const total = assessment?.gates_total ?? 6
  const progress = total ? (passed / total) * 100 : 0

  return (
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
  )
}
