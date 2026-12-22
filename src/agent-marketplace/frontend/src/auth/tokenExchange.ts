import keycloak from './keycloak'

export interface TokenExchangeResult {
  accessToken: string
  tokenType: string
  expiresIn: number
}

/**
 * OAuth 2.0 Token Exchange (RFC 8693) — exchanges the user's access token
 * for a downscoped token targeting a specific agentic service audience.
 * The user's credentials are never forwarded; only a derived, scoped token is.
 */
export async function exchangeToken(targetServiceAudience: string): Promise<TokenExchangeResult> {
  await ensureFreshToken()

  const tokenEndpoint = `${import.meta.env.VITE_KEYCLOAK_URL}/realms/${
    import.meta.env.VITE_KEYCLOAK_REALM
  }/protocol/openid-connect/token`

  const params = new URLSearchParams({
    grant_type: 'urn:ietf:params:oauth:grant-type:token-exchange',
    client_id: import.meta.env.VITE_KEYCLOAK_CLIENT_ID,
    subject_token: keycloak.token!,
    subject_token_type: 'urn:ietf:params:oauth:token-type:access_token',
    requested_token_type: 'urn:ietf:params:oauth:token-type:access_token',
    audience: targetServiceAudience,
  })

  const response = await fetch(tokenEndpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: params.toString(),
  })

  if (!response.ok) {
    const error = await response.text()
    throw new Error(`Token exchange failed for audience "${targetServiceAudience}": ${error}`)
  }

  const data = await response.json() as {
    access_token: string
    token_type: string
    expires_in: number
  }

  return {
    accessToken: data.access_token,
    tokenType: data.token_type,
    expiresIn: data.expires_in,
  }
}

// Proactively refreshes the user token if it expires within 30 seconds.
async function ensureFreshToken(): Promise<void> {
  if (!keycloak.authenticated) {
    throw new Error('User is not authenticated')
  }
  try {
    await keycloak.updateToken(30)
  } catch {
    keycloak.login()
    throw new Error('Session expired — redirecting to login')
  }
}
