import { useCallback, useEffect, useRef } from 'react'
import { api } from '../api'
import type { Credentials, Decision } from '../types'

const NOTIFY_KEY = 'frx-notify-enabled'

function urlBase64ToUint8Array(base64String: string): Uint8Array {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4)
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/')
  const raw = window.atob(base64)
  const arr = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; ++i) {
    arr[i] = raw.charCodeAt(i)
  }
  return arr
}

export function loadNotifyEnabled(): boolean {
  return localStorage.getItem(NOTIFY_KEY) === '1'
}

export function saveNotifyEnabled(on: boolean) {
  localStorage.setItem(NOTIFY_KEY, on ? '1' : '0')
}

function shouldNotifyDecision(d: Decision): boolean {
  return d.signal_action !== 'HOLD'
}

function formatDecisionNotification(d: Decision): { title: string; body: string } {
  const title = `frxagents · ${d.symbol} ${d.signal_action}`
  const parts = [d.strategy_name, d.regime].filter(Boolean)
  if (d.risk_status === 'VETO' && d.risk_reason) {
    parts.push(`veto: ${d.risk_reason}`)
  } else if (d.risk_status === 'APPROVE') {
    parts.push('approved')
  }
  return { title, body: parts.join(' · ') || 'New signal' }
}

function showLocalNotification(title: string, body: string) {
  if (!('Notification' in window) || Notification.permission !== 'granted') return
  new Notification(title, { body, icon: '/favicon.svg' })
}

export async function subscribeWebPush(creds: Credentials): Promise<boolean> {
  if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
    return false
  }
  const perm = await Notification.requestPermission()
  if (perm !== 'granted') return false

  const { publicKey } = await api.getPublic<{ publicKey: string }>('/push/vapid-public-key')
  const reg = await navigator.serviceWorker.register('/sw.js')
  await navigator.serviceWorker.ready

  let sub = await reg.pushManager.getSubscription()
  if (!sub) {
    sub = await reg.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: urlBase64ToUint8Array(publicKey) as BufferSource,
    })
  }

  const json = sub.toJSON()
  await api.post('/push/subscribe', creds, {
    endpoint: json.endpoint,
    keys: json.keys,
    expirationTime: json.expirationTime ?? null,
  })
  return true
}

export async function unsubscribeWebPush(creds: Credentials): Promise<void> {
  if (!('serviceWorker' in navigator)) return
  const reg = await navigator.serviceWorker.getRegistration('/sw.js')
  const sub = await reg?.pushManager.getSubscription()
  if (!sub) return
  const json = sub.toJSON()
  try {
    await api.delete('/push/subscribe', creds, {
      endpoint: json.endpoint,
      keys: json.keys,
    })
  } catch {
    /* ignore */
  }
  await sub.unsubscribe()
}

export function useDecisionNotifications(
  decisions: Decision[] | undefined,
  enabled: boolean,
) {
  const seenRef = useRef<Set<number>>(new Set())
  const bootRef = useRef(true)

  useEffect(() => {
    if (!enabled || !decisions?.length) return

    if (bootRef.current) {
      decisions.forEach((d) => seenRef.current.add(d.id))
      bootRef.current = false
      return
    }

    for (const d of decisions) {
      if (seenRef.current.has(d.id)) continue
      seenRef.current.add(d.id)
      if (!shouldNotifyDecision(d)) continue
      const { title, body } = formatDecisionNotification(d)
      showLocalNotification(title, body)
    }
  }, [decisions, enabled])
}

export function useNotifyBootstrap(creds: Credentials | null, enabled: boolean) {
  const done = useRef(false)

  useEffect(() => {
    if (!enabled || !creds || done.current) return
    done.current = true
    subscribeWebPush(creds).catch(() => {
      done.current = false
    })
  }, [enabled, creds])
}

export function useNotifyToggle(creds: Credentials | null) {
  return useCallback(
    async (on: boolean) => {
      saveNotifyEnabled(on)
      if (!creds) return on
      if (on) {
        await subscribeWebPush(creds)
      } else {
        await unsubscribeWebPush(creds)
      }
      return on
    },
    [creds],
  )
}
