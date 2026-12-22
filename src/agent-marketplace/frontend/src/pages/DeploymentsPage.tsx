import { useCallback, useEffect, useState } from 'react'
import { deleteDeployment, listDeployments, patchDeployment } from '@/api/deployments'
import { ApiError } from '@/api/client'
import { ActionMenu, DeleteIcon, RestartIcon, StopIcon } from '@/components/ActionMenu'
import { StatusBadge } from '@/components/Badge'
import { EmptyState } from '@/components/EmptyState'
import { LoadingScreen } from '@/components/LoadingScreen'
import { useNamespace } from '@/hooks/useNamespace'
import type { Deployment, DeploymentAction } from '@/types/deployment'
import css from './DeploymentsPage.module.css'

const POLL_INTERVAL_MS = 8_000

/**
 * Auto-deployed agents (e.g. OpenClaw) prefix the K8s/Helm release name with
 * their agent type (`openclaw-{userInput}` — see deployment_service.py's
 * _deploy_openclaw) so releases don't collide across users. Strip that
 * prefix back off for display, so the table shows what the user actually
 * typed in the Deploy Wizard rather than the internal release name.
 */
function friendlyDeploymentName(deployment: Deployment): string {
  const prefix = `${deployment.agentId.split('-')[0]}-`
  return deployment.name.startsWith(prefix) ? deployment.name.slice(prefix.length) : deployment.name
}

export function DeploymentsPage() {
  const namespaceState = useNamespace()
  const [deployments, setDeployments] = useState<Deployment[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [pendingAction, setPendingAction] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      const data = await listDeployments()
      setDeployments(data)
      setError(null)
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to load deployments')
    }
  }, [])

  useEffect(() => {
    if (namespaceState.phase !== 'ready') return
    refresh()
    const interval = setInterval(refresh, POLL_INTERVAL_MS)
    return () => clearInterval(interval)
  }, [namespaceState.phase, refresh])

  async function handleAction(deployment: Deployment, action: DeploymentAction) {
    setPendingAction(`${deployment.id}:${action}`)
    try {
      await patchDeployment(deployment.id, action)
      await refresh()
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : `Failed to ${action} deployment`)
    } finally {
      setPendingAction(null)
    }
  }

  async function handleDelete(deployment: Deployment) {
    if (!window.confirm(`Delete deployment "${deployment.name}"? This cannot be undone.`)) return
    setPendingAction(`${deployment.id}:delete`)
    try {
      await deleteDeployment(deployment.id)
      await refresh()
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to delete deployment')
    } finally {
      setPendingAction(null)
    }
  }

  if (namespaceState.phase === 'checking' || namespaceState.phase === 'provisioning') {
    return (
      <LoadingScreen
        message={namespaceState.phase === 'provisioning' ? 'Setting up your namespace...' : 'Checking namespace...'}
      />
    )
  }

  if (namespaceState.phase === 'unavailable') {
    return (
      <EmptyState
        title="Cluster unavailable"
        message={`Deployments require a connected cluster. ${namespaceState.message}`}
      />
    )
  }

  return (
    <div className={css.root}>
      <header className={css.header}>
        <div>
          <h1 className={css.title}>Deployments</h1>
          <p className={css.subtitle}>Manage your active agent instances.</p>
        </div>
      </header>

      {error && <p className={css.error} role="alert">{error}</p>}

      {deployments === null ? (
        <LoadingScreen message="Loading deployments..." />
      ) : deployments.length === 0 ? (
        <EmptyState
          title="No deployments yet"
          message="Deploy an agent from the Catalog to see it here."
        />
      ) : (
        <table className={css.table}>
          <thead>
            <tr>
              <th className={css.colName}>Name</th>
              <th className={css.colType}>Agent Type</th>
              <th className={css.colStatus}>Status</th>
              <th className={css.colUrl}>Agent URL</th>
              <th className={css.colActions} aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {deployments.map((deployment) => (
              <tr key={deployment.id}>
                <td>
                  <span className={css.name}>{friendlyDeploymentName(deployment)}</span>
                </td>
                <td>{deployment.agentDisplayName}</td>
                <td>
                  <StatusBadge status={deployment.status} />
                </td>
                <td>
                  {deployment.url ? (
                    <a
                      href={deployment.url}
                      target="_blank"
                      rel="noreferrer"
                      className={css.link}
                      title={deployment.url}
                    >
                      Agent Endpoint
                      <ExternalLinkIcon className={css.linkIcon} />
                    </a>
                  ) : (
                    <span className={css.noUrl}>Not available</span>
                  )}
                </td>
                <td className={css.actionsCell}>
                  <ActionMenu
                    loading={pendingAction?.startsWith(`${deployment.id}:`) ?? false}
                    disabled={pendingAction !== null && !pendingAction.startsWith(`${deployment.id}:`)}
                    items={[
                      {
                        key: 'stop',
                        label: 'Stop',
                        icon: StopIcon,
                        onSelect: () => handleAction(deployment, 'stop'),
                        disabled: deployment.status === 'Stopped',
                      },
                      {
                        key: 'restart',
                        label: 'Restart',
                        icon: RestartIcon,
                        onSelect: () => handleAction(deployment, 'restart'),
                      },
                      {
                        key: 'delete',
                        label: 'Delete',
                        icon: DeleteIcon,
                        onSelect: () => handleDelete(deployment),
                        danger: true,
                      },
                    ]}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}

function ExternalLinkIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path
        d="M6.5 3.5H3.5A1.5 1.5 0 0 0 2 5v7.5A1.5 1.5 0 0 0 3.5 14H11a1.5 1.5 0 0 0 1.5-1.5V9.5M9.5 2.5H13.5V6.5M13 3L7.5 8.5"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}
