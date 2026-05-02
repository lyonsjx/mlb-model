import { Clock3, RadioTower } from 'lucide-react'
import { formatDateTime } from '../lib/formatters'
import type { AutomationStatusPayload } from '../types/dashboard'

export default function AutomationStatusPanel({
  automationStatus,
}: {
  automationStatus: AutomationStatusPayload | null
}) {
  const summary = automationStatus?.summary

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Cloud Automation</h2>
          <p>Recent lineup-watch checks and automatic pick refresh decisions.</p>
        </div>
        <span className={automationStatus?.available ? 'status-badge ok' : 'status-badge warn'}>
          {automationStatus?.available ? 'Logging' : 'No log yet'}
        </span>
      </div>

      <div className="mini-metric-row">
        <span>
          <RadioTower size={14} /> {summary?.checks_logged ?? 0} checks
        </span>
        <span>{summary?.runs_logged ?? 0} automated runs</span>
        <span>{summary?.last_decision ?? 'No decision yet'}</span>
        <span>
          <Clock3 size={14} /> Last check {formatDateTime(summary?.last_checked_at_utc)}
        </span>
      </div>

      {summary?.last_reason ? <p className="muted">{summary.last_reason}</p> : null}

      {automationStatus?.recent_checks?.length ? (
        <div className="table-card compact-table-card">
          <table>
            <thead>
              <tr>
                <th>Checked</th>
                <th>Decision</th>
                <th>Trigger</th>
                <th>Posted Games</th>
                <th>Reason</th>
              </tr>
            </thead>
            <tbody>
              {automationStatus.recent_checks.slice(0, 5).map((row, index) => (
                <tr key={`${row.checked_at_utc}-${index}`}>
                  <td data-label="Checked">{formatDateTime(String(row.checked_at_utc ?? ''))}</td>
                  <td data-label="Decision">{row.decision ?? 'N/A'}</td>
                  <td data-label="Trigger">{row.trigger_type ?? 'N/A'}</td>
                  <td data-label="Posted Games">{row.posted_lineup_games ?? 'N/A'}</td>
                  <td data-label="Reason">{row.reason ?? 'N/A'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  )
}
