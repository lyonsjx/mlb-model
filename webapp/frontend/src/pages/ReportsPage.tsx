

import { useEffect, useState, type ReactNode } from 'react'

import { apiFetch } from '../lib/api'

const reportOptions = [
  { key: 'daily-card', label: 'Daily Card', category: 'Operations', description: 'Daily betting card and slate summary.' },
  { key: 'recommended-picks', label: 'Recommended Picks', category: 'Operations', description: 'Current recommended-pick artifact.' },
  { key: 'artifact-validation', label: 'Artifact Validation', category: 'Operations', description: 'Dashboard CSV schema, duplicate, and empty-field checks.' },
  { key: 'stats-audit', label: 'Dashboard Stats Audit', category: 'Operations', description: 'Displayed stat columns, sources, units, and ranges.' },
  { key: 'sgo-quality', label: 'SGO Odds Quality', category: 'Operations', description: 'SportsGameOdds freshness and matching quality.' },
  { key: 'evaluation-summary', label: 'Evaluation Summary', category: 'Model Quality', description: 'Latest prediction result summary.' },
  { key: 'evaluation-history', label: 'Evaluation History', category: 'Model Quality', description: 'Model results over time.' },
  { key: 'calibration', label: 'Calibration', category: 'Model Quality', description: 'Probability calibration versus actual hit rate.' },
  { key: 'model-quality', label: 'Model Quality Audit', category: 'Model Quality', description: 'Core model quality checks and risks.' },
  { key: 'model-granular-audit', label: 'Granular Model Audit', category: 'Model Quality', description: 'Temporal CV, leakage, feature health, and overfitting checks.' },
  { key: 'model-candidate-check', label: 'Model Candidate Check', category: 'Model Quality', description: 'Temporal comparison of production against candidate model families.' },
  { key: 'model-candidate-strategy', label: 'Candidate Strategy Backtest', category: 'Model Quality', description: 'Candidate model probabilities tested through actual odds and pick gates.' },
  { key: 'shadow-candidate-training', label: 'Shadow Candidate Training', category: 'Model Quality', description: 'Latest trained shadow model artifact and feature shape.' },
  { key: 'shadow-candidate-picks', label: 'Shadow Candidate Picks', category: 'Model Quality', description: 'Production picks compared with the shadow candidate lane.' },
  { key: 'shadow-daily-monitor', label: 'Shadow Daily Monitor', category: 'Model Quality', description: 'Daily production lane vs shadow candidate promotion checks.' },
  { key: 'feature-audit', label: 'Feature Audit', category: 'Model Quality', description: 'Feature population and source audit.' },
  { key: 'weekly-model-retrain', label: 'Weekly Retrain', category: 'Model Quality', description: 'Latest retrain output and history.' },
  { key: 'feature-backtest', label: 'Feature Group Backtest', category: 'Research', description: 'Which feature groups helped or hurt.' },
  { key: 'model-market-blend', label: 'Model vs Market Blend', category: 'Research', description: 'Blend behavior against market probabilities.' },
  { key: 'historical-sgo-model-market', label: 'Historical SGO Backtest', category: 'Research', description: 'Historical SportsGameOdds model/market backtest.' },
  { key: 'historical-betting-strategies', label: 'Strategy Optimizer', category: 'Research', description: 'Historical staking and threshold optimizer.' },
  { key: 'segment-calibration', label: 'Segment Calibration', category: 'Research', description: 'Lineup/probability/data-quality segment calibration.' },
  { key: 'high-confidence-calibration', label: 'High-Confidence Calibration', category: 'Research', description: 'Calibration for high-confidence slices.' },
  { key: 'threshold-tuning', label: 'Threshold Tuning', category: 'Research', description: 'Recommendation bucket threshold tuning.' },
  { key: 'dynamic-gates', label: 'Dynamic Gates', category: 'Research', description: 'Candidate recommendation thresholds tuned by segment.' },
  { key: 'walk-forward-strategy', label: 'Walk-Forward Strategy', category: 'Research', description: 'Out-of-sample strategy checks for model/market blends and gates.' },
  { key: 'portfolio-rule-tuning', label: 'Portfolio Rule Tuning', category: 'Research', description: 'Same-team and same-game concentration rule tuning.' },
  { key: 'pa-adjusted-model', label: 'PA-Adjusted Model', category: 'Research', description: 'Plate appearance adjusted model backtest.' },
  { key: 'model-family-comparison', label: 'Model Family Comparison', category: 'Research', description: 'Comparison of model families.' },
  { key: 'lineup-bucket-models', label: 'Lineup Bucket Models', category: 'Research', description: 'Specialist model performance by lineup bucket.' },
  { key: 'odds-quality-timing', label: 'Odds Timing', category: 'Betting', description: 'Timing audit for odds quality.' },
  { key: 'closing-line-value', label: 'Closing Line Value', category: 'Betting', description: 'Logged bet CLV and line movement.' },
  { key: 'segmented-clv', label: 'Segmented CLV', category: 'Betting', description: 'CLV by production, shadow, and logged-bet pick type.' },
  { key: 'loss-attribution', label: 'Loss Attribution', category: 'Betting', description: 'Red days and losing segments broken down by source.' },
]

