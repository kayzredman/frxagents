export function heartbeatState(
  value: string | null | undefined,
  freshSec = 120,
  staleSec = 300,
): { state: 'green' | 'yellow' | 'red'; detail: string } {
  if (!value) {
    return { state: 'red', detail: 'no heartbeat' }
  }
  if (value === 'ok') {
    return { state: 'green', detail: 'ok' }
  }
  const age = Date.now() / 1000 - Number(value)
  if (Number.isNaN(age)) {
    return { state: 'yellow', detail: value }
  }
  const secs = Math.max(0, Math.floor(age))
  if (secs <= freshSec) {
    return { state: 'green', detail: `${secs}s ago` }
  }
  if (secs <= staleSec) {
    return { state: 'yellow', detail: `${secs}s ago` }
  }
  return { state: 'red', detail: `${secs}s ago` }
}

export function formatMoney(n: number): string {
  return n.toLocaleString('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
}

export function formatTime(ts: string): string {
  try {
    const d = new Date(ts)
    return d.toISOString().slice(11, 16)
  } catch {
    return ts
  }
}

export function shortSymbol(sym: string): string {
  return sym.replace(/m$/i, '').slice(0, 3).toUpperCase()
}
