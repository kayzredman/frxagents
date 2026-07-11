export type Credentials = { user: string; password: string }

export type SystemStatus = {
  halt: boolean
  mt5_healthy: boolean
  reconciliation: string | null
  tick_age_sec: string | null
  equity_day_start: string | null
  heartbeats: Record<string, string | null>
  regimes: Record<string, string | null>
  mode: string
  symbols: string[]
  timeframe: string
}

export type Account = {
  balance: number
  equity: number
  [key: string]: unknown
}

export type TrailEntry = {
  id: string
  ts: string
  agent: string
  symbol: string | null
  kind: string
  message: string
  tone: 'neutral' | 'veto' | 'signal' | 'execute' | 'alert'
}

export type Assessment = Promotion & {
  verdict: 'soak_early' | 'soak_in_progress' | 'ready_for_human_review'
  live_promotion_blocked: boolean
  live_requires_manual_review: boolean
  blockers: string[]
  recommendation: string
  gate_labels?: Record<string, string>
}

export type Promotion = {
  gates: Record<string, boolean>
  gates_passed: number
  gates_total: number
  metrics?: Record<string, number>
}

export type Decision = {
  id: number
  ts: string
  symbol: string
  strategy_name: string
  regime: string
  signal_action: string
  risk_status: string
  risk_reason: string | null
}

export type Position = {
  symbol: string
  type: string
  volume: number
  price_open: number
  price_current?: number
  sl?: number
  tp?: number
  profit?: number
  ticket?: number
  magic?: number
}

export type PendingItem = {
  decision_id: string
  symbol: string
  action: string
  strategy_name: string
  lots: number
  status: string
}

export type ChartBar = {
  time: number
  open: number
  high: number
  low: number
  close: number
}

export type ChartPayload = {
  symbol: string
  timeframe: string
  bars: ChartBar[]
  tick: { bid?: number; ask?: number }
  levels: {
    resistance: number[]
    support: number[]
    pivot: number | null
  }
  regime: string | null
  last_decision: {
    signal_action?: string
    strategy_name?: string
    regime?: string
  } | null
  positions: Position[]
}

export const GATE_LABELS: Record<string, string> = {
  trades_30: '≥ 30 trades',
  profit_factor_1_2: 'Profit factor ≥ 1.2',
  max_drawdown_8pct: 'Max drawdown ≤ 8%',
  reconciliation_7d: '7d reconciliation OK',
  mt5_healthy: 'MT5 healthy',
  not_halted: 'Not halted',
}

export type ReportSummary = {
  closed_pnl: number
  equity_start: number | null
  equity_end: number | null
  equity_change: number | null
  trades: number
  wins: number
  losses: number
  win_rate_pct: number
  profit_factor: number | null
  max_drawdown_pct: number
}

export type ReportBreakdownRow = {
  name: string
  trades: number
  wins: number
  win_rate_pct: number
  net_pnl: number
  avg_hold_min: number
}

export type ReportTrade = {
  ts: string
  symbol: string
  strategy: string
  regime: string
  outcome: string
  pnl: number
  exit_reason: string | null
  hold_min: number
}

export type ReportPayload = {
  period: { days: number; from: string; to: string }
  summary: ReportSummary
  daily_pnl: Array<{ day: string; pnl: number }>
  equity_series: Array<{ day: string; equity: number }>
  by_strategy: ReportBreakdownRow[]
  by_symbol: ReportBreakdownRow[]
  signal_funnel: {
    holds: number
    signals: number
    approved: number
    vetoed: number
    top_vetoes: Array<{ reason: string; count: number }>
  }
  trades: ReportTrade[]
  reconciliation: { ok_days: number; drift_days: number }
}
