import { Brain, Clock3, RadioTower } from 'lucide-react'
import { formatDateTime } from '../lib/formatters'
import AutomationHealthBanner from './AutomationHealthBanner'
import type { AutomationStatusPayload } from '../types/dashboard'

function workflowBadgeClass(status?: string | null) {
  const normalized = String(status ?? '').toLowerCase()
  if (normalized === 'complete' || normalized === 'success' || normalized === 'succeeded') return 'status-badge ok'
  if (normalized === 'failed' || normalized === 'error') return 'status-badge danger'
  if (normalized === 'skipped' || normalized === 'review' || normalized === 'waiting' || normalized === 'running') return 'status-badge warn'
  return 'status-badge warn'
}

function humanizeStatus(value?: string | null) {
  const normalized = String(value ?? '').trim()
  if (!normalized) return 'No run yet'
  return normalized
    .replace(/_/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function humanizeDecision(value?: string | null) {
  const normalized = String(value ?? '').trim()
  if (!normalized) return 'No decision yet'
  return normalized
    .replace(/_/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function usefulCount(value?: number | string | null) {
  if (value === null || value === undefined || value === '') return 'Count not tracked'
  return `${value} records`
}

function friendlyDateTime(value?: string | null) {
  const formatted = formatDateTime(value)
  return formatted === 'N/A' ? 'Not run yet' : formatted
}

export default function AutomationStatusPanel({
  automationStatus,
}: {
  automationStatus: AutomationStatusPayload | null
}) {
  const summary = automationStatus?.summary
  const schedulerRunning = Boolean(summary?.enabled && summary?.running)
  const modelRetrainRunning = Boolean(summary?.model_retrain_enabled && summary?.model_retrain_running)
  const schedulerLabel = schedulerRunning ? 'Watching slate' : summary?.enabled ? 'Ready, idle' : 'Manual refresh mode'
  const lastRefreshLabel = humanizeStatus(summary?.last_workflow_status)
  const lastRefreshClass = workflowBadgeClass(summary?.last_workflow_status)

  return (
    <section className="panel automation-status-panel">
      <div className="panel-header">
        <div>
          <h2>Pick Refresh Status</h2>
          <p>Lineup checks, pick refreshes, and the next model maintenance window.</p>
        </div>
        <span className={schedulerRunning ? 'status-badge ok' : 'status-badge'}>{schedulerLabel}</span>
      </div>

      <div className="automation-summary-grid">
        <div>
          <span><RadioTower size={14} /> Lineup checks</span>
          <strong>{summary?.checks_logged ?? 0}</strong>
          <small>Last check {friendlyDateTime(summary?.last_checked_at_utc)}</small>
        </div>
        <div>
          <span>Pick refreshes</span>
          <strong>{summary?.workflow_success_runs ?? 0}/{summary?.runs_logged ?? 0}</strong>
          <small>{summary?.workflow_failed_runs ?? 0} failed</small>
        </div>
        <div>
          <span>Last decision</span>
          <strong>{humanizeDecision(summary?.last_decision)}</strong>
          <small>{summary?.last_reason ?? 'No note attached'}</small>
        </div>
        <div>
          <span><Brain size={14} /> Model training</span>
          <strong>{modelRetrainRunning ? 'Scheduled' : 'Standby'}</strong>
          <small>{summary?.model_retrain_scheduled_time ?? 'Monday 09:15'} {summary?.model_retrain_timezone ?? 'America/Toronto'}</small>
        </div>
      </div>

      {summary?.last_error ? <p className="action-message danger-message">{summary.last_error}</p> : null}
      {summary?.model_retrain_last_error ? (
        <p className="action-message danger-message">{summary.model_retrain_last_error}</p>
      ) : null}

      <div className="mini-metric-row automation-refresh-row">
        <span className={lastRefreshClass}>Last pick refresh {lastRefreshLabel}</span>
        <span>{summary?.last_edge_rows ?? 0} positive edges</span>
        <span>{summary?.last_recommended_picks ?? 0} recommended picks</span>
        <span><Clock3 size={14} /> Finished {friendlyDateTime(summary?.last_workflow_completed_at_utc)}</span>
      </div>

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
                  <span>{usefulCount(item.count)}</span>
                  <span>{friendlyDateTime(item.timestamp)}</span>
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
                <th>Games Ready</th>
                <th>Reason</th>
              </tr>
            </thead>
            <tbody>
              {automationStatus.recent_checks.slice(0, 5).map((row, index) => (
                <tr key={`${row.checked_at_utc}-${index}`}>
                  <td data-label="Checked">{friendlyDateTime(String(row.checked_at_utc ?? ''))}</td>
                  <td data-label="Decision">{humanizeDecision(String(row.decision ?? ''))}</td>
                  <td data-label="Trigger">{humanizeDecision(String(row.trigger_type ?? ''))}</td>
                  <td data-label="Pick Refresh">
                    <span className={workflowBadgeClass(String(row.workflow_status ?? ''))}>
                      {humanizeStatus(String(row.workflow_status ?? ''))}
                    </span>
                  </td>
                  <td data-label="Picks">{row.recommended_picks ?? 'Not tracked'}</td>
                  <td data-label="Games Ready">{row.posted_lineup_games ?? 'Not tracked'}</td>
                  <td data-label="Reason">{row.reason ?? 'No note'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  )
}
