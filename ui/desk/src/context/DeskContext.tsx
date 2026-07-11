import { createContext, useContext } from 'react'
import type { DeskData } from '../hooks/useDeskData'
import type { Credentials } from '../types'

export type DeskContextValue = {
  creds: Credentials
  data: DeskData | null
  loading: boolean
  refresh: () => void
  symbol: string
  setSymbol: (s: string) => void
  autoRefresh: boolean
  refreshMs: number
  theme: 'dark' | 'light'
  dailyPnl: number
  onHalt: () => Promise<void>
  onClearHalt: () => Promise<void>
  onCloseAll: () => Promise<void>
  onApprove: (id: string, approve: boolean) => Promise<void>
}

const DeskContext = createContext<DeskContextValue | null>(null)

export function DeskProvider({
  value,
  children,
}: {
  value: DeskContextValue
  children: React.ReactNode
}) {
  return <DeskContext.Provider value={value}>{children}</DeskContext.Provider>
}

export function useDesk() {
  const ctx = useContext(DeskContext)
  if (!ctx) throw new Error('useDesk outside DeskProvider')
  return ctx
}
