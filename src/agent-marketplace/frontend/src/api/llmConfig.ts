import { apiClient } from './client'
import type { LlmConfig } from '@/types/llmConfig'

/**
 * Returns the caller's pre-provisioned LLM config, or null if none exists
 * (or the cluster is unreachable) -- callers should treat null as "fall
 * back to asking the user for LLM_API_KEY/LLM_API_BASE/etc. manually"
 * rather than an error, since most users may simply not have one.
 */
export async function getUserLlmConfig(): Promise<LlmConfig | null> {
  try {
    const { data } = await apiClient.get<LlmConfig | null>('/v1/user/llm-config')
    return data ?? null
  } catch {
    return null
  }
}
