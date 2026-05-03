

import { formatDateTime } from '../lib/formatters'
import type { FileStatusPayload } from '../types/dashboard'

export default function DataFreshnessPanel({
  fileStatus,
}: {
  fileStatus: FileStatusPayload | null
}) {
  const files = fileStatus?.files ?? {}

  const freshnessRows = [
    ['Recommended picks', files.recommended_picks_csv],
    ['Edge report', files.edge_report_csv],
    ['Daily card', files.daily_card_md],
    ['Lineup coverage', files.lineup_coverage_csv],
    ['Evaluation results', files.evaluation_results_csv],
    ['Bet log', files.bet_log_csv],
  ] as const

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Data Updates</h2>
          <p>Shows when the files behind picks, odds, lineups, results, and bet tracking were last updated.</p>
        </div>
      </div>

      <div className="table-card">
        <table>
          <thead>
            <tr>
              <th>Source</th>
              <th>Updated</th>
              <th>Size</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {freshnessRows.map(([label, entry]) => (
              <tr key={label}>
                <td data-label="Source">{label}</td>
                <td data-label="Updated">{formatDateTime(entry?.modified_at)}</td>
                <td data-label="Size">{entry?.size_bytes ? `${entry.size_bytes.toLocaleString()} bytes` : 'Unknown'}</td>
                <td data-label="Status">
                  <span className={entry?.exists ? 'status-badge ok' : 'status-badge danger'}>
                    {entry?.exists ? 'Available' : 'Missing'}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
