

import { formatDateTime } from '../lib/formatters'
import type { FileStatusPayload } from '../types/dashboard'

type FreshnessRow = {
  label: string
  entryKey: string
  auditKey?: string
  detail: string
  maxAgeHours?: number
  required?: boolean
}

function formatFileSize(value?: number | null) {
  const size = Number(value ?? 0)
  if (!Number.isFinite(size) || size <= 0) return 'Unknown'
  if (size >= 1_000_000) return `${(size / 1_000_000).toFixed(1)} MB`
  if (size >= 1_000) return `${(size / 1_000).toFixed(1)} KB`
  return `${size} B`
}

function ageHours(modifiedAt?: string | null) {
  if (!modifiedAt) return null
  const timestamp = new Date(modifiedAt).getTime()
  if (!Number.isFinite(timestamp)) return null
  return Math.max(0, (Date.now() - timestamp) / 3_600_000)
}

function formatAge(hours: number | null) {
  if (hours === null) return 'Unknown'
  if (hours < 1) return `${Math.max(1, Math.round(hours * 60))}m ago`
  if (hours < 48) return `${hours.toFixed(hours < 10 ? 1 : 0)}h ago`
  return `${Math.round(hours / 24)}d ago`
}

function freshnessStatus(exists?: boolean, hours?: number | null, maxAgeHours?: number, required = true) {
  if (!exists) {
    return required
      ? { label: 'Missing', className: 'status-badge danger' }
      : { label: 'Not run', className: 'status-badge warn' }
  }
  if (!maxAgeHours || hours === null || hours === undefined) return { label: 'Available', className: 'status-badge ok' }
  if (hours > maxAgeHours) return { label: 'Stale', className: 'status-badge warn' }
  return { label: 'Fresh', className: 'status-badge ok' }
}

function auditStatusClass(status?: string) {
  if (status === 'pass') return 'status-badge ok'
  if (status === 'fail') return 'status-badge danger'
  if (status === 'warn' || status === 'missing') return 'status-badge warn'
  return 'status-badge'
}

export default function DataFreshnessPanel({
  fileStatus,
}: {
  fileStatus: FileStatusPayload | null
}) {
  const files = fileStatus?.files ?? {}
  const audits = fileStatus?.audits ?? {}
  const databaseFreshness = fileStatus?.database_freshness

  const freshnessRows: FreshnessRow[] = [
    {
      label: 'Production model',
      entryKey: 'production_model_joblib',
      detail: 'Primary probability artifact loaded by the API.',
      maxAgeHours: 24 * 10,
    },
    {
      label: 'Lineup model',
      entryKey: 'lineup_bucket_model_joblib',
      detail: 'Lineup-bucket specialist artifact.',
      maxAgeHours: 24 * 10,
    },
    {
      label: 'Odds board',
      entryKey: 'edge_report_csv',
      detail: 'Matched model probabilities and sportsbook prices.',
      maxAgeHours: 2,
    },
    {
      label: 'Recommended picks',
      entryKey: 'recommended_picks_csv',
      detail: 'Rows powering Recommended, Watchlist, Radar, and Add Bets.',
      maxAgeHours: 2,
    },
    {
      label: 'Lineup coverage',
      entryKey: 'lineup_coverage_csv',
      detail: 'Official lineup readiness for the current slate.',
      maxAgeHours: 1,
    },
    {
      label: 'Stats audit',
      entryKey: 'stats_audit_md',
      auditKey: 'stats_audit',
      detail: 'Latest dashboard stat/source validation report.',
      maxAgeHours: 24,
      required: false,
    },
    {
      label: 'Artifact validation',
      entryKey: 'artifact_validation_md',
      auditKey: 'artifact_validation',
      detail: 'Schema and duplicate checks for dashboard CSVs.',
      maxAgeHours: 24,
      required: false,
    },
    {
      label: 'Bet log',
      entryKey: 'bet_log_csv',
      detail: 'User bet ledger and settlement state.',
    },
  ]

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Production Sanity</h2>
          <p>Operational freshness for the artifacts that decide what users see and bet.</p>
        </div>
      </div>

      {databaseFreshness ? (
        <div className="database-freshness-card">
          <div>
            <span className={databaseFreshness.status === 'fresh' ? 'status-badge ok' : 'status-badge warn'}>
              {databaseFreshness.status === 'fresh' ? 'Fresh' : 'Check results'}
            </span>
            <strong>{databaseFreshness.headline ?? 'Database freshness'}</strong>
            <p>{databaseFreshness.detail ?? 'Latest raw Statcast and batter-result dates are being checked.'}</p>
          </div>
          <dl>
            <div>
              <dt>Raw Statcast</dt>
              <dd>{databaseFreshness.raw_statcast_latest_date ?? 'Unknown'}</dd>
            </div>
            <div>
              <dt>Batter results</dt>
              <dd>{databaseFreshness.game_batter_results_latest_date ?? 'Unknown'}</dd>
            </div>
            <div>
              <dt>Expected</dt>
              <dd>{databaseFreshness.expected_completed_results_date ?? 'Unknown'}</dd>
            </div>
          </dl>
        </div>
      ) : null}

      <div className="table-card">
        <table>
          <thead>
            <tr>
              <th>Source</th>
              <th>Purpose</th>
              <th>Updated</th>
              <th>Age</th>
              <th>Size</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {freshnessRows.map((row) => {
              const entry = files[row.entryKey]
              const audit = row.auditKey ? audits[row.auditKey] : null
              const hours = ageHours(entry?.modified_at)
              const status = audit
                ? { label: audit.status_label, className: auditStatusClass(audit.status) }
                : freshnessStatus(entry?.exists, hours, row.maxAgeHours, row.required)
              const detail = audit?.summary ?? row.detail
              return (
                <tr key={row.label}>
                  <td data-label="Source">{row.label}</td>
                  <td data-label="Purpose" className="table-muted-cell">
                    {detail}
                    {audit?.top_issues?.length ? (
                      <small className="sanity-issue-list">
                        {audit.top_issues.map((issue) => `${issue.label}: ${issue.issue}`).join(' · ')}
                      </small>
                    ) : null}
                  </td>
                  <td data-label="Updated">{formatDateTime(entry?.modified_at)}</td>
                  <td data-label="Age">{formatAge(hours)}</td>
                  <td data-label="Size">{formatFileSize(entry?.size_bytes)}</td>
                  <td data-label="Status">
                    <span className={status.className}>{status.label}</span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </section>
  )
}