const reportCategories = Array.from(new Set(reportOptions.map((report) => report.category)))
const priorityReports = [
  'model-quality',
  'model-granular-audit',
  'model-candidate-strategy',
  'shadow-candidate-picks',
  'shadow-daily-monitor',
  'loss-attribution',
  'stats-audit',
  'artifact-validation',
]

function renderInlineMarkdown(text: string): ReactNode[] {
  const parts: ReactNode[] = []
  const tokenPattern = /(\*\*[^*]+\*\*|`[^`]+`)/g
  let cursor = 0
  let match: RegExpExecArray | null

  while ((match = tokenPattern.exec(text)) !== null) {
    if (match.index > cursor) parts.push(text.slice(cursor, match.index))
    const token = match[0]
    if (token.startsWith('**')) {
      parts.push(<strong key={`strong-${match.index}`}>{token.slice(2, -2)}</strong>)
    } else {
      parts.push(<code key={`code-${match.index}`}>{token.slice(1, -1)}</code>)
    }
    cursor = match.index + token.length
  }

  if (cursor < text.length) parts.push(text.slice(cursor))
  return parts
}

function isTableSeparator(line?: string) {
  if (!line) return false
  return /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line)
}

function splitTableRow(line: string) {
  return line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((cell) => cell.trim())
}

function isBlockStarter(line: string, nextLine?: string) {
  return (
    /^#{1,4}\s+/.test(line) ||
    /^[-*]\s+/.test(line) ||
    /^```/.test(line) ||
    /^-{3,}$/.test(line.trim()) ||
    (line.includes('|') && isTableSeparator(nextLine))
  )
}

