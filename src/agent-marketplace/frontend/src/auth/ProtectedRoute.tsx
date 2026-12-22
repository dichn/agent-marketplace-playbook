import type { ReactNode } from 'react'
import { useAuth } from './useAuth'
import { LoadingScreen } from '@/components/LoadingScreen'
import { LoginPage } from '@/pages/LoginPage'

interface Props {
  children: ReactNode
  requiredRoles?: string[]
}

export function ProtectedRoute({ children, requiredRoles }: Props) {
  const { isInitializing, isAuthenticated, userProfile } = useAuth()

  if (isInitializing) {
    return <LoadingScreen message="Initializing session..." />
  }

  if (!isAuthenticated) {
    return <LoginPage />
  }

  if (requiredRoles && requiredRoles.length > 0) {
    const hasRole = requiredRoles.some((role) => userProfile.roles.includes(role))
    if (!hasRole) {
      return <LoginPage accessDenied />
    }
  }

  return <>{children}</>
}
