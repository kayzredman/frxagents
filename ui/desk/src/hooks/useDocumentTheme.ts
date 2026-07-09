import { useEffect, useState } from 'react'

export function useDocumentTheme(): 'dark' | 'light' {
  const [theme, setTheme] = useState<'dark' | 'light'>(() =>
    document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark',
  )

  useEffect(() => {
    const obs = new MutationObserver(() => {
      setTheme(
        document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark',
      )
    })
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    return () => obs.disconnect()
  }, [])

  return theme
}
