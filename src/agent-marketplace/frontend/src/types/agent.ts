export interface AgentEnvSpec {
  required: string[]
  optional: string[]
}

export interface AgentDeploymentSpec {
  type: 'helm' | 'k8s'
  chartRepository?: string
  chartName?: string
  chartVersion?: string
  image?: string
  port?: number
  autoDeploySupported?: boolean
}

export interface Agent {
  id: string
  displayName: string
  description: string
  logo?: string
  labels: string[]
  deployment: AgentDeploymentSpec
  env: AgentEnvSpec
}

export interface CatalogResponse {
  agents: Agent[]
}
