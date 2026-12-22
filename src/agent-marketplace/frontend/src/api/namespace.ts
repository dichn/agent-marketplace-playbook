import { apiClient, ApiError } from './client'
import type { NamespaceCreateResponse, NamespaceStatusResponse } from '@/types/namespace'

/** Returns null if the namespace has not been provisioned yet (404), rather than throwing. */
export async function getNamespaceStatus(): Promise<NamespaceStatusResponse | null> {
  try {
    const { data } = await apiClient.get<NamespaceStatusResponse>('/v1/user/namespace/status')
    return data
  } catch (error) {
    const apiError = error instanceof ApiError ? error : null
    if (apiError?.status === 404) return null
    throw error
  }
}

export async function createNamespace(): Promise<NamespaceCreateResponse> {
  const { data } = await apiClient.post<NamespaceCreateResponse>('/v1/user/namespace/create')
  return data
}
