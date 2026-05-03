import { LogOut, RefreshCw } from 'lucide-react'

export default function PageHeader({
  eyebrow,
  title,
  description,
  onRefresh,
  isRefreshing = false,
  onLogout,
}: {
  eyebrow: string
  title: string
  description: string
  onRefresh: () => void | Promise<void>
  isRefreshing?: boolean
  onLogout?: () => void | Promise<void>
}) {
  return (
    <header className="hero-header">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      <div className="button-row header-actions">
        {onLogout ? (
          <button className="secondary-button icon-button" onClick={onLogout} title="Sign out" aria-label="Sign out" type="button">
            <LogOut size={18} />
          </button>
        ) : null}
        <button className="primary-button" onClick={onRefresh} disabled={isRefreshing} type="button">
          <RefreshCw className={isRefreshing ? 'spin-icon-small' : undefined} size={18} />
          {isRefreshing ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>
    </header>
  )
}
