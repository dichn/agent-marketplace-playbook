import { useEffect, useState } from 'react'
import { ApiError } from '@/api/client'
import { createNamespace, getNamespaceStatus } from '@/api/namespace'

type NamespaceState =
  | { phase: 'checking' }
  | { phase: 'provisioning' }
  | { phase: 'ready'; namespace: string }
  | { phase: 'unavailable'; message: string }

/**
 * Ensures the authenticated user's dedicated namespace exists (PRD 3.4),
 * provisioning it on first use. Resolves to `unavailable` (rather than
 * throwing) when the cluster can't be reached, so pages can degrade
 * gracefully instead of blocking the whole app.
 */
export function useNamespace(): NamespaceState {
  const [state, setState] = useState<NamespaceState>({ phase: 'checking' })

  useEffect(() => {
    let cancelled = false

    async function ensureNamespace() {
      try {
        const existing = await getNamespaceStatus()
        if (cancelled) return
        if (existing) {
          setState({ phase: 'ready', namespace: existing.namespace })
          return
        }
        setState({ phase: 'provisioning' })
        const created = await createNamespace()
        if (cancelled) return
        setState({ phase: 'ready', namespace: created.namespace })
      } catch (error) {
        if (cancelled) return
        const message = error instanceof ApiError ? error.detail : 'Unable to reach the cluster'
        setState({ phase: 'unavailable', message })
      }
    }

    ensureNamespace()
    return () => {
      cancelled = true
    }
  }, [])

  return state
}
