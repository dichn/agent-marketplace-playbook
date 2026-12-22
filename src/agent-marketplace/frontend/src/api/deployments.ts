import { apiClient } from './client'
import type { CreateDeploymentRequest, Deployment, DeploymentAction } from '@/types/deployment'

export async function listDeployments(): Promise<Deployment[]> {
  const { data } = await apiClient.get<Deployment[]>('/v1/deployments')
  return data
}

export async function createDeployment(request: CreateDeploymentRequest): Promise<Deployment> {
  const { data } = await apiClient.post<Deployment>('/v1/deployments', request)
  return data
}

export async function patchDeployment(deploymentId: string, action: DeploymentAction): Promise<Deployment> {
  const { data } = await apiClient.patch<Deployment>(`/v1/deployments/${deploymentId}`, { action })
  return data
}

export async function deleteDeployment(deploymentId: string): Promise<void> {
  await apiClient.delete(`/v1/deployments/${deploymentId}`)
}
