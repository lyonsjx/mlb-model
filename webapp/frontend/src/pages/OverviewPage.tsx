import { useMemo, useState } from 'react'
import {
  CalendarDays,
  CheckCircle2,
  Clock3,
  CloudSun,
  RadioTower,
  ShieldCheck,
} from 'lucide-react'
import EmptyState from '../components/EmptyState'
import MetricCard from '../components/MetricCard'
import PickCard from '../components/PickCard'
import PickDetailDrawer from '../components/PickDetailDrawer'
import TeamBadge from '../components/TeamBadge'
import { formatCurrency, formatPercent, formatTime } from '../lib/formatters'
import type {
  AutomationStatusPayload,
  BetLogRow,
  FileStatusPayload,
  LeagueBenchmarksPayload,
  LineupCoveragePayload,
  LineupCoverageRow,
  OverviewPayload,
  PickRow,
} from '../types/dashboard'

type ScheduleGame = LineupCoverageRow & {
  matchup?: string
}

const EMPTY_LINEUP_ROWS: LineupCoverageRow[] = []

function numericValue(value?: number | string | null) {
  if (value === null || value === undefined || value === '') return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

function newestTimestamp(values: Array<string | null | undefined>) {
  const timestamps = values
    .map((value) => {
      if (!value) return null
      const parsed = new Date(value)
      return Number.isNaN(parsed.getTime()) ? null : parsed
    })
    .filter((value): value is Date => Boolean(value))
    .sort((a, b) => b.getTime() - a.getTime())

  return timestamps[0]?.toISOString() ?? null
}

function gameHour(game: ScheduleGame) {
  if (!game.first_pitch_time_utc) return 24
  const parsed = new Date(game.first_pitch_time_utc)
  if (Number.isNaN(parsed.getTime())) return 24
  return parsed.getHours()
}

function gameWindow(game: ScheduleGame) {
  const hour = gameHour(game)
  if (hour < 13) return 'Early'
  if (hour < 17) return 'Afternoon'
  if (hour < 21) return 'Evening'
  return 'Late'
}

function teamLineupStatus(posted?: boolean | null) {
  return posted
    ? { label: 'Posted', className: 'status-badge ok' }
    : { label: 'Pending', className: 'status-badge' }
}

const HOME_BALLPARK_BY_TEAM: Record<string, string> = {
  ARI: 'Chase Field',
  AZ: 'Chase Field',
  ATL: 'Truist Park',
  BAL: 'Camden Yards',
  BOS: 'Fenway Park',
  CHC: 'Wrigley Field',
  CWS: 'Rate Field',
  CIN: 'Great American Ball Park',
  CLE: 'Progressive Field',
  COL: 'Coors Field',
  DET: 'Comerica Park',
  HOU: 'Daikin Park',
  KC: 'Kauffman Stadium',
  LAA: 'Angel Stadium',
  LAD: 'Dodger Stadium',
  MIA: 'loanDepot park',
  MIL: 'American Family Field',
  MIN: 'Target Field',
  NYM: 'Citi Field',
  NYY: 'Yankee Stadium',
  ATH: 'Sutter Health Park',
  OAK: 'Sutter Health Park',
  PHI: 'Citizens Bank Park',
  PIT: 'PNC Park',
  SD: 'Petco Park',
  SEA: 'T-Mobile Park',
  SF: 'Oracle Park',
  STL: 'Busch Stadium',
  TB: 'Tropicana Field',
  TEX: 'Globe Life Field',
  TOR: 'Rogers Centre',
  WSH: 'Nationals Park',
}

function fallbackVenue(game: ScheduleGame) {
  const homeTeam = String(game.home_team ?? '').trim().toUpperCase()
  return HOME_BALLPARK_BY_TEAM[homeTeam] ?? 'Venue pending'
}

function stadiumName(game: ScheduleGame) {
  return game.venue_name || fallbackVenue(game)
}

function weatherText(game: ScheduleGame) {
  const temperature = numericValue(game.temperature_f)
  const weatherParts = [
    temperature !== null ? `${Math.round(temperature)}°F` : null,
    game.wind_text,
  ].filter(Boolean)

  return weatherParts.length ? weatherParts.join(' · ') : 'Weather pending'
}

function statusDotClass(status?: string) {
  if (status === 'healthy') return 'overview-health-dot ok'
  if (status === 'danger') return 'overview-health-dot danger'
  return 'overview-health-dot warn'
}

function modelArtifactStatus(fileStatus?: FileStatusPayload | null) {
  const productionModel = fileStatus?.files?.production_model_joblib
  if (!productionModel) {
    return { label: 'Unknown', healthy: false }
  }
  return {
    label: productionModel.exists ? 'Current' : 'Missing',
    healthy: Boolean(productionModel.exists),
  }
}

function auditHealth(fileStatus: FileStatusPayload | null, key: string) {
  const audit = fileStatus?.audits?.[key]
  if (!audit) return { label: 'Unknown', className: 'overview-health-dot warn' }
  if (audit.status === 'pass') return { label: 'Pass', className: 'overview-health-dot ok' }
  if (audit.status === 'fail') return { label: 'Fail', className: 'overview-health-dot danger' }
  return { label: audit.status_label ?? 'Review', className: 'overview-health-dot warn' }
}

function splitMatchup(matchup: string) {
  const [awayTeam, homeTeam] = matchup.split(' vs ')
  return { awayTeam: awayTeam || matchup, homeTeam: homeTeam || '' }
}

function shortDate(value?: string | null) {
  if (!value) return 'Unknown'
  const parts = value.split('-')
  if (parts.length === 3) return `${parts[1]}/${parts[2]}`
  return value
}

function buildProfitTrend(rows: BetLogRow[]) {
  const byDate = new Map<string, number>()
  rows
    .filter((row) => String(row.status).toLowerCase() === 'settled')
    .forEach((row) => {
      const date = row.game_date || row.bet_date
      if (!date) return
      byDate.set(date, (byDate.get(date) ?? 0) + Number(row.profit_loss_dollars ?? 0))
    })

  let cumulativeProfit = 0
  return [...byDate.entries()]
    .sort(([dateA], [dateB]) => dateA.localeCompare(dateB))
    .map(([date, profit]) => {
      cumulativeProfit += profit
      return {
        date,
        shortDate: shortDate(date),
        dailyProfit: profit,
        cumulativeProfit,
      }
    })
}

function buildBetPulseStats(rows: BetLogRow[]) {
  const settledRows = rows.filter((row) => String(row.status).toLowerCase() === 'settled')
  const latestDate = settledRows
    .map((row) => row.game_date || row.bet_date)
    .filter((date): date is string => Boolean(date))
    .sort((a, b) => b.localeCompare(a))[0]
  const latestRows = latestDate
    ? settledRows.filter((row) => (row.game_date || row.bet_date) === latestDate)
    : []

  return {
    dailyProfit: latestRows.reduce((total, row) => total + Number(row.profit_loss_dollars ?? 0), 0),
    cumulativeProfit: settledRows.reduce((total, row) => total + Number(row.profit_loss_dollars ?? 0), 0),
    totalBets: settledRows.length,
    wonBets: settledRows.filter((row) => String(row.result).toLowerCase() === 'win').length,
    lostBets: settledRows.filter((row) => String(row.result).toLowerCase() === 'loss').length,
  }
}

function BankrollProfitChart({ rows }: { rows: BetLogRow[] }) {
  const [activePoint, setActivePoint] = useState<ReturnType<typeof buildProfitTrend>[number] & { x: number; y: number } | null>(null)
  const data = buildProfitTrend(rows)

  if (!data.length) {
    return <span className="chart-empty">Settled P/L trend will appear here</span>
  }

  const width = 360
  const height = 112
  const padX = 10
  const padTop = 10
  const padBottom = 22
  const values = data.map((row) => row.cumulativeProfit)
  const low = Math.min(0, ...values)
  const high = Math.max(0, ...values)
  const padding = Math.max(8, (high - low) * 0.16)
  const minY = low - padding
  const maxY = high + padding
  const plotWidth = width - padX * 2
  const plotHeight = height - padTop - padBottom
  const xFor = (index: number) => padX + (data.length === 1 ? plotWidth : (index / (data.length - 1)) * plotWidth)
  const yFor = (value: number) => padTop + ((maxY - value) / (maxY - minY || 1)) * plotHeight
  const points = data.map((row, index) => ({ ...row, x: xFor(index), y: yFor(row.cumulativeProfit) }))
  const linePoints = points.map((point) => `${point.x},${point.y}`).join(' ')
  const baselineY = yFor(0)
  const tooltipClassName = activePoint
    ? [
        'mini-chart-tooltip',
        'overview-mini-chart-tooltip',
        activePoint.x < 72 ? 'is-left' : '',
        activePoint.x > width - 72 ? 'is-right' : '',
      ].filter(Boolean).join(' ')
    : ''

  return (
    <div className="overview-mini-chart-shell" onMouseLeave={() => setActivePoint(null)}>
      <svg className="overview-mini-chart-svg" role="img" viewBox={`0 0 ${width} ${height}`}>
        <title>Settled profit and loss trend</title>
        {[0.25, 0.5, 0.75].map((tick) => (
          <line
            className="overview-mini-chart-gridline"
            key={tick}
            x1={padX}
            x2={width - padX}
            y1={padTop + plotHeight * tick}
            y2={padTop + plotHeight * tick}
          />
        ))}
        <line className="overview-mini-chart-baseline" x1={padX} x2={width - padX} y1={baselineY} y2={baselineY} />
        <polyline className="overview-mini-chart-line" points={linePoints} />
        {points.map((point, index) => (
          <g key={`${point.date}-${index}`}>
            <circle
              aria-label={`${point.date}: ${formatCurrency(point.cumulativeProfit)} cumulative P/L`}
              className="overview-mini-chart-hit-target"
              cx={point.x}
              cy={point.y}
              onBlur={() => setActivePoint(null)}
              onFocus={() => setActivePoint(point)}
              onMouseEnter={() => setActivePoint(point)}
              onPointerDown={() => setActivePoint(point)}
              onPointerEnter={() => setActivePoint(point)}
              r="12"
              tabIndex={0}
            />
            <circle className={activePoint?.date === point.date ? 'overview-mini-chart-dot is-active' : 'overview-mini-chart-dot'} cx={point.x} cy={point.y} r="3.2" />
            {index === 0 || index === points.length - 1 || index % 2 === 1 ? (
              <text className="overview-mini-chart-label" x={point.x} y={height - 4} textAnchor="middle">{point.shortDate}</text>
            ) : null}
          </g>
        ))}
      </svg>
      {activePoint ? (
        <div
          className={tooltipClassName}
          role="status"
          style={{
            left: `${(activePoint.x / width) * 100}%`,
            top: `${Math.max(12, activePoint.y - 6)}px`,
          }}
        >
          <div className="mini-chart-tooltip-row">
            <span>Daily P/L</span>
            <strong>{formatCurrency(activePoint.dailyProfit)}</strong>
          </div>
          <div className="mini-chart-tooltip-row">
            <span>Cumulative P/L</span>
            <strong>{formatCurrency(activePoint.cumulativeProfit)}</strong>
          </div>
        </div>
      ) : null}
    </div>
  )
}

function opportunitySortValue(pick: PickRow) {
  return Number(
    pick.model_edge_pct ??
      pick.raw_model_edge_pct ??
      pick.segment_calibrated_edge_pct ??
      -999,
  )
}

export default function OverviewPage({
  overview,
  fileStatus,
  automationStatus,
  lineupCoverage,
  betRows,
  opportunityPicks,
  leagueBenchmarks,
}: {
  overview: OverviewPayload
  fileStatus: FileStatusPayload | null
  automationStatus: AutomationStatusPayload | null
  lineupCoverage: LineupCoveragePayload | null
  betRows: BetLogRow[]
  opportunityPicks: PickRow[]
  leagueBenchmarks?: LeagueBenchmarksPayload | null
}) {
  const [selectedPick, setSelectedPick] = useState<PickRow | null>(null)
  const lineupRows = lineupCoverage?.rows ?? EMPTY_LINEUP_ROWS
  const modelStatus = modelArtifactStatus(fileStatus)
  const statsAuditStatus = auditHealth(fileStatus, 'stats_audit')
  const artifactAuditStatus = auditHealth(fileStatus, 'artifact_validation')

  const scheduleGames = useMemo<ScheduleGame[]>(() => {
    if (lineupRows.length) {
      return [...lineupRows].sort((a, b) => gameHour(a) - gameHour(b))
    }

    return overview.games_summary
      .map((game) => {
        const { awayTeam, homeTeam } = splitMatchup(game.matchup)
        return {
          matchup: game.matchup,
          away_team: awayTeam,
          home_team: homeTeam,
          first_pitch_time_utc: game.first_pitch_time_utc,
          game_status: game.readiness_status,
          both_lineups_posted: game.readiness_status !== 'Waiting for lineups',
        }
      })
      .sort((a, b) => gameHour(a) - gameHour(b))
  }, [lineupRows, overview.games_summary])

  const gamesByWindow = useMemo(() => {
    return scheduleGames.reduce<Record<string, ScheduleGame[]>>((groups, game) => {
      const window = gameWindow(game)
      groups[window] = groups[window] ?? []
      groups[window].push(game)
      return groups
    }, {})
  }, [scheduleGames])

  const lineupsReady = lineupCoverage?.summary.games_with_both_lineups ?? scheduleGames.filter((game) => game.both_lineups_posted).length
  const oddsSynced = overview.games_summary.filter((game) => (game.odds_matched_rows ?? game.edge_rows) > 0).length
  const latestRefresh = newestTimestamp([
    fileStatus?.files.lineup_coverage_csv?.modified_at,
    fileStatus?.files.edge_report_csv?.modified_at,
    fileStatus?.files.recommended_picks_csv?.modified_at,
    fileStatus?.files.bet_log_csv?.modified_at,
  ])
  const availableOpportunityPicks = opportunityPicks.length ? opportunityPicks : overview.top_picks
  const topPreviewPicks = [...availableOpportunityPicks]
    .sort((a, b) => opportunitySortValue(b) - opportunitySortValue(a))
    .slice(0, 3)
  const opportunityEmptyCopy =
    scheduleGames.length > 0 && lineupsReady === 0
      ? {
          title: 'The slate is still forming',
          body: "Today's games are loaded, but official lineups are not in yet. This section will fill once lineups and odds are matched.",
        }
      : oddsSynced === 0
        ? {
            title: 'Waiting on matched odds',
            body: 'Lineups or predictions may be ready, but there are no matched hit-prop prices to review yet.',
          }
        : {
            title: 'No playable spots right now',
            body: 'The board has been checked, but nothing currently clears the recommendation, watchlist, or radar rules.',
          }
  const betPulseStats = useMemo(() => buildBetPulseStats(betRows), [betRows])

  return (
    <>
      <section className="metric-grid overview-readiness-grid">
        <MetricCard
          label="Games Today"
          value={lineupCoverage?.summary.total_games ?? scheduleGames.length}
          icon={<CalendarDays size={22} />}
          tone="neutral"
        />
        <MetricCard
          label="Lineups Ready"
          value={lineupsReady}
          icon={<ShieldCheck size={22} />}
          tone={lineupsReady === scheduleGames.length && scheduleGames.length > 0 ? 'green' : 'amber'}
        />
        <MetricCard
          label="Matched Odds"
          value={oddsSynced}
          icon={<RadioTower size={22} />}
          tone={oddsSynced > 0 ? 'green' : 'amber'}
        />
        <MetricCard
          label="Model"
          value={modelStatus.label}
          icon={<CheckCircle2 size={22} />}
          tone={modelStatus.healthy ? 'green' : 'amber'}
        />
        <MetricCard
          label="Last Refresh"
          value={formatTime(latestRefresh)}
          icon={<Clock3 size={22} />}
          tone="neutral"
        />
      </section>

      <section className="overview-command-grid">
        <div className="panel overview-schedule-panel">
          <div className="panel-header">
            <div>
              <h2>Today&apos;s Games</h2>
              <p>First pitch, lineup status, venue, and game conditions for the current slate.</p>
            </div>
          </div>

          {scheduleGames.length ? (
            <div className="overview-schedule-windows">
              {['Early', 'Afternoon', 'Evening', 'Late'].map((window) =>
                gamesByWindow[window]?.length ? (
                  <section className="overview-schedule-window" key={window}>
                    <div className="overview-window-heading">
                      <span>{window}</span>
                      <strong>{gamesByWindow[window].length}</strong>
                    </div>
                    <div className="overview-schedule-list">
                      {gamesByWindow[window].map((game, index) => {
                        const awayStatus = teamLineupStatus(game.away_lineup_posted)
                        const homeStatus = teamLineupStatus(game.home_lineup_posted)
                        return (
                          <article className="overview-schedule-card" key={`${game.game_pk ?? game.matchup ?? index}`}>
                            <div className="overview-schedule-matchup">
                              <TeamBadge team={game.away_team} />
                              <span>at</span>
                              <TeamBadge team={game.home_team} />
                            </div>
                            <div className="overview-schedule-time">
                              <strong>{formatTime(game.first_pitch_time_utc)}</strong>
                            </div>
                            <div className="overview-schedule-venue">
                              <span>{stadiumName(game)}</span>
                            </div>
                            <div className="overview-schedule-weather">
                              <CloudSun size={15} />
                              <span>{weatherText(game)}</span>
                            </div>
                            <div className="overview-lineup-statuses">
                              <span className={awayStatus.className}>{game.away_team || 'Away'} {awayStatus.label}</span>
                              <span className={homeStatus.className}>{game.home_team || 'Home'} {homeStatus.label}</span>
                            </div>
                          </article>
                        )
                      })}
                    </div>
                  </section>
                ) : null,
              )}
            </div>
          ) : (
            <EmptyState title="No games loaded" body="Run the lineup check to import today&apos;s schedule and game context." />
          )}
        </div>

        <aside className="overview-side-rail">
          <section className="panel overview-pulse-panel">
            <div className="panel-header compact-header">
              <div>
                <h2>Betting Pulse</h2>
                <p>Bankroll and exposure at a glance.</p>
              </div>
              <span className={overview.bet_summary.settled_roi_pct >= 0 ? 'status-badge ok' : 'status-badge danger'}>
                {formatPercent(overview.bet_summary.settled_roi_pct)} ROI
              </span>
            </div>

            <div className="overview-bankroll-hero">
              <div className="overview-bankroll-summary">
                <span>Current bankroll</span>
                <strong>{formatCurrency(overview.bankroll.settings.current_bankroll)}</strong>
              </div>
              <div className="overview-profit-chart-card">
                <div className="overview-chart-header">
                  <span>Settled P/L trend</span>
                  <small>Cumulative line</small>
                </div>
                <div className="overview-pulse-strip">
                  <div>
                    <span>Daily P/L</span>
                    <strong>{formatCurrency(betPulseStats.dailyProfit)}</strong>
                  </div>
                  <div>
                    <span>Cumulative P/L</span>
                    <strong>{formatCurrency(betPulseStats.cumulativeProfit)}</strong>
                  </div>
                  <div>
                    <span>Total bets</span>
                    <strong>{betPulseStats.totalBets}</strong>
                  </div>
                  <div>
                    <span>Won</span>
                    <strong>{betPulseStats.wonBets}</strong>
                  </div>
                  <div>
                    <span>Lost</span>
                    <strong>{betPulseStats.lostBets}</strong>
                  </div>
                </div>
                <div className="overview-profit-chart">
                  <BankrollProfitChart rows={betRows} />
                </div>
              </div>
            </div>

            <div className="overview-pulse-stats">
              <div>
                <span>Open bets</span>
                <strong>{overview.bet_summary.pending_bets}</strong>
              </div>
              <div>
                <span>Exposure</span>
                <strong>{formatCurrency(overview.bet_summary.pending_exposure)}</strong>
              </div>
              <div>
                <span>Settled P/L</span>
                <strong>{formatCurrency(overview.bet_summary.settled_profit_loss)}</strong>
              </div>
              <div>
                <span>Unit size</span>
                <strong>{formatCurrency(overview.bankroll.metrics.unit_size_dollars)}</strong>
              </div>
            </div>
          </section>

          <section className="panel overview-health-panel">
            <div className="panel-header compact-header">
              <div>
                <h2>System Health</h2>
                <p>Core data services behind the slate.</p>
              </div>
            </div>
            <div className="overview-health-list">
              <div>
                <span className={lineupsReady > 0 ? 'overview-health-dot ok' : 'overview-health-dot warn'} />
                <span>Lineups</span>
                <strong>{lineupsReady > 0 ? 'Live' : 'Waiting'}</strong>
              </div>
              <div>
                <span className={oddsSynced > 0 ? 'overview-health-dot ok' : 'overview-health-dot warn'} />
                <span>Matched Odds</span>
                <strong>{oddsSynced > 0 ? 'Ready' : 'Pending'}</strong>
              </div>
              <div>
                <span className={modelStatus.healthy ? 'overview-health-dot ok' : 'overview-health-dot warn'} />
                <span>Model</span>
                <strong>{modelStatus.label}</strong>
              </div>
              <div>
                <span className={statsAuditStatus.className} />
                <span>Stats Audit</span>
                <strong>{statsAuditStatus.label}</strong>
              </div>
              <div>
                <span className={artifactAuditStatus.className} />
                <span>Artifacts</span>
                <strong>{artifactAuditStatus.label}</strong>
              </div>
              <div>
                <span className={statusDotClass(automationStatus?.health?.status)} />
                <span>Automation</span>
                <strong>{automationStatus?.health?.status ?? 'Unknown'}</strong>
              </div>
            </div>
          </section>
        </aside>
      </section>

      <section className="panel overview-opportunities-panel">
        <div className="panel-header">
          <div>
            <h2>Current Opportunities</h2>
            <p>Best available picks from recommendations, watchlist, and radar.</p>
          </div>
          <span className="status-badge">{availableOpportunityPicks.length} tracked</span>
        </div>
        <div className="overview-opportunity-grid">
          {topPreviewPicks.length ? (
            topPreviewPicks.map((pick, index) => (
              <PickCard key={`${pick.batter_name}-${index}`} pick={pick} onOpenDetails={setSelectedPick} />
            ))
          ) : (
            <EmptyState title={opportunityEmptyCopy.title} body={opportunityEmptyCopy.body} />
          )}
        </div>
      </section>

      <PickDetailDrawer pick={selectedPick} leagueBenchmarks={leagueBenchmarks} onClose={() => setSelectedPick(null)} />
    </>
  )
}
