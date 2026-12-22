import axios from 'axios'
import keycloak from '@/auth/keycloak'
import { DEV_AUTH_TOKEN, isDevAuthBypassRequested } from '@/auth/devAuth'

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
})

apiClient.interceptors.request.use(async (config) => {
  if (isDevAuthBypassRequested()) {
    config.headers.set('Authorization', `Bearer ${DEV_AUTH_TOKEN}`)
    return config
  }

  if (keycloak.authenticated) {
    try {
      await keycloak.updateToken(30)
    } catch {
      // Token refresh failed — request will proceed unauthenticated and the
      // backend will reject it; AuthProvider's own refresh loop handles logout.
    }
    if (keycloak.token) {
      config.headers.set('Authorization', `Bearer ${keycloak.token}`)
    }
  }
  return config
})

export class ApiError extends Error {
  status: number
  detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.status = status
    this.detail = detail
  }
}

function toApiError(error: unknown): ApiError {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status ?? 0
    const detail = (error.response?.data as { detail?: string } | undefined)?.detail ?? error.message
    return new ApiError(status, detail)
  }
  return new ApiError(0, error instanceof Error ? error.message : 'Unknown error')
}

// Every request rejects with an ApiError so callers can branch on `.status`
// without needing to know about axios.
apiClient.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(toApiError(error)),
)
