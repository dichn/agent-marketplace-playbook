import { useState } from 'react'
import type { Agent } from '@/types/agent'
import { Button } from './Button'
import { Tag } from './Badge'
import css from './Card.module.css'

interface Props {
  agent: Agent
  onDeploy: (agent: Agent) => void
}

export function AgentCard({ agent, onDeploy }: Props) {
  // Catalog `logo` URLs are admin-supplied and may 404 or be unreachable
  // (e.g. sample/demo catalogs) — fall back to an initial-letter avatar
  // instead of a broken-image icon.
  const [logoFailed, setLogoFailed] = useState(false)
  const showLogoImage = Boolean(agent.logo) && !logoFailed

  return (
    <article className={css.root}>
      <div className={css.header}>
        <div className={css.logo}>
          {showLogoImage ? (
            <img src={agent.logo} alt="" className={css.logoImage} onError={() => setLogoFailed(true)} />
          ) : (
            <span className={css.logoFallback}>{agent.displayName.charAt(0)}</span>
          )}
        </div>
      </div>

      <h3 className={css.title}>{agent.displayName}</h3>
      <p className={css.description}>{agent.description}</p>

      {agent.labels.length > 0 && (
        <div className={css.tags}>
          {agent.labels.map((label) => (
            <Tag key={label}>{label}</Tag>
          ))}
        </div>
      )}

      <div className={css.footer}>
        <Button variant="primary" size="sm" onClick={() => onDeploy(agent)}>
          Deploy
        </Button>
      </div>
    </article>
  )
}
