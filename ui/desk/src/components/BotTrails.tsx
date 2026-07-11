import { formatTime, shortSymbol } from '../utils'
import type { TrailEntry } from '../types'

export function BotTrails({ trails }: { trails: TrailEntry[] }) {
  return (
    <aside className="trails-panel card">
      <h2>Agent trails</h2>
      <p className="trails-sub muted-sm">Live reasoning from strategies and risk</p>
      <div className="trails-feed">
        {!trails.length ? (
          <p className="muted-sm">Waiting for bot activity…</p>
        ) : (
          trails.map((t) => (
            <article className={`trail-item tone-${t.tone}`} key={t.id}>
              <header>
                <span className="trail-agent">{t.agent}</span>
                {t.symbol ? <span className="trail-sym">{shortSymbol(t.symbol)}</span> : null}
                <time>{formatTime(t.ts)}</time>
              </header>
              <p>{t.message}</p>
            </article>
          ))
        )}
      </div>
    </aside>
  )
}
