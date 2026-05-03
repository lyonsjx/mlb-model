import { AlertTriangle, ShieldCheck } from 'lucide-react'
import type { AutomationStatusPayload } from '../types/dashboard'

function healthClass(status?: string) {
  if (status === 'healthy') return 'automation-health-banner ok'
  if (status === 'danger') return 'automation-health-banner danger'
  return 'automation-health-banner warn'
}

function badgeClass(status?: string) {
  if (status === 'healthy') return 'status-badge ok'
  if (status === 'danger') return 'status-badge danger'
  return 'status-badge warn'
}

export default function AutomationHealthBanner({
  automationStatus,
  compact = false,
}: {
  automationStatus: AutomationStatusPayload | null
  compact?: boolean
}) {
  const health = automationStatus?.health

  if (!health) return null

  const isHealthy = health.status === 'healthy'
  const warnings = health.warnings ?? []

  return (
    <section className={healthClass(health.status)}>
      <div className="automation-health-icon">
        {isHealthy ? <ShieldCheck size={18} /> : <AlertTriangle size={18} />}
      </div>
      <div>
        <div className="automation-health-header">
          <h2>{health.headline}</h2>
          <span className={badgeClass(health.status)}>{health.status}</span>
        </div>
        <p>{health.message}</p>
        {!compact && warnings.length ? (
          <div className="automation-health-warning-list">
            {warnings.slice(0, 3).map((warning) => (
              <span key={`${warning.title}-${warning.body}`}>
                {warning.title}: {warning.body}
              </span>
            ))}
          </div>
        ) : null}
      </div>
    </section>
  )
}
