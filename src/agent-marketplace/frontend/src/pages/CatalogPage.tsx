import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getCatalog } from '@/api/catalog'
import { ApiError } from '@/api/client'
import { AgentCard } from '@/components/Card'
import { EmptyState } from '@/components/EmptyState'
import { LoadingScreen } from '@/components/LoadingScreen'
import { DeployWizard } from './DeployWizard'
import type { Agent } from '@/types/agent'
import css from './CatalogPage.module.css'

export function CatalogPage() {
  const [agents, setAgents] = useState<Agent[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [activeLabel, setActiveLabel] = useState<string | null>(null)
  const [deployAgent, setDeployAgent] = useState<Agent | null>(null)
  const navigate = useNavigate()

  useEffect(() => {
    let cancelled = false
    getCatalog()
      .then((response) => {
        if (!cancelled) setAgents(response.agents)
      })
      .catch((err: unknown) => {
        if (cancelled) return
        setError(err instanceof ApiError ? err.detail : 'Failed to load the agent catalog')
      })
    return () => {
      cancelled = true
    }
  }, [])

  const labels = useMemo(() => {
    if (!agents) return []
    return Array.from(new Set(agents.flatMap((agent) => agent.labels))).sort()
  }, [agents])

  const filteredAgents = useMemo(() => {
    if (!agents) return []
    const query = search.trim().toLowerCase()
    return agents.filter((agent) => {
      const matchesQuery =
        query.length === 0 ||
        agent.displayName.toLowerCase().includes(query) ||
        agent.description.toLowerCase().includes(query)
      const matchesLabel = activeLabel === null || agent.labels.includes(activeLabel)
      return matchesQuery && matchesLabel
    })
  }, [agents, search, activeLabel])

  if (error) {
    return <EmptyState title="Couldn't load the catalog" message={error} />
  }

  if (agents === null) {
    return <LoadingScreen message="Loading agent catalog..." />
  }

  return (
    <div className={css.root}>
      <header className={css.header}>
        <div>
          <h1 className={css.title}>Agent Catalog</h1>
          <p className={css.subtitle}>Discover pre-configured AI agents ready to deploy to your namespace.</p>
        </div>
        <input
          className={css.search}
          type="search"
          placeholder="Search agents..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </header>

      {labels.length > 0 && (
        <div className={css.labelFilters}>
          <button
            className={`${css.labelChip} ${activeLabel === null ? css.labelChipActive : ''}`}
            onClick={() => setActiveLabel(null)}
            type="button"
          >
            All
          </button>
          {labels.map((label) => (
            <button
              key={label}
              className={`${css.labelChip} ${activeLabel === label ? css.labelChipActive : ''}`}
              onClick={() => setActiveLabel(label)}
              type="button"
            >
              {label}
            </button>
          ))}
        </div>
      )}

      {filteredAgents.length === 0 ? (
        <EmptyState title="No agents match your search" message="Try a different search term or filter." />
      ) : (
        <div className={css.grid}>
          {filteredAgents.map((agent) => (
            <AgentCard key={agent.id} agent={agent} onDeploy={setDeployAgent} />
          ))}
        </div>
      )}

      {deployAgent && (
        <DeployWizard
          agent={deployAgent}
          onClose={() => setDeployAgent(null)}
          onDeployed={() => {
            setDeployAgent(null)
            navigate('/deployments')
          }}
        />
      )}
    </div>
  )
}
