import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { BarChart3, ChevronLeft, ChevronRight, CircleDollarSign, Target, TrendingUp } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import BetDetailDrawer from '../components/BetDetailDrawer'
import EmptyState from '../components/EmptyState'
import PlayerIdentity from '../components/PlayerIdentity'
import TeamBadge from '../components/TeamBadge'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import type { ClvGroupRow, PerformanceBetDetail, PerformanceGroupRow, PerformancePayload } from '../types/dashboard'

const AUDIT_PAGE_SIZE = 8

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
  if (normalized === 'loss' || normalized === 'missed market') return 'status-badge danger'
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

function topPerformanceRow(rows?: PerformanceGroupRow[]) {
  const settledRows = (rows ?? []).filter((row) => row.settled_bets > 0)
  return sortPerformanceRows(settledRows)[0]
}

function bottomPerformanceRow(rows?: PerformanceGroupRow[]) {
  const settledRows = (rows ?? []).filter((row) => row.settled_bets > 0)
  return [...settledRows].sort((a, b) => (a.profit_loss_dollars ?? 0) - (b.profit_loss_dollars ?? 0))[0]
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

function currencyTooltip(value?: unknown) {
  return formatCurrency(Number(value))
}

function percentTooltip(value?: unknown) {
  return formatPercent(Number(value))
}

function DailyProfitChart({ rows }: { rows: PerformanceGroupRow[] }) {
  let cumulativeProfit = 0
  const data = sortRowsByGroupDate(rows)
    .filter((row) => row.settled_bets > 0)
    .map((row) => {
      cumulativeProfit += Number(row.profit_loss_dollars ?? 0)
      return {
        date: shortDate(row.group),
        profit: Number(row.profit_loss_dollars ?? 0),
        cumulativeProfit,
      }
    })

  if (!data.length) return <span className="chart-empty">No settled bets yet</span>

  return (
    <ResponsiveContainer width="100%" height={120}>
      <LineChart data={data} margin={{ top: 8, right: 6, bottom: 0, left: -18 }}>
        <CartesianGrid stroke="#eef2f6" vertical={false} />
        <XAxis dataKey="date" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} minTickGap={18} />
        <YAxis tick={{ fontSize: 10 }} tickLine={false} axisLine={false} />
        <Tooltip formatter={currencyTooltip} labelFormatter={(label) => `Date ${label}`} />
        <Line type="monotone" dataKey="cumulativeProfit" stroke="#175cd3" strokeWidth={2.4} dot={false} name="Cumulative P/L" />
      </LineChart>
    </ResponsiveContainer>
  )
}

function DailyWinRateChart({ rows }: { rows: PerformanceGroupRow[] }) {
  const data = sortRowsByGroupDate(rows)
    .filter((row) => row.settled_bets > 0)
    .map((row) => ({
      date: shortDate(row.group),
      winRate: Number(row.win_rate_pct ?? 0),
    }))

  if (!data.length) return <span className="chart-empty">No win-rate trend yet</span>

  return (
    <ResponsiveContainer width="100%" height={120}>
      <BarChart data={data} margin={{ top: 8, right: 6, bottom: 0, left: -18 }}>
        <CartesianGrid stroke="#eef2f6" vertical={false} />
        <XAxis dataKey="date" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} minTickGap={18} />
        <YAxis tick={{ fontSize: 10 }} tickLine={false} axisLine={false} domain={[0, 100]} />
        <Tooltip formatter={percentTooltip} labelFormatter={(label) => `Date ${label}`} />
        <Bar dataKey="winRate" name="Win rate" radius={[4, 4, 0, 0]} fill="#12b76a" />
      </BarChart>
    </ResponsiveContainer>
  )
}

