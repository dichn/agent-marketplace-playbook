export interface NamespaceStatusResponse {
  namespace: string
  ready: boolean
}

export interface NamespaceCreateResponse {
  namespace: string
  created: boolean
}
