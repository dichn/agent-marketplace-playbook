export type DeploymentStatus = 'Running' | 'Stopped' | 'Error' | 'Pending' | 'Unknown'

export interface Deployment {
  id: string
  name: string
  agentId: string
  agentDisplayName: string
  owner: string
  namespace: string
  status: DeploymentStatus
  url: string | null
  createdAt: string | null
  replicas: number
  readyReplicas: number
}

export interface CreateDeploymentRequest {
  agentId: string
  name?: string
  env: Record<string, string>
}

export type DeploymentAction = 'stop' | 'restart'
