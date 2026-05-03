import { useState } from 'react'
import { AlertTriangle, Bell, CheckCheck, CircleAlert, Info } from 'lucide-react'
import { apiFetch } from '../lib/api'
import { formatDateTime } from '../lib/formatters'
import type { AlertsPayload, DashboardAlert } from '../types/dashboard'

function alertIcon(alert: DashboardAlert) {
  if (alert.severity === 'high') {
    return <AlertTriangle size={16} />
  }
  if (alert.severity === 'medium') {
    return <CircleAlert size={16} />
  }
  return <Info size={16} />
}

function severityClass(alert: DashboardAlert) {
  if (alert.severity === 'high') {
    return 'status-badge danger'
  }
  if (alert.severity === 'medium') {
    return 'status-badge warn'
  }
  return 'status-badge'
}

export default function AlertsPanel({
  alertsPayload,
  onRefresh,
}: {
  alertsPayload: AlertsPayload | null
  onRefresh: () => Promise<void>
}) {
  const alerts = alertsPayload?.alerts ?? []
  const unreadCount = alertsPayload?.summary.unread_count ?? 0
  const [isMarkingRead, setIsMarkingRead] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  async function markAllRead() {
    setIsMarkingRead(true)
    setMessage(null)

    try {
      const response = await apiFetch('/api/alerts/read', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ alert_id: null }),
      })

      if (!response.ok) {
        throw new Error(`Alert update failed with ${response.status}`)
      }

      await onRefresh()
      setMessage('Alerts marked as read.')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Unknown alert update error')
    } finally {
      setIsMarkingRead(false)
    }
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Alerts</h2>
          <p>Lineup changes, pick updates, high-edge opportunities, and automation issues.</p>
        </div>
        <div className="button-row">
          <span className={unreadCount ? 'status-badge warn' : 'status-badge ok'}>
            <Bell size={14} /> {unreadCount} unread
          </span>
          <button
            className="secondary-button compact-button"
            onClick={markAllRead}
            disabled={!unreadCount || isMarkingRead}
          >
            <CheckCheck size={15} />
            {isMarkingRead ? 'Marking...' : 'Mark all read'}
          </button>
        </div>
      </div>

      {message ? <p className="action-message">{message}</p> : null}

      {alerts.length ? (
        <div className="alert-list">
          {alerts.slice(0, 6).map((alert) => (
            <article className={alert.is_read ? 'alert-item is-read' : 'alert-item'} key={alert.alert_id}>
              <div className="alert-item-icon">{alertIcon(alert)}</div>
              <div>
                <div className="alert-item-header">
                  <h3>{alert.title}</h3>
                  <span className={severityClass(alert)}>{alert.severity}</span>
                </div>
                <p>{alert.body}</p>
                <span className="muted">{formatDateTime(alert.created_at_utc)}</span>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <p className="muted">No alerts right now. Lineup changes, pick updates, and automation issues will appear here.</p>
      )}
    </section>
  )
}
