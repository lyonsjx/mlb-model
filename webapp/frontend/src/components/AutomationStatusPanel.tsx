import { Clock3, RadioTower } from 'lucide-react'
import { formatDateTime } from '../lib/formatters'
import AutomationHealthBanner from './AutomationHealthBanner'
import type { AutomationStatusPayload } from '../types/dashboard'

function workflowBadgeClass(status?: string | null) {
  if (status === 'complete') return 'status-badge ok'
  if (status === 'failed') return 'status-badge danger'
  if (status === 'skipped' || status === 'review') return 'status-badge warn'
  return 'status-badge warn'
}

export default function AutomationStatusPanel({
  automationStatus,
}: {
  automationStatus: AutomationStatusPayload | null
}) {
  const summary = automationStatus?.summary
  const schedulerRunning = Boolean(summary?.enabled && summary?.running)

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Cloud Automation</h2>
          <p>Recent lineup-watch checks and automatic pick refresh decisions.</p>
        </div>
        <span className={schedulerRunning ? 'status-badge ok' : 'status-badge warn'}>
          {schedulerRunning ? 'Scheduler on' : 'Scheduler off'}
        </span>
      </div>

      <div className="mini-metric-row">
        <span>
          <RadioTower size={14} /> {summary?.checks_logged ?? 0} checks
        </span>
        <span>{summary?.runs_logged ?? 0} automated runs</span>
        <span>{summary?.workflow_success_runs ?? 0} completed pick refreshes</span>
        <span>{summary?.workflow_failed_runs ?? 0} failed refreshes</span>
        <span>{summary?.last_decision ?? 'No decision yet'}</span>
        <span>
          <Clock3 size={14} /> Last check {formatDateTime(summary?.last_checked_at_utc)}
        </span>
      </div>

      <div className="mini-metric-row">
        <span className={workflowBadgeClass(summary?.last_workflow_status)}>
          Last pick refresh {summary?.last_workflow_status ?? 'unknown'}
        </span>
        <span>{summary?.last_edge_rows ?? 0} edge rows</span>
        <span>{summary?.last_recommended_picks ?? 0} recommended picks</span>
        <span>Finished {formatDateTime(summary?.last_workflow_completed_at_utc)}</span>
      </div>

      {summary?.last_error ? <p className="action-message danger-message">{summary.last_error}</p> : null}
      {summary?.last_reason ? <p className="muted">{summary.last_reason}</p> : null}

      <AutomationHealthBanner automationStatus={automationStatus} />

      {automationStatus?.timeline?.length ? (
        <div className="automation-timeline">
          {automationStatus.timeline.map((item) => (
            <div className="automation-timeline-step" key={item.key}>
              <span className={`timeline-dot ${item.status}`} />
              <div>
                <div className="timeline-step-header">
                  <strong>{item.label}</strong>
                  <span className={workflowBadgeClass(item.status)}>{item.status}</span>
                </div>
                <p>{item.detail ?? 'No detail available.'}</p>
                <div className="pipeline-run-metadata">
                  <span>{item.count == null ? 'No row count' : `${item.count} rows`}</span>
                  <span>{formatDateTime(item.timestamp)}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {automationStatus?.recent_checks?.length ? (
        <div className="table-card compact-table-card">
          <table>
            <thead>
              <tr>
                <th>Checked</th>
                <th>Decision</th>
                <th>Trigger</th>
                <th>Pick Refresh</th>
                <th>Picks</th>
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
                  <td data-label="Pick Refresh">
                    <span className={workflowBadgeClass(String(row.workflow_status ?? ''))}>
                      {row.workflow_status ?? 'N/A'}
                    </span>
                  </td>
                  <td data-label="Picks">{row.recommended_picks ?? 'N/A'}</td>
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