function MarkdownReport({ markdown }: { markdown: string }) {
  if (!markdown.trim()) return <article className="report-document"><p>No report loaded.</p></article>

  const lines = markdown.split(/\r?\n/)
  const blocks: ReactNode[] = []
  let index = 0

  while (index < lines.length) {
    const line = lines[index]
    const trimmed = line.trim()

    if (!trimmed) {
      index += 1
      continue
    }

    if (/^```/.test(trimmed)) {
      const codeLines: string[] = []
      index += 1
      while (index < lines.length && !/^```/.test(lines[index].trim())) {
        codeLines.push(lines[index])
        index += 1
      }
      blocks.push(
        <pre className="report-code-block" key={`code-${index}`}>
          <code>{codeLines.join('\n')}</code>
        </pre>,
      )
      index += 1
      continue
    }

    const heading = trimmed.match(/^(#{1,4})\s+(.*)$/)
    if (heading) {
      const level = Math.min(heading[1].length, 3)
      const content = renderInlineMarkdown(heading[2])
      if (level === 1) {
        blocks.push(<h2 className="report-heading" key={`heading-${index}`}>{content}</h2>)
      } else if (level === 2) {
        blocks.push(<h3 className="report-heading" key={`heading-${index}`}>{content}</h3>)
      } else {
        blocks.push(<h4 className="report-heading" key={`heading-${index}`}>{content}</h4>)
      }
      index += 1
      continue
    }

    if (line.includes('|') && isTableSeparator(lines[index + 1])) {
      const headers = splitTableRow(line)
      const rows: string[][] = []
      index += 2
      while (index < lines.length && lines[index].includes('|') && lines[index].trim()) {
        rows.push(splitTableRow(lines[index]))
        index += 1
      }
      blocks.push(
        <div className="report-table-wrap" key={`table-${index}`}>
          <table className="report-table">
            <thead>
              <tr>{headers.map((header, headerIndex) => <th key={`${header}-${headerIndex}`}>{renderInlineMarkdown(header)}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((row, rowIndex) => (
                <tr key={`row-${rowIndex}`}>
                  {headers.map((_, cellIndex) => <td key={`cell-${cellIndex}`}>{renderInlineMarkdown(row[cellIndex] ?? '')}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      )
      continue
    }

    if (/^[-*]\s+/.test(trimmed)) {
      const items: string[] = []
      while (index < lines.length && /^[-*]\s+/.test(lines[index].trim())) {
        items.push(lines[index].trim().replace(/^[-*]\s+/, ''))
        index += 1
      }
      blocks.push(
        <ul className="report-list" key={`list-${index}`}>
          {items.map((item, itemIndex) => <li key={`${item}-${itemIndex}`}>{renderInlineMarkdown(item)}</li>)}
        </ul>,
      )
      continue
    }

    if (/^-{3,}$/.test(trimmed)) {
      blocks.push(<hr className="report-rule" key={`rule-${index}`} />)
      index += 1
      continue
    }

    const paragraphLines = [trimmed]
    index += 1
    while (index < lines.length && lines[index].trim() && !isBlockStarter(lines[index].trim(), lines[index + 1])) {
      paragraphLines.push(lines[index].trim())
      index += 1
    }
    blocks.push(<p key={`paragraph-${index}`}>{renderInlineMarkdown(paragraphLines.join(' '))}</p>)
  }

  return <article className="report-document">{blocks}</article>
}

export default function ReportsPage() {
  const [selectedReport, setSelectedReport] = useState(reportOptions[0].key)
  const [markdown, setMarkdown] = useState('')
  const [isLoadingReport, setIsLoadingReport] = useState(false)
  const [reportError, setReportError] = useState<string | null>(null)
  const activeReport = reportOptions.find((report) => report.key === selectedReport) ?? reportOptions[0]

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
    <section className="panel status-panel report-page-panel">
      <div className="panel-header">
        <div>
          <h2>Reports</h2>
          <p>Latest operational checks, model audits, research backtests, and betting movement reports.</p>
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

      <div className="report-hub-summary" aria-label="Priority report shortcuts">
        {priorityReports.map((reportKey) => {
          const report = reportOptions.find((option) => option.key === reportKey)
          if (!report) return null
          return (
            <button
              className={selectedReport === report.key ? 'report-hub-card is-active' : 'report-hub-card'}
              key={report.key}
              onClick={() => setSelectedReport(report.key)}
              type="button"
            >
              <span>{report.category}</span>
              <strong>{report.label}</strong>
              <small>{report.description}</small>
            </button>
          )
        })}
      </div>

      <div className="report-page-layout">
        <aside className="report-library" aria-label="Report library">
          {reportCategories.map((category) => (
            <div className="report-library-group" key={category}>
              <h3>{category}</h3>
              <div className="report-card-list">
                {reportOptions
                  .filter((report) => report.category === category)
                  .map((report) => (
                    <button
                      className={selectedReport === report.key ? 'report-card-button is-active' : 'report-card-button'}
                      key={report.key}
                      onClick={() => setSelectedReport(report.key)}
                      type="button"
                    >
                      <strong>{report.label}</strong>
                      <span>{report.description}</span>
                    </button>
                  ))}
              </div>
            </div>
          ))}
        </aside>

        <div className="report-reader">
          <div className="report-reader-header">
            <div>
              <span className="label-text">{activeReport.category}</span>
              <h3>{activeReport.label}</h3>
              <p>{activeReport.description}</p>
            </div>
          </div>

          {isLoadingReport ? (
            <p className="muted">Loading report...</p>
          ) : (
            <MarkdownReport markdown={markdown} />
          )}
        </div>
      </div>
    </section>
  )
}
