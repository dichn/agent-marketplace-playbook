import { useEffect, useState } from 'react'
import { createDeployment } from '@/api/deployments'
import { getUserLlmConfig } from '@/api/llmConfig'
import { ApiError } from '@/api/client'
import { Button } from '@/components/Button'
import { Modal } from '@/components/Modal'
import type { Agent } from '@/types/agent'
import css from './DeployWizard.module.css'

interface Props {
  agent: Agent
  onClose: () => void
  onDeployed: () => void
}

const SENSITIVE_PATTERN = /key|secret|token|password/i

const DNS_NAME_PATTERN = /^[a-z0-9]([a-z0-9-]{0,38}[a-z0-9])?$/

// Env var names the backend can auto-fill from a caller's pre-provisioned
// llm-config-<username> ConfigMap (see llm_config_service.py). If an
// agent's entire env schema is drawn from this set AND the caller has such
// a ConfigMap, the wizard skips asking for them — the backend fills them
// in itself at deploy time.
const AUTO_FILLABLE_LLM_KEYS = new Set(['LLM_API_KEY', 'LLM_API_BASE', 'LLM_MODEL_ID', 'LLM_MODEL_NAME'])

export function DeployWizard({ agent, onClose, onDeployed }: Props) {
  const [name, setName] = useState('')
  const [env, setEnv] = useState<Record<string, string>>({})
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [hasLlmConfig, setHasLlmConfig] = useState<boolean | null>(null)

  const requiredVars = agent.env.required
  const optionalVars = agent.env.optional
  const allEnvKeys = [...requiredVars, ...optionalVars]
  const allEnvKeysAreAutoFillable = allEnvKeys.length > 0 && allEnvKeys.every((key) => AUTO_FILLABLE_LLM_KEYS.has(key))

  useEffect(() => {
    if (!allEnvKeysAreAutoFillable) return
    let cancelled = false
    getUserLlmConfig().then((config) => {
      if (!cancelled) setHasLlmConfig(config !== null)
    })
    return () => {
      cancelled = true
    }
    // Only depends on whether this agent's schema is eligible at all —
    // re-checking on every keystroke elsewhere isn't needed.
  }, [allEnvKeysAreAutoFillable])

  const checkingLlmConfig = allEnvKeysAreAutoFillable && hasLlmConfig === null
  const skipEnvFields = allEnvKeysAreAutoFillable && hasLlmConfig === true

  function updateEnv(key: string, value: string) {
    setEnv((prev) => ({ ...prev, [key]: value }))
  }

  async function handleSubmit() {
    const trimmedName = name.trim()
    if (!trimmedName) {
      setError('Please provide a deployment name.')
      return
    }
    if (!DNS_NAME_PATTERN.test(trimmedName)) {
      setError('Name must be 1–40 lowercase letters, numbers, or hyphens, starting and ending with alphanumeric.')
      return
    }

    if (!skipEnvFields) {
      const missing = requiredVars.filter((key) => !env[key]?.trim())
      if (missing.length > 0) {
        setError(`Please provide a value for: ${missing.join(', ')}`)
        return
      }
    }

    setSubmitting(true)
    setError(null)
    try {
      const filledEnv = skipEnvFields
        ? {}
        : Object.fromEntries(Object.entries(env).filter(([, value]) => value.trim().length > 0))
      await createDeployment({ agentId: agent.id, name: trimmedName, env: filledEnv })
      onDeployed()
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Failed to deploy agent')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      title={`Deploy ${agent.displayName}`}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button variant="primary" onClick={handleSubmit} loading={submitting}>
            Deploy
          </Button>
        </>
      }
    >
      <p className={css.description}>{agent.description}</p>

      <div className={css.section}>
        <h3 className={css.sectionTitle}>Deployment name</h3>
        <label className={css.field}>
          <span className={css.fieldLabel}>
            AGENT NAME
            <span className={css.fieldRequired}>*</span>
          </span>
          <input
            className={css.fieldInput}
            type="text"
            value={name}
            onChange={(event) => setName(event.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ''))}
            autoComplete="off"
            autoFocus
            placeholder="Required"
          />
        </label>
      </div>

      {checkingLlmConfig ? (
        <p className={css.autoFillNotice}>Checking your LLM configuration...</p>
      ) : skipEnvFields ? (
        <p className={css.autoFillNotice}>
          Your LLM configuration will be applied automatically from your API Keys settings — no need to enter it
          here.
        </p>
      ) : (
        <>
          {requiredVars.length > 0 && (
            <div className={css.section}>
              <h3 className={css.sectionTitle}>Required configuration</h3>
              {requiredVars.map((key) => (
                <EnvField key={key} name={key} value={env[key] ?? ''} onChange={updateEnv} required />
              ))}
            </div>
          )}

          {optionalVars.length > 0 && (
            <div className={css.section}>
              <h3 className={css.sectionTitle}>Optional configuration</h3>
              {optionalVars.map((key) => (
                <EnvField key={key} name={key} value={env[key] ?? ''} onChange={updateEnv} />
              ))}
            </div>
          )}
        </>
      )}

      {error && (
        <p className={css.error} role="alert">
          {error}
        </p>
      )}
    </Modal>
  )
}

interface EnvFieldProps {
  name: string
  value: string
  onChange: (key: string, value: string) => void
  required?: boolean
}

function EnvField({ name, value, onChange, required = false }: EnvFieldProps) {
  const isSensitive = SENSITIVE_PATTERN.test(name)
  return (
    <label className={css.field}>
      <span className={css.fieldLabel}>
        {name}
        {required && <span className={css.fieldRequired}>*</span>}
      </span>
      <input
        className={css.fieldInput}
        type={isSensitive ? 'password' : 'text'}
        value={value}
        onChange={(event) => onChange(name, event.target.value)}
        autoComplete="off"
        placeholder={required ? 'Required' : 'Optional'}
      />
    </label>
  )
}