function SegmentProfitChart({ rows }: { rows: PerformanceGroupRow[] }) {
  const data = sortPerformanceRows(rows)
    .filter((row) => row.settled_bets > 0)
    .slice(0, 6)
    .map((row) => ({
      group: groupLabel(row.group),
      profit: Number(row.profit_loss_dollars ?? 0),
    }))

  if (!data.length) return <span className="chart-empty">No segment results yet</span>

  return (
    <ResponsiveContainer width="100%" height={120}>
      <BarChart data={data} margin={{ top: 8, right: 6, bottom: 0, left: -12 }}>
        <CartesianGrid stroke="#eef2f6" vertical={false} />
        <XAxis dataKey="group" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} interval={0} />
        <YAxis tick={{ fontSize: 10 }} tickLine={false} axisLine={false} />
        <Tooltip formatter={currencyTooltip} />
        <Bar dataKey="profit" name="P/L" radius={[4, 4, 0, 0]}>
          {data.map((entry) => (
            <Cell key={entry.group} fill={entry.profit >= 0 ? '#12b76a' : '#d92d20'} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

function ClvRateChart({ rows }: { rows: ClvGroupRow[] }) {
  const data = [...rows]
    .filter((row) => row.matched_bets > 0)
    .sort((a, b) => (b.positive_clv_rate_pct ?? 0) - (a.positive_clv_rate_pct ?? 0))
    .slice(0, 6)
    .map((row) => ({
      group: groupLabel(row.group),
      rate: Number(row.positive_clv_rate_pct ?? 0),
    }))

  if (!data.length) return <span className="chart-empty">No line-movement chart yet</span>

  return (
    <ResponsiveContainer width="100%" height={120}>
      <BarChart data={data} margin={{ top: 8, right: 6, bottom: 0, left: -18 }}>
        <CartesianGrid stroke="#eef2f6" vertical={false} />
        <XAxis dataKey="group" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} interval={0} />
        <YAxis tick={{ fontSize: 10 }} tickLine={false} axisLine={false} domain={[0, 100]} />
        <Tooltip formatter={percentTooltip} />
        <Bar dataKey="rate" name="Beat market rate" radius={[4, 4, 0, 0]} fill="#175cd3" />
      </BarChart>
    </ResponsiveContainer>
  )
}

function PerformanceStat({
  label,
  value,
  detail,
  icon,
  chart,
  tone = 'neutral',
}: {
  label: string
  value: string | number
  detail: string
  icon: ReactNode
  chart?: ReactNode
  tone?: 'neutral' | 'good' | 'bad' | 'watch'
}) {
  const [isChartVisible, setIsChartVisible] = useState(false)

  return (
    <button
      className={`performance-stat-card is-${tone}${chart ? ' has-chart' : ''}${isChartVisible ? ' is-flipped' : ''}`}
      onClick={() => chart && setIsChartVisible((current) => !current)}
      type="button"
    >
      {isChartVisible && chart ? (
        <div className="performance-stat-chart">{chart}</div>
      ) : (
        <>
          <div className="performance-stat-icon">{icon}</div>
          <div>
            <span>{label}</span>
            <strong>{value}</strong>
            <p>{detail}</p>
          </div>
        </>
      )}
      {chart ? <span className="flip-hint">{isChartVisible ? 'Show stat' : 'Show chart'}</span> : null}
    </button>
  )
}

function PerformanceInsight({
  label,
  value,
  detail,
  tone = 'neutral',
}: {
  label: string
  value: string
  detail: string
  tone?: 'neutral' | 'good' | 'bad' | 'watch'
}) {
  return (
    <div className={`performance-insight-card is-${tone}`}>
      <span>{label}</span>
      <strong>{value}</strong>
      <p>{detail}</p>
    </div>
  )
}

function PerformanceLeaderboard({
  title,
  subtitle,
  rows,
  emptyBody,
  labelFormatter = groupLabel,
}: {
  title: string
  subtitle: string
  rows: PerformanceGroupRow[]
  emptyBody: string
  labelFormatter?: (value?: string | null) => string
}) {
  const rankedRows = sortPerformanceRows(rows).slice(0, 6)

  return (
    <section className="panel performance-panel">
      <div className="panel-header">
        <div>
          <h2>{title}</h2>
          <p>{subtitle}</p>
        </div>
      </div>

      {rankedRows.length ? (
        <div className="performance-rank-list">
          {rankedRows.map((row, index) => (
            <div className="performance-rank-row" key={`${title}-${row.group ?? index}`}>
              <div className="rank-index">{index + 1}</div>
              <div className="rank-main">
                <strong>{labelFormatter(row.group)}</strong>
                <span>{row.settled_bets}/{row.bets} settled, {formatPercent(row.win_rate_pct)} win rate</span>
              </div>
              <div className={`rank-result is-${performanceTone(row.profit_loss_dollars)}`}>
                <strong>{formatCurrency(row.profit_loss_dollars)}</strong>
                <span>{formatPercent(row.roi_pct)} ROI</span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <EmptyState title="No settled data yet" body={emptyBody} />
      )}
    </section>
  )
}

function ClvStrategyPanel({ rows }: { rows: ClvGroupRow[] }) {
  const rankedRows = [...rows]
    .filter((row) => row.matched_bets > 0)
    .sort((a, b) => (b.avg_clv_implied_probability_pct ?? -999) - (a.avg_clv_implied_probability_pct ?? -999))
    .slice(0, 5)

  return (
    <section className="panel performance-panel">
      <div className="panel-header">
        <div>
          <h2>Market Timing</h2>
          <p>Whether logged prices improved or got worse compared with the latest matched odds.</p>
        </div>
      </div>

      {rankedRows.length ? (
        <div className="performance-rank-list">
          {rankedRows.map((row, index) => (
            <div className="performance-rank-row" key={`clv-${row.group ?? index}`}>
              <div className="rank-index">{index + 1}</div>
              <div className="rank-main">
                <strong>{groupLabel(row.group)}</strong>
                <span>{row.positive_clv_bets}/{row.matched_bets} moved your way</span>
              </div>
              <div className={`rank-result is-${performanceTone(row.avg_clv_implied_probability_pct)}`}>
                <strong>{formatPercent(row.avg_clv_implied_probability_pct)}</strong>
                <span>{formatPercent(row.positive_clv_rate_pct)} favorable</span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <EmptyState title="No line-movement matches yet" body="Line movement appears when a logged bet can be matched to the latest odds report." />
      )}
    </section>
  )
}

export default function PerformancePage({ performance }: { performance: PerformancePayload | null }) {
  const [selectedBet, setSelectedBet] = useState<PerformanceBetDetail | null>(null)
  const [auditDate, setAuditDate] = useState('All')
  const [auditPage, setAuditPage] = useState(1)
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
  const auditRows = filteredAuditRows.slice((auditPage - 1) * AUDIT_PAGE_SIZE, auditPage * AUDIT_PAGE_SIZE)
  const settledBets = summary?.settled_bets ?? 0
  const winRate = settledBets
    ? ((performance?.bet_details ?? []).filter((bet) => bet.status === 'Settled' && bet.result === 'Win').length / settledBets) * 100
    : null
  const bestStrategy = topPerformanceRow(performance?.by_strategy)
  const bestBook = topPerformanceRow(performance?.by_book)
  const drag = bottomPerformanceRow(performance?.by_strategy)
  const bestTeam = topPerformanceRow(performance?.by_team)

  useEffect(() => {
    setAuditPage(1)
  }, [auditDate, performance?.bet_details])

  return (
    <>
      <section className="panel performance-hero-panel">
        <div className="performance-hero-header">
          <div>
            <span className="label-text">Performance Summary</span>
            <h2>{formatCurrency(summary?.settled_profit_loss)}</h2>
            <p>
              {settledBets} settled bets, {summary?.pending_bets ?? 0} open, {formatCurrency(summary?.pending_exposure)} currently at risk.
            </p>
          </div>
          <span className={performanceTone(summary?.settled_profit_loss) === 'bad' ? 'status-badge danger' : 'status-badge ok'}>
            {formatPercent(summary?.settled_roi_pct)} ROI
          </span>
        </div>

        <div className="performance-stat-grid">
          <PerformanceStat
            label="Win Rate"
            value={formatPercent(winRate)}
            detail={`${settledBets} settled decisions`}
            icon={<Target size={18} />}
            chart={<DailyWinRateChart rows={performance?.by_day ?? []} />}
            tone={(winRate ?? 0) >= 55 ? 'good' : 'watch'}
          />
          <PerformanceStat
            label="Avg Line Move"
            value={formatPercent(clvSummary?.avg_clv_implied_probability_pct)}
            detail={`${clvSummary?.matched_bets ?? 0}/${clvSummary?.tracked_bets ?? 0} matched bets`}
            icon={<TrendingUp size={18} />}
            chart={<DailyProfitChart rows={performance?.by_day ?? []} />}
            tone={performanceTone(clvSummary?.avg_clv_implied_probability_pct)}
          />
          <PerformanceStat
            label="Better Than Close"
            value={formatPercent(clvSummary?.positive_clv_rate_pct)}
            detail={`${clvSummary?.positive_clv_bets ?? 0} bets moved your way`}
            icon={<BarChart3 size={18} />}
            chart={<ClvRateChart rows={performance?.clv_by_strategy ?? []} />}
            tone={(clvSummary?.positive_clv_rate_pct ?? 0) >= 50 ? 'good' : 'watch'}
          />
          <PerformanceStat
            label="Pending Exposure"
            value={formatCurrency(summary?.pending_exposure)}
            detail={`${summary?.pending_bets ?? 0} open bets`}
            icon={<CircleDollarSign size={18} />}
            chart={<SegmentProfitChart rows={performance?.by_strategy ?? []} />}
            tone="watch"
          />
        </div>
      </section>

      <section className="performance-insight-grid">
        <PerformanceInsight
          label="Best Strategy"
          value={bestStrategy ? groupLabel(bestStrategy.group) : 'Not enough settled bets'}
          detail={bestStrategy ? `${formatCurrency(bestStrategy.profit_loss_dollars)} at ${formatPercent(bestStrategy.roi_pct)} ROI` : 'Settled bets will show which strategy is working best.'}
          tone={performanceTone(bestStrategy?.profit_loss_dollars)}
        />
        <PerformanceInsight
          label="Best Book"
          value={bestBook?.group ?? 'Not enough settled bets'}
          detail={bestBook ? `${bestBook.settled_bets} settled bets, ${formatPercent(bestBook.win_rate_pct)} win rate` : 'Sportsbook trends will appear after more bets settle.'}
          tone={performanceTone(bestBook?.profit_loss_dollars)}
        />
        <PerformanceInsight
          label="Biggest Drag"
          value={drag ? groupLabel(drag.group) : 'No drag yet'}
          detail={drag ? `${formatCurrency(drag.profit_loss_dollars)} at ${formatPercent(drag.roi_pct)} ROI` : 'No negative settled segment yet.'}
          tone={drag && drag.profit_loss_dollars < 0 ? 'bad' : 'neutral'}
        />
        <PerformanceInsight
          label="Best Team"
          value={bestTeam?.group ?? 'Not enough settled bets'}
          detail={bestTeam ? `${formatCurrency(bestTeam.profit_loss_dollars)} net P/L` : 'Team-level results will appear with settled volume.'}
          tone={performanceTone(bestTeam?.profit_loss_dollars)}
        />
      </section>

      <section className="content-grid two-column-main">
        <PerformanceLeaderboard
          title="Strategy Results"
          subtitle="Ranked by profit first, then ROI."
          rows={performance?.by_strategy ?? []}
          emptyBody="Newly logged bets will carry a strategy tag automatically."
        />
        <ClvStrategyPanel rows={performance?.clv_by_strategy ?? []} />
      </section>

      <section className="content-grid three-column">
        <PerformanceLeaderboard
          title="Books"
          subtitle="Where your logged prices are paying off."
          rows={performance?.by_book ?? []}
          emptyBody="Sportsbook results will populate after bets settle."
          labelFormatter={(value) => value ?? 'Unknown'}
        />
        <PerformanceLeaderboard
          title="Teams"
          subtitle="Team exposure ranked by net result."
          rows={performance?.by_team ?? []}
          emptyBody="Team results will populate after bets settle."
          labelFormatter={(value) => value ?? 'Unknown'}
        />
        <PerformanceLeaderboard
          title="Recent Dates"
          subtitle="Recent results by game date."
          rows={performance?.by_day ?? []}
          emptyBody="Daily results will populate after bets settle."
          labelFormatter={(value) => value ?? 'Unknown'}
        />
      </section>

      <section className="panel performance-audit-panel">
        <div className="panel-header">
          <div>
            <h2>Bet Result Audit</h2>
            <p>Review saved bets by game date. Open any card for model context, result, stake, P/L, and line movement.</p>
          </div>
          <div className="audit-controls">
            <label className="filter-control compact-filter-control">
              <span>Date</span>
              <select value={auditDate} onChange={(event) => setAuditDate(event.target.value)}>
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
                <button className="audit-card" key={`${bet.row_index}-${bet.batter_name}`} onClick={() => setSelectedBet(bet)} type="button">
                  <div className="audit-card-player">
                    <PlayerIdentity playerId={bet.batter_id} name={bet.batter_name} />
                    <span className="team-matchup-inline"><TeamBadge team={bet.team} /> vs <TeamBadge team={bet.opponent} /></span>
                  </div>
                  <div className="audit-card-market">
                    <strong>{bet.sportsbook} {formatOdds(Number(bet.american_odds))}</strong>
                    <span>{bet.game_date || bet.bet_date} - {groupLabel(bet.strategy_mode)}</span>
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
                Showing {(auditPage - 1) * AUDIT_PAGE_SIZE + 1}-{Math.min(auditPage * AUDIT_PAGE_SIZE, filteredAuditRows.length)} of {filteredAuditRows.length}
              </span>
              <div className="button-row">
                <button
                  className="secondary-button compact-button"
                  onClick={() => setAuditPage((current) => Math.max(1, current - 1))}
                  disabled={auditPage <= 1}
                  type="button"
                >
                  <ChevronLeft size={15} />
                  Prev
                </button>
                <span className="status-badge">{auditPage} / {auditPageCount}</span>
                <button
                  className="secondary-button compact-button"
                  onClick={() => setAuditPage((current) => Math.min(auditPageCount, current + 1))}
                  disabled={auditPage >= auditPageCount}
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
