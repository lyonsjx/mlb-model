

import { useEffect, useState } from 'react'

import { apiFetch } from '../lib/api'

export default function ReportsPage() {
  const reportOptions = [
    { key: 'daily-card', label: 'Daily Card' },
    { key: 'recommended-picks', label: 'Recommended Picks Report' },
    { key: 'sgo-quality', label: 'SGO Odds Quality' },
    { key: 'evaluation-summary', label: 'Evaluation Summary' },
    { key: 'evaluation-history', label: 'Evaluation History' },
    { key: 'calibration', label: 'Calibration Report' },
    { key: 'model-quality', label: 'Model Quality Audit' },
    { key: 'feature-backtest', label: 'Feature Group Backtest' },
    { key: 'model-market-blend', label: 'Model vs Market Blend' },
    { key: 'historical-sgo-model-market', label: 'Historical SGO Backtest' },
    { key: 'historical-betting-strategies', label: 'Betting Strategy Optimizer' },
    { key: 'segment-calibration', label: 'Segment Calibration' },
    { key: 'high-confidence-calibration', label: 'High-Confidence Calibration' },
    { key: 'threshold-tuning', label: 'Threshold Tuning' },
    { key: 'odds-quality-timing', label: 'Odds Quality Timing' },
    { key: 'weekly-model-retrain', label: 'Weekly Model Retrain' },
    { key: 'pa-adjusted-model', label: 'PA-Adjusted Model' },
    { key: 'model-family-comparison', label: 'Model Family Comparison' },
    { key: 'lineup-bucket-models', label: 'Lineup Bucket Models' },
    { key: 'feature-audit', label: 'Feature Audit' },
    { key: 'closing-line-value', label: 'Closing Line Value' },
  ]

  const [selectedReport, setSelectedReport] = useState(reportOptions[0].key)
  const [markdown, setMarkdown] = useState('')
  const [isLoadingReport, setIsLoadingReport] = useState(false)
  const [reportError, setReportError] = useState<string | null>(null)

  async function loadReport(reportKey: string) {
    setIsLoadingReport(true)
    setReportError(null)

    try {
      const response = await apiFetch(`/api/reports/${reportKey}`)

      if (!response.ok) {
        throw new Error(`Report API failed with ${response.status}`)
      }

      const payload = await response.json()
      setMarkdown(payload.markdown || 'Report is empty or unavailable.')
    } catch (error) {
      setReportError(error instanceof Error ? error.message : 'Unknown report error')
      setMarkdown('')
    } finally {
      setIsLoadingReport(false)
    }
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadReport(selectedReport)
  }, [selectedReport])

  return (
    <section className="panel status-panel">
      <div className="panel-header">
        <div>
          <h2>Reports</h2>
          <p>Read the latest generated reports for picks, model quality, backtests, and line movement.</p>
        </div>

        <label className="filter-control report-select-control">
          <span>Report</span>
          <select value={selectedReport} onChange={(event) => setSelectedReport(event.target.value)}>
            {reportOptions.map((report) => (
              <option key={report.key} value={report.key}>
                {report.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      {reportError ? <p className="action-message">{reportError}</p> : null}

      {isLoadingReport ? (
        <p className="muted">Loading report...</p>
      ) : (
        <article className="report-markdown">{markdown || 'No report loaded.'}</article>
      )}
    </section>
  )
}
