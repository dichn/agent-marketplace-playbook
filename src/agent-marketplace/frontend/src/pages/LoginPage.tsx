import { useAuth } from '@/auth/useAuth'
import css from './LoginPage.module.css'

interface Props {
  accessDenied?: boolean
}

export function LoginPage({ accessDenied = false }: Props) {
  const { login } = useAuth()

  return (
    <div className={css.root}>
      {/* Left branding panel (desktop only) */}
      <aside className={css.panel} aria-hidden="true">
        <div className={css.panelLogo}>
          <div className={css.panelLogoIcon}>
            <AgentIcon />
          </div>
          <span className={css.panelLogoText}>Agent Marketplace</span>
        </div>

        <div className={css.panelBody}>
          <h1 className={css.panelTagline}>
            Discover, deploy &amp; manage{' '}
            <span className={css.panelTaglineAccent}>AI agents</span>
            {' '}at enterprise scale.
          </h1>
          <p className={css.panelSubtitle}>
            Your organisation's single pane of glass for autonomous agent operations
            — from discovery through deployment to production governance.
          </p>
          <ul className={css.panelFeatures}>
            {FEATURES.map((f) => (
              <li key={f} className={css.panelFeature}>
                <span className={css.panelFeatureDot} />
                {f}
              </li>
            ))}
          </ul>
        </div>
      </aside>

      {/* Right sign-in panel */}
      <main className={css.form}>
        <div className={css.formInner}>
          {/* Mobile logo */}
          <div className={css.mobileLogo}>
            <div className={css.mobileLogoIcon}>
              <AgentIcon size={16} />
            </div>
            <span className={css.mobileLogoText}>Agent Marketplace</span>
          </div>

          <header className={css.formHeader}>
            <h2 className={css.formTitle}>
              {accessDenied ? 'Access restricted' : 'Welcome back'}
            </h2>
            <p className={css.formSubtitle}>
              {accessDenied
                ? 'Your account does not have the required permissions.'
                : 'Sign in with your enterprise credentials to continue.'}
            </p>
          </header>

          {accessDenied && (
            <div className={css.accessDenied} role="alert">
              <span className={css.accessDeniedIcon}>⚠</span>
              <div className={css.accessDeniedBody}>
                <span className={css.accessDeniedTitle}>Insufficient permissions</span>
                <span className={css.accessDeniedMessage}>
                  Contact your administrator to request access to Agent Marketplace.
                </span>
              </div>
            </div>
          )}

          <div className={css.card}>
            <button className={css.ssoButton} onClick={login} type="button">
              <SsoIcon className={css.ssoButtonIcon} />
              Sign in with Enterprise SSO
            </button>

            <p className={css.securityNote}>
              <LockIcon className={css.securityNoteIcon} />
              You will be redirected to your organisation's identity provider.
              Credentials are never shared with agentic components — only scoped,
              time-limited tokens are used.
            </p>
          </div>

          <p className={css.formFooter}>
            By signing in you agree to your organisation's acceptable use policy.
          </p>
        </div>
      </main>
    </div>
  )
}

const FEATURES = [
  'One-click agent deployment with full lifecycle management',
  'Framework-agnostic — bring any agent to production',
  'Secure credential isolation — secrets never reach agents',
  'Real-time status monitoring with complete audit trails',
]

function AgentIcon({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <rect x="3" y="7" width="14" height="10" rx="2" fill="white" fillOpacity="0.9" />
      <circle cx="7.5" cy="12" r="1.5" fill="#0066cc" />
      <circle cx="12.5" cy="12" r="1.5" fill="#0066cc" />
      <path d="M10 3v4M7 3h6" stroke="white" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  )
}

function SsoIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M12 2L3 7v10l9 5 9-5V7L12 2z"
        fill="white"
        fillOpacity="0.2"
        stroke="white"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
      <path d="M12 7v10M7.5 9.5l9 5M7.5 14.5l9-5" stroke="white" strokeWidth="1.2" strokeLinecap="round" />
    </svg>
  )
}

function LockIcon({ className }: { className?: string }) {
  return (
    <svg className={className} width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true">
      <rect x="1.5" y="5.5" width="9" height="6" rx="1" stroke="currentColor" strokeWidth="1.2" />
      <path d="M3.5 5.5V4a2.5 2.5 0 0 1 5 0v1.5" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
    </svg>
  )
}
