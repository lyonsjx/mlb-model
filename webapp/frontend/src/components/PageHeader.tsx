import { RefreshCw } from 'lucide-react'

export default function PageHeader({
  eyebrow,
  title,
  description,
  onRefresh,
  isRefreshing = false,
}: {
  eyebrow: string
  title: string
  description: string
  onRefresh: () => void | Promise<void>
  isRefreshing?: boolean
}) {
  return (
    <header className="hero-header">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      <button className="primary-button" onClick={onRefresh} disabled={isRefreshing}>
        <RefreshCw className={isRefreshing ? 'spin-icon-small' : undefined} size={18} />
        {isRefreshing ? 'Refreshing...' : 'Refresh'}
      </button>
    </header>
  )
}
