

import { useEffect, useState, type ReactNode } from 'react'

import { apiFetch } from '../lib/api'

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
  { key: 'artifact-validation', label: 'Artifact Validation' },
  { key: 'stats-audit', label: 'Dashboard Stats Audit' },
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
        <MarkdownReport markdown={markdown} />
      )}
    </section>
  )
}
