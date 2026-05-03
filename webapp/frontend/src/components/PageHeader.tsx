import { LogOut } from 'lucide-react'
import BrandLogo from './BrandLogo'

export default function PageHeader({
  eyebrow,
  title,
  description,
  onLogout,
}: {
  eyebrow: string
  title: string
  description: string
  onLogout?: () => void | Promise<void>
}) {
  return (
    <header className="hero-header">
      <div className="hero-title-row">
        <BrandLogo size="md" />
        <div>
          <div className="eyebrow">{eyebrow}</div>
          <h1>{title}</h1>
          <p>{description}</p>
        </div>
      </div>
      <div className="button-row header-actions">
        {onLogout ? (
          <button className="secondary-button icon-button" onClick={onLogout} title="Sign out" aria-label="Sign out" type="button">
            <LogOut size={18} />
          </button>
        ) : null}
      </div>
    </header>
  )
}
