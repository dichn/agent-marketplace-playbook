import { useEffect, useState } from 'react'
import { getUserLlmConfig } from '@/api/llmConfig'
import { EmptyState } from '@/components/EmptyState'
import { LoadingScreen } from '@/components/LoadingScreen'
import type { LlmConfig } from '@/types/llmConfig'
import css from './LlmConfigPage.module.css'

export function LlmConfigPage() {
  const [config, setConfig] = useState<LlmConfig | null | 'loading'>('loading')

  useEffect(() => {
    let cancelled = false
    getUserLlmConfig().then((result) => {
      if (!cancelled) setConfig(result)
    })
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <div className={css.root}>
      <header className={css.header}>
        <div>
          <h1 className={css.title}>API Keys</h1>
          <p className={css.subtitle}>
            Your pre-configured LLM provider — applied automatically when you deploy an agent, so you don't
            need to enter it yourself.
          </p>
        </div>
      </header>

      {config === 'loading' ? (
        <LoadingScreen message="Loading your API configuration..." />
      ) : config === null ? (
        <EmptyState
          title="No LLM configuration yet"
          message="Your administrator hasn't set up an LLM provider for your account. You'll be asked to enter one manually when deploying an agent."
        />
      ) : (
        <div className={css.card}>
          <dl className={css.fields}>
            <div className={css.field}>
              <dt className={css.fieldLabel}>Model Name</dt>
              <dd className={css.fieldValue}>{config.modelName || <span className={css.muted}>Not set</span>}</dd>
            </div>
            <div className={css.field}>
              <dt className={css.fieldLabel}>Model ID</dt>
              <dd className={`${css.fieldValue} ${css.mono}`}>
                {config.modelId || <span className={css.muted}>Not set</span>}
              </dd>
            </div>
            <div className={css.field}>
              <dt className={css.fieldLabel}>API Base URL</dt>
              <dd className={`${css.fieldValue} ${css.mono}`}>{config.apiBase}</dd>
            </div>
            <div className={css.field}>
              <dt className={css.fieldLabel}>API Key</dt>
              <dd className={css.fieldValue}>
                <span className={`${css.keyBadge} ${config.hasApiKey ? css.keyConfigured : css.keyMissing}`}>
                  <span className={css.keyDot} aria-hidden="true" />
                  {config.hasApiKey ? 'Configured' : 'Not set'}
                </span>
              </dd>
            </div>
          </dl>
        </div>
      )}
    </div>
  )
}
