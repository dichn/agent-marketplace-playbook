import { apiClient } from './client'
import type { CatalogResponse } from '@/types/agent'

export async function getCatalog(): Promise<CatalogResponse> {
  const { data } = await apiClient.get<CatalogResponse>('/v1/catalog')
  return data
}
