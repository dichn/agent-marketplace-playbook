/** Read-only summary of a user's pre-provisioned LLM provider config (see
 * backend/app/services/llm_config_service.py). Never includes the raw API
 * key -- only whether one is set. */
export interface LlmConfig {
  modelId: string
  modelName: string
  apiBase: string
  hasApiKey: boolean
}
