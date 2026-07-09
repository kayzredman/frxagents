import { useEffect, useRef, useState } from 'react'

type ThemeMode = 'system' | 'light' | 'dark'

const THEME_KEY = 'frx-theme'

function resolveTheme(mode: ThemeMode): 'dark' | 'light' {
  if (mode === 'light') return 'light'
  if (mode === 'dark') return 'dark'
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

type Props = {
  autoRefresh: boolean
  refreshMs: number
  notifyEnabled: boolean
  onToggleNotify: () => void
  onToggleAuto: () => void
  onRerun: () => void
  onClearCache: () => void
}

export function SettingsMenu({
  autoRefresh,
  refreshMs,
  notifyEnabled,
  onToggleNotify,
  onToggleAuto,
  onRerun,
  onClearCache,
}: Props) {
  const [open, setOpen] = useState(false)
  const [themeMode, setThemeMode] = useState<ThemeMode>(
    () => (localStorage.getItem(THEME_KEY) as ThemeMode) || 'dark',
  )
  const wrapRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const applied = resolveTheme(themeMode)
    if (applied === 'light') {
      document.documentElement.setAttribute('data-theme', 'light')
    } else {
      document.documentElement.removeAttribute('data-theme')
    }
    localStorage.setItem(THEME_KEY, themeMode)
  }, [themeMode])

  useEffect(() => {
    if (themeMode !== 'system') return
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const handler = () => {
      if (mq.matches) {
        document.documentElement.removeAttribute('data-theme')
      } else {
        document.documentElement.setAttribute('data-theme', 'light')
      }
    }
    mq.addEventListener('change', handler)
    return () => mq.removeEventListener('change', handler)
  }, [themeMode])

  useEffect(() => {
    const onDoc = () => setOpen(false)
    document.addEventListener('click', onDoc)
    return () => document.removeEventListener('click', onDoc)
  }, [])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) {
        return
      }
      if (e.key === 'r' || e.key === 'R') onRerun()
      if (e.key === 'c' || e.key === 'C') onClearCache()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onRerun, onClearCache])

  return (
    <div className="menu-wrap" ref={wrapRef}>
      <button
        className="btn icon-btn"
        type="button"
        aria-label="Settings"
        onClick={(e) => {
          e.stopPropagation()
          setOpen((v) => !v)
        }}
      >
        ⋮
      </button>
      <div className={`menu-dropdown${open ? ' open' : ''}`} onClick={(e) => e.stopPropagation()}>
        <div className="theme-row">
          {(['system', 'light', 'dark'] as const).map((mode) => (
            <button
              key={mode}
              className={`theme-btn${themeMode === mode ? ' active' : ''}`}
              type="button"
              onClick={() => setThemeMode(mode)}
            >
              {mode === 'system' && (
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <circle cx="12" cy="12" r="9" />
                  <path d="M12 3v18" />
                </svg>
              )}
              {mode === 'light' && (
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <circle cx="12" cy="12" r="4" />
                  <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
                </svg>
              )}
              {mode === 'dark' && (
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
                </svg>
              )}
              {mode[0].toUpperCase() + mode.slice(1)}
            </button>
          ))}
        </div>
        <button
          className="menu-item"
          type="button"
          onClick={() => {
            onRerun()
            setOpen(false)
          }}
        >
          Rerun <kbd>R</kbd>
        </button>
        <button className="menu-item" type="button" onClick={onToggleAuto}>
          <span>Auto rerun</span>
          <span
            className={`toggle${autoRefresh ? ' on' : ''}`}
            role="switch"
            aria-checked={autoRefresh}
          />
        </button>
        <button className="menu-item" type="button" onClick={onToggleNotify}>
          <span>Signal alerts</span>
          <span
            className={`toggle${notifyEnabled ? ' on' : ''}`}
            role="switch"
            aria-checked={notifyEnabled}
          />
        </button>
        <button
          className="menu-item"
          type="button"
          onClick={() => {
            onClearCache()
            setOpen(false)
          }}
        >
          Clear cache <kbd>C</kbd>
        </button>
        <button className="menu-item" type="button" onClick={() => window.print()}>
          Print
        </button>
        <div className="menu-footer">
          frxagents desk · auto {refreshMs / 1000}s
        </div>
      </div>
    </div>
  )
}

export function useResolvedTheme(): 'dark' | 'light' {
  const mode = (localStorage.getItem(THEME_KEY) as ThemeMode) || 'dark'
  return resolveTheme(mode)
}
