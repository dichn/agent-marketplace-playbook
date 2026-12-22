import { createContext } from 'react'
import type KeycloakType from 'keycloak-js'
import type { TokenExchangeResult } from './tokenExchange'

export interface AuthContextValue {
  isAuthenticated: boolean
  isInitializing: boolean
  token: string | undefined
  userProfile: {
    username: string | undefined
    email: string | undefined
    firstName: string | undefined
    lastName: string | undefined
    roles: string[]
  }
  login: () => void
  logout: () => void
  exchangeToken: (targetServiceAudience: string) => Promise<TokenExchangeResult>
  keycloak: KeycloakType
}

export const AuthContext = createContext<AuthContextValue | null>(null)
