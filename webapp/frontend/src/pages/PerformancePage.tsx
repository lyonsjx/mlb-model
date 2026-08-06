import { useMemo, useState, type CSSProperties } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import BetDetailDrawer from '../components/BetDetailDrawer'
import EmptyState from '../components/EmptyState'
import PlayerIdentity from '../components/PlayerIdentity'
import TeamBadge from '../components/TeamBadge'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import type { ClvGroupRow, PerformanceBetDetail, PerformanceGroupRow, PerformancePayload } from '../types/dashboard'

const AUDIT_PAGE_SIZE = 8
type SegmentTab = 'strategy' | 'book' | 'team' | 'date'

function groupLabel(value?: string | null) {
  if (!value) return 'Untracked'
  return value
    .split(/[_\s-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ')
}

function performanceTone(value?: number | null) {
  if ((value ?? 0) > 0) return 'good'
  if ((value ?? 0) < 0) return 'bad'
  return 'neutral'
}

function statusBadgeClass(value?: string | null) {
  const normalized = String(value ?? '').toLowerCase()
  if (normalized === 'win' || normalized === 'settled' || normalized === 'beat market') return 'status-badge ok'
  if (normalized === 'loss' || normalized === 'missed market' || normalized === 'moved against') return 'status-badge danger'
  if (normalized === 'pending') return 'status-badge warn'
  return 'status-badge'
}

function sortPerformanceRows(rows: PerformanceGroupRow[]) {
  return [...rows].sort((a, b) => {
    const profitDelta = (b.profit_loss_dollars ?? 0) - (a.profit_loss_dollars ?? 0)
    if (profitDelta !== 0) return profitDelta
    return (b.roi_pct ?? -999) - (a.roi_pct ?? -999)
  })
}

function sortRowsByGroupDate(rows: PerformanceGroupRow[]) {
  return [...rows].sort((a, b) => String(a.group ?? '').localeCompare(String(b.group ?? '')))
}

function shortDate(value?: string | null) {
  if (!value) return 'Unknown'
  const parts = value.split('-')
  if (parts.length === 3) return `${parts[1]}/${parts[2]}`
  return value
}

function normalizeStrategy(value?: string | null) {
  return String(value || 'untracked').trim().toLowerCase()
}

function buildStrategyMeta(bets: PerformanceBetDetail[], clvRows: ClvGroupRow[]) {
  const meta = new Map<string, { avgOdds: number | null; avgClv: number | null }>()
  const clvByStrategy = new Map(clvRows.map((row) => [normalizeStrategy(row.group), row.avg_clv_implied_probability_pct ?? null]))
  const oddsByStrategy = new Map<string, number[]>()

  bets.forEach((bet) => {
    const key = normalizeStrategy(bet.strategy_mode)
    const odds = Number(bet.american_odds)
    if (!Number.isFinite(odds)) return
    oddsByStrategy.set(key, [...(oddsByStrategy.get(key) ?? []), odds])
  })

  oddsByStrategy.forEach((odds, key) => {
    meta.set(key, {
      avgOdds: odds.length ? odds.reduce((total, value) => total + value, 0) / odds.length : null,
      avgClv: clvByStrategy.get(key) ?? null,
    })
  })
  clvByStrategy.forEach((avgClv, key) => {
    if (!meta.has(key)) meta.set(key, { avgOdds: null, avgClv })
  })

  return meta
}

function buildDailyPerformance(rows: PerformanceGroupRow[], bets: PerformanceBetDetail[]) {
  const resultByDate = new Map<string, { wins: number; losses: number; bets: number }>()
  bets.forEach((bet) => {
    if (String(bet.status).toLowerCase() !== 'settled') return
    const date = bet.game_date || bet.bet_date
    if (!date) return
    const existing = resultByDate.get(date) ?? { wins: 0, losses: 0, bets: 0 }
    existing.bets += 1
    if (String(bet.result).toLowerCase() === 'win') existing.wins += 1
    if (String(bet.result).toLowerCase() === 'loss') existing.losses += 1
    resultByDate.set(date, existing)
  })

  let cumulativeProfit = 0
  return sortRowsByGroupDate(rows)
    .filter((row) => row.settled_bets > 0)
    .map((row) => {
      const date = String(row.group ?? '')
      const dailyProfit = Number(row.profit_loss_dollars ?? 0)
      cumulativeProfit += dailyProfit
      const results = resultByDate.get(date)
      return {
        date,
        shortDate: shortDate(date),
        dailyProfit,
        cumulativeProfit,
        wins: results?.wins ?? row.wins ?? 0,
        losses: results?.losses ?? Math.max(0, row.settled_bets - (row.wins ?? 0)),
        bets: results?.bets ?? row.settled_bets,
      }
    })
}

function recordFromBets(bets: PerformanceBetDetail[]) {
  const settled = bets.filter((bet) => String(bet.status).toLowerCase() === 'settled')
  const wins = settled.filter((bet) => String(bet.result).toLowerCase() === 'win').length
  const losses = settled.filter((bet) => String(bet.result).toLowerCase() === 'loss').length
  return { wins, losses, settled: settled.length }
}

function PerformanceProfitChart({ rows, bets }: { rows: PerformanceGroupRow[]; bets: PerformanceBetDetail[] }) {
  const [activePoint, setActivePoint] = useState<(ReturnType<typeof buildDailyPerformance>[number] & { x: number; y: number }) | null>(null)
  const data = buildDailyPerformance(rows, bets)
  if (!data.length) return <span className="chart-empty">No settled bets yet</span>

  const width = 720
  const height = 264
  const padX = 42
  const padY = 26
  const values = data.map((row) => row.cumulativeProfit)
  const low = Math.min(0, ...values)
  const high = Math.max(0, ...values)
  const span = Math.max(1, high - low)
  const xFor = (index: number) => padX + (index / Math.max(1, data.length - 1)) * (width - padX * 2)
  const yFor = (value: number) => padY + ((high - value) / span) * (height - padY * 2)
  const points = data.map((row, index) => ({ ...row, x: xFor(index), y: yFor(row.cumulativeProfit) }))
  const linePoints = points.map((point) => `${point.x},${point.y}`).join(' ')
  const zeroY = yFor(0)
  const ticks = [high, (high + low) / 2, low]
  const tooltipClassName = activePoint
    ? [
        'performance-chart-tooltip',
        'performance-curve-tooltip',
        activePoint.x < 140 ? 'is-left' : '',
        activePoint.x > width - 140 ? 'is-right' : '',
        activePoint.y < 95 ? 'is-below' : '',
      ].filter(Boolean).join(' ')
    : ''

  return (
    <div className="performance-curve-shell" onMouseLeave={() => setActivePoint(null)} onPointerDown={() => setActivePoint(null)}>
      <svg className="performance-curve-svg" role="img" viewBox={`0 0 ${width} ${height}`}>
        <title>Cumulative settled profit and loss over time</title>
        {ticks.map((tick, index) => {
          const y = yFor(tick)
          return (
            <g key={`tick-${index}`}>
              <line className="performance-curve-gridline" x1={padX} x2={width - padX} y1={y} y2={y} />
              <text className="performance-curve-axis-label" x={padX + 2} y={y - 7}>{formatCurrency(tick)}</text>
            </g>
          )
        })}
        <line className="performance-curve-zero" x1={padX} x2={width - padX} y1={zeroY} y2={zeroY} />
        <polyline className="performance-curve-line" points={linePoints} />
        {points.map((point, index) => (
          <g key={point.date}>
            <rect
              aria-label={`${point.date}: ${formatCurrency(point.cumulativeProfit)} cumulative`}
              className="performance-curve-hit-target"
              height={height - padY * 2}
              onFocus={() => setActivePoint(point)}
              onMouseEnter={() => setActivePoint(point)}
              onPointerDown={(e) => {
                e.stopPropagation();
                setActivePoint(activePoint?.date === point.date ? null : point);
              }}
              onPointerEnter={() => setActivePoint(point)}
              tabIndex={0}
              width={Math.max(24, (width - padX * 2) / Math.max(1, points.length))}
              x={point.x - Math.max(12, (width - padX * 2) / Math.max(1, points.length) / 2)}
              y={padY}
            />
            <circle className={activePoint?.date === point.date ? 'performance-curve-dot is-active' : 'performance-curve-dot'} cx={point.x} cy={point.y} r="4" />
            {(index === 0 || index === points.length - 1 || index % Math.ceil(points.length / 5) === 0) ? (
              <text className="performance-curve-label" x={point.x} y={height - 8} textAnchor="middle">{point.shortDate}</text>
            ) : null}
          </g>
        ))}
      </svg>
      {activePoint ? (
        <div
          className={tooltipClassName}
          style={{
            '--tooltip-left': `${(activePoint.x / width) * 100}%`,
            '--tooltip-top': `${(activePoint.y / height) * 100}%`,
          } as CSSProperties}
        >
          <span>{activePoint.date}</span>
          <div><small>Daily P/L</small><strong className={activePoint.dailyProfit >= 0 ? 'is-good' : 'is-bad'}>{formatCurrency(activePoint.dailyProfit)}</strong></div>
          <div><small>Cumulative</small><strong>{formatCurrency(activePoint.cumulativeProfit)}</strong></div>
          <div><small>Record</small><strong>{activePoint.wins ?? 0}-{activePoint.losses ?? 0}</strong></div>
        </div>
      ) : null}
    </div>
  )
}

function DailyProfitBars({ rows }: { rows: PerformanceGroupRow[] }) {
  const data = sortRowsByGroupDate(rows)
    .filter((row) => row.settled_bets > 0)
    .map((row) => ({
      date: shortDate(row.group),
      profit: Number(row.profit_loss_dollars ?? 0),
    }))

  if (!data.length) return <span className="chart-empty">No daily P/L yet</span>
  const maxAbs = Math.max(1, ...data.map((row) => Math.abs(row.profit)))

  return (
    <div className="performance-flow-list">
      {data.map((row) => {
        const isPositive = row.profit >= 0
        const width = Math.max(4, (Math.abs(row.profit) / maxAbs) * 48)
        return (
          <div className={isPositive ? 'performance-flow-row is-positive' : 'performance-flow-row is-negative'} key={row.date}>
            <span>{row.date}</span>
            <div className="performance-flow-track" title={`${row.date}: ${formatCurrency(row.profit)}`}>
              <i className="performance-flow-zero" />
              <i className="performance-flow-bar" style={{ width: `${width}%` }} />
            </div>
            <strong>{formatCurrency(row.profit)}</strong>
          </div>
        )
      })}
    </div>
  )
}

function SegmentBarChart({ rows }: { rows: PerformanceGroupRow[] }) {
  const data = sortPerformanceRows(rows)
    .filter((row) => row.settled_bets > 0)
    .slice(0, 6)
    .map((row) => ({ group: groupLabel(row.group), profit: Number(row.profit_loss_dollars ?? 0) }))

  if (!data.length) return <span className="chart-empty">No segment data yet</span>
  const maxAbs = Math.max(1, ...data.map((row) => Math.abs(row.profit)))

  return (
    <div className="performance-segment-bars">
      {data.map((row, index) => {
        const isPositive = row.profit >= 0
        const width = Math.max(8, (Math.abs(row.profit) / maxAbs) * 100)
        return (
          <div className={isPositive ? 'performance-segment-bar-row is-positive' : 'performance-segment-bar-row is-negative'} key={row.group}>
            <span>{index + 1}</span>
            <div>
              <strong>{row.group}</strong>
              <i title={`${row.group}: ${formatCurrency(row.profit)}`}>
                <em style={{ width: `${width}%` }} />
              </i>
            </div>
            <b>{formatCurrency(row.profit)}</b>
          </div>
        )
      })}
    </div>
  )
}

function StrategyPerformanceTable({
  rows,
  meta,
}: {
  rows: PerformanceGroupRow[]
  meta: Map<string, { avgOdds: number | null; avgClv: number | null }>
}) {
  const sortedRows = sortPerformanceRows(rows).filter((row) => row.bets > 0)

  return (
    <section className="panel performance-table-panel">
      <div className="panel-header">
        <div>
          <h2>Strategy Performance</h2>
          <p>Which betting styles are actually driving the bankroll.</p>
        </div>
      </div>
      {sortedRows.length ? (
        <div className="table-card performance-strategy-table">
          <table>
            <thead>
              <tr>
                <th>Strategy</th>
                <th>Bets</th>
                <th>Record</th>
                <th>Win Rate</th>
                <th>P/L</th>
                <th>ROI</th>
                <th>Avg Odds</th>
                <th>Avg CLV</th>
              </tr>
            </thead>
            <tbody>
              {sortedRows.map((row) => {
                const strategyMeta = meta.get(normalizeStrategy(row.group))
                const losses = Math.max(0, row.settled_bets - row.wins)
                return (
                  <tr key={row.group ?? 'untracked'}>
                    <td data-label="Strategy"><strong>{groupLabel(row.group)}</strong></td>
                    <td data-label="Bets">{row.bets}</td>
                    <td data-label="Record">{row.settled_bets ? `${row.wins}-${losses}` : 'N/A'}</td>
                    <td data-label="Win Rate">{formatPercent(row.win_rate_pct)}</td>
                    <td data-label="P/L" className={`table-number is-${performanceTone(row.profit_loss_dollars)}`}>{formatCurrency(row.profit_loss_dollars)}</td>
                    <td data-label="ROI">{formatPercent(row.roi_pct)}</td>
                    <td data-label="Avg Odds">{strategyMeta?.avgOdds !== null && strategyMeta?.avgOdds !== undefined ? formatOdds(Math.round(strategyMeta.avgOdds)) : 'N/A'}</td>
                    <td data-label="Avg CLV">{formatPercent(strategyMeta?.avgClv)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState title="No strategy results yet" body="Settled bets will show which strategy is pulling its weight." />
      )}
    </section>
  )
}

function MarketTimingPanel({ summary, rows }: { summary: PerformancePayload['clv_summary'] | undefined; rows: ClvGroupRow[] }) {
  const best = [...rows]
    .filter((row) => row.matched_bets > 0)
    .sort((a, b) => (b.avg_clv_implied_probability_pct ?? -999) - (a.avg_clv_implied_probability_pct ?? -999))[0]
  const sampleIsThin = (summary?.matched_bets ?? 0) < 25

  return (
    <section className="panel performance-market-panel">
      <div className="panel-header">
        <div>
          <h2>Market Timing</h2>
          <p>Whether your logged prices improved or got worse after entry.</p>
        </div>
      </div>
      <div className="market-timing-grid">
        <div>
          <span>Avg Line Move</span>
          <strong className={`is-${performanceTone(summary?.avg_clv_implied_probability_pct)}`}>
            {formatPercent(summary?.avg_clv_implied_probability_pct)}
          </strong>
        </div>
        <div>
          <span>Matched Bets</span>
          <strong>{summary?.matched_bets ?? 0}/{summary?.tracked_bets ?? 0}</strong>
        </div>
        <div>
          <span>Beat Market</span>
          <strong>{formatPercent(summary?.positive_clv_rate_pct)}</strong>
        </div>
        <div>
          <span>Best Segment</span>
          <strong>{best ? groupLabel(best.group) : 'N/A'}</strong>
        </div>
      </div>
      <p className="market-note">
        {sampleIsThin
          ? 'Line movement is being tracked, but the matched sample is still thin.'
          : 'Use this as a timing check, not a pick-quality score.'}
      </p>
    </section>
  )
}

function SegmentExplorer({
  activeTab,
  onTabChange,
  performance,
}: {
  activeTab: SegmentTab
  onTabChange: (tab: SegmentTab) => void
  performance: PerformancePayload | null
}) {
  const tabConfig: Record<SegmentTab, { label: string; rows: PerformanceGroupRow[]; chartRows: PerformanceGroupRow[] }> = {
    strategy: { label: 'Strategy', rows: performance?.by_strategy ?? [], chartRows: performance?.by_strategy ?? [] },
    book: { label: 'Sportsbook', rows: performance?.by_book ?? [], chartRows: performance?.by_book ?? [] },
    team: { label: 'Team', rows: performance?.by_team ?? [], chartRows: performance?.by_team ?? [] },
    date: { label: 'Date', rows: performance?.by_day ?? [], chartRows: performance?.by_day ?? [] },
  }
  const active = tabConfig[activeTab]
  const rows = activeTab === 'date'
    ? [...active.rows].sort((a, b) => String(b.group ?? '').localeCompare(String(a.group ?? ''))).slice(0, 8)
    : sortPerformanceRows(active.rows).slice(0, 8)

  return (
    <section className="panel performance-segment-panel">
      <div className="panel-header">
        <div>
          <h2>Segment Explorer</h2>
          <p>Slice results without turning the page into four separate spreadsheets.</p>
        </div>
        <div className="segment-tabs">
          {(Object.keys(tabConfig) as SegmentTab[]).map((tab) => (
            <button
              className={activeTab === tab ? 'is-active' : ''}
              key={tab}
              onClick={() => onTabChange(tab)}
              type="button"
            >
              {tabConfig[tab].label}
            </button>
          ))}
        </div>
      </div>
      <div className="performance-segment-layout">
        <div className="performance-segment-chart">
          {activeTab === 'date' ? <DailyProfitBars rows={active.chartRows} /> : <SegmentBarChart rows={active.chartRows} />}
        </div>
        <div className="performance-segment-list">
          {rows.length ? rows.map((row, index) => (
            <div className="performance-segment-row" key={`${activeTab}-${row.group ?? index}`}>
              <div>
                <strong>{activeTab === 'date' ? row.group : groupLabel(row.group)}</strong>
                <span>{row.settled_bets}/{row.bets} settled, {formatPercent(row.win_rate_pct)} win rate</span>
              </div>
              <div className={`segment-result is-${performanceTone(row.profit_loss_dollars)}`}>
                <strong>{formatCurrency(row.profit_loss_dollars)}</strong>
                <span>{formatPercent(row.roi_pct)} ROI</span>
              </div>
            </div>
          )) : <EmptyState title="No segment data yet" body="Results will appear once matching bets settle." />}
        </div>
      </div>
    </section>
  )
}

export default function PerformancePage({ performance }: { performance: PerformancePayload | null }) {
  const [selectedBet, setSelectedBet] = useState<PerformanceBetDetail | null>(null)
  const [auditDate, setAuditDate] = useState('All')
  const [auditPage, setAuditPage] = useState(1)
  const [segmentTab, setSegmentTab] = useState<SegmentTab>('strategy')
  const summary = performance?.summary
  const clvSummary = performance?.clv_summary
  const betDetails = useMemo(
    () =>
      [...(performance?.bet_details ?? [])].sort((a, b) => {
        const dateA = new Date(a.game_date || a.bet_date || '1900-01-01').getTime()
        const dateB = new Date(b.game_date || b.bet_date || '1900-01-01').getTime()
        return dateB - dateA
      }),
    [performance?.bet_details],
  )
  const dateOptions = useMemo(
    () =>
      Array.from(new Set(betDetails.map((bet) => bet.game_date || bet.bet_date).filter(Boolean) as string[]))
        .sort()
        .reverse(),
    [betDetails],
  )
  const filteredAuditRows = auditDate === 'All'
    ? betDetails
    : betDetails.filter((bet) => (bet.game_date || bet.bet_date) === auditDate)
  const auditPageCount = Math.max(1, Math.ceil(filteredAuditRows.length / AUDIT_PAGE_SIZE))
  const currentAuditPage = Math.min(auditPage, auditPageCount)
  const auditRows = filteredAuditRows.slice((currentAuditPage - 1) * AUDIT_PAGE_SIZE, currentAuditPage * AUDIT_PAGE_SIZE)
  const record = useMemo(() => recordFromBets(betDetails), [betDetails])
  const latestDay = useMemo(() => buildDailyPerformance(performance?.by_day ?? [], betDetails).at(-1), [betDetails, performance?.by_day])
  const strategyMeta = useMemo(
    () => buildStrategyMeta(betDetails, performance?.clv_by_strategy ?? []),
    [betDetails, performance?.clv_by_strategy],
  )

  function selectAuditDate(value: string) {
    setAuditDate(value)
    setAuditPage(1)
  }

  return (
    <>
      <section className="panel performance-command-panel">
        <div className="performance-command-header">
          <div>
            <span className="label-text">Performance Summary</span>
            <h2>{formatCurrency(summary?.settled_profit_loss)}</h2>
            <p>{record.settled} settled bets, {summary?.pending_bets ?? 0} open, {formatCurrency(summary?.pending_exposure)} currently at risk.</p>
          </div>
          <span className={performanceTone(summary?.settled_profit_loss) === 'bad' ? 'status-badge danger' : 'status-badge ok'}>
            {formatPercent(summary?.settled_roi_pct)} ROI
          </span>
        </div>
        <div className="performance-kpi-strip">
          <div><span>Record</span><strong>{record.wins}-{record.losses}</strong></div>
          <div><span>Settled Bets</span><strong>{summary?.settled_bets ?? 0}</strong></div>
          <div><span>Pending Exposure</span><strong>{formatCurrency(summary?.pending_exposure)}</strong></div>
          <div><span>Latest Day P/L</span><strong>{formatCurrency(latestDay?.dailyProfit)}</strong></div>
        </div>
      </section>

      <section className="performance-main-grid">
        <section className="panel performance-chart-panel">
          <div className="panel-header">
            <div>
              <h2>Cumulative P/L</h2>
              <p>Daily settled results rolled into the bankroll curve.</p>
            </div>
            <span className="status-badge">Hover for daily result</span>
          </div>
          <PerformanceProfitChart rows={performance?.by_day ?? []} bets={betDetails} />
        </section>
        <MarketTimingPanel summary={clvSummary} rows={performance?.clv_by_strategy ?? []} />
      </section>

      <StrategyPerformanceTable rows={performance?.by_strategy ?? []} meta={strategyMeta} />

      <SegmentExplorer activeTab={segmentTab} onTabChange={setSegmentTab} performance={performance} />

      <section className="panel performance-audit-panel">
        <div className="panel-header">
          <div>
            <h2>Bet Result Audit</h2>
            <p>Review saved bets by game date. Open a row for stake, result, model context, and line movement.</p>
          </div>
          <div className="audit-controls">
            <label className="filter-control compact-filter-control">
              <span>Date</span>
              <select value={auditDate} onChange={(event) => selectAuditDate(event.target.value)}>
                <option value="All">All dates</option>
                {dateOptions.map((date) => (
                  <option key={date} value={date}>
                    {date}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>

        {auditRows.length ? (
          <>
            <div className="audit-card-list">
              {auditRows.map((bet) => (
                <button className="audit-card is-compact" key={`${bet.row_index}-${bet.batter_name}`} onClick={() => setSelectedBet(bet)} type="button">
                  <div className="audit-card-player">
                    <PlayerIdentity playerId={bet.batter_id} name={bet.batter_name} />
                    <span className="team-matchup-inline"><TeamBadge team={bet.team} /> vs <TeamBadge team={bet.opponent} /></span>
                  </div>
                  <div className="audit-card-market">
                    <strong>{bet.sportsbook} {formatOdds(Number(bet.american_odds))}</strong>
                    <span>{bet.game_date || bet.bet_date} · {groupLabel(bet.strategy_mode)}</span>
                  </div>
                  <div className="audit-card-badges">
                    <span className={statusBadgeClass(bet.status)}>{bet.status}</span>
                    <span className={statusBadgeClass(bet.result)}>{bet.result}</span>
                    <span className={statusBadgeClass(bet.clv_status)}>{bet.clv_status ?? 'No line match'}</span>
                  </div>
                  <div className={`audit-card-result is-${performanceTone(Number(bet.profit_loss_dollars))}`}>
                    <strong>{formatCurrency(Number(bet.profit_loss_dollars))}</strong>
                    <span>{formatCurrency(Number(bet.stake_dollars))} stake</span>
                  </div>
                </button>
              ))}
            </div>

            <div className="pagination-row">
              <span>
                Showing {(currentAuditPage - 1) * AUDIT_PAGE_SIZE + 1}-{Math.min(currentAuditPage * AUDIT_PAGE_SIZE, filteredAuditRows.length)} of {filteredAuditRows.length}
              </span>
              <div className="button-row">
                <button
                  className="secondary-button compact-button"
                  onClick={() => setAuditPage((current) => Math.max(1, current - 1))}
                  disabled={currentAuditPage <= 1}
                  type="button"
                >
                  <ChevronLeft size={15} />
                  Prev
                </button>
                <span className="status-badge">{currentAuditPage} / {auditPageCount}</span>
                <button
                  className="secondary-button compact-button"
                  onClick={() => setAuditPage((current) => Math.min(auditPageCount, current + 1))}
                  disabled={currentAuditPage >= auditPageCount}
                  type="button"
                >
                  Next
                  <ChevronRight size={15} />
                </button>
              </div>
            </div>
          </>
        ) : (
          <EmptyState title="No bet results yet" body="Add and settle bets to build this audit trail." />
        )}
      </section>
      <BetDetailDrawer bet={selectedBet} onClose={() => setSelectedBet(null)} />
    </>
  )
}
