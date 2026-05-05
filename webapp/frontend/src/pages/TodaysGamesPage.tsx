
import { useMemo, useState } from 'react'
import { Activity, BarChart3, CalendarDays, Clock3, ShieldCheck, Target } from 'lucide-react'
import AutomationHealthBanner from '../components/AutomationHealthBanner'
import EmptyState from '../components/EmptyState'
import GameDrilldownDrawer from '../components/GameDrilldownDrawer'
import MetricCard from '../components/MetricCard'
import TeamBadge from '../components/TeamBadge'
import { formatPercent, formatTime } from '../lib/formatters'
import type { AutomationStatusPayload, GameSummaryRow, LineupCoveragePayload, LineupCoverageRow, LineupWatchPayload, OverviewPayload } from '../types/dashboard'

type SlateRow = {
  key: string
  matchup: string
  awayTeam?: string
  homeTeam?: string
  firstPitch?: string | null
  venue?: string | null
  weather?: string
  gameStatus?: string
  awayLineupPosted?: boolean
  homeLineupPosted?: boolean
  awayBatters?: number
  homeBatters?: number
  summary?: GameSummaryRow
}

const HOME_VENUES: Record<string, string> = {
  ATH: 'Sutter Health Park',
  AZ: 'Chase Field',
  ATL: 'Truist Park',
  BAL: 'Oriole Park at Camden Yards',
  BOS: 'Fenway Park',
  CHC: 'Wrigley Field',
  CIN: 'Great American Ball Park',
  CLE: 'Progressive Field',
  COL: 'Coors Field',
  CWS: 'Rate Field',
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

function matchupKey(away?: string | null, home?: string | null) {
  return `${away ?? ''} vs ${home ?? ''}`
}

function splitMatchup(matchup: string) {
  const [team, opponent] = matchup.split(' vs ')
  return { team: team || matchup, opponent: opponent || '' }
}

function weatherText(row?: LineupCoverageRow | null) {
  if (!row) return 'Weather TBD'
  const parts = [
    row.weather_condition,
    row.temperature_f ? `${row.temperature_f}F` : null,
    row.wind_text ?? (row.wind_speed_mph ? `${row.wind_speed_mph} mph wind` : null),
  ].filter(Boolean)
  return parts.length ? parts.join(' · ') : 'Weather TBD'
}

function venueName(homeTeam?: string | null, venue?: string | null) {
  const teamVenue = HOME_VENUES[String(homeTeam ?? '').trim().toUpperCase()]
  const providedVenue = venue && !/tbd/i.test(venue) ? venue : null
  return teamVenue || providedVenue || 'Venue unavailable'
}

function lineupClass(posted?: boolean) {
  return posted ? 'status-badge ok' : 'status-badge warn'
}

function lineupLabel(team?: string, posted?: boolean, batters?: number) {
  if (posted) return `${team ?? 'Team'} posted${batters ? ` · ${batters}` : ''}`
  return `${team ?? 'Team'} pending`
}

function readinessClass(status?: string) {
  if (status === 'Picks available') return 'status-badge ok'
  if (status === 'Predictions ready') return 'status-badge pick-board-radar-badge'
  if (status === 'No qualifying picks' || status === 'Lineups imported' || status === 'Partial lineups') return 'status-badge warn'
  if (status === 'Review') return 'status-badge danger'
  return 'status-badge'
}

function gameAction(row: SlateRow) {
  const summary = row.summary
  if (String(row.gameStatus ?? '').toLowerCase().includes('postponed')) return 'Paused'
  if ((summary?.recommended_picks ?? 0) > 0 || (summary?.watchlist_rows ?? 0) > 0) return 'Review board'
  if ((summary?.prediction_rows ?? 0) > 0 && (summary?.odds_matched_rows ?? 0) === 0) return 'Refresh odds'
  if (row.awayLineupPosted && row.homeLineupPosted && (summary?.prediction_rows ?? 0) === 0) return 'Generate picks'
  if (!row.awayLineupPosted || !row.homeLineupPosted) return 'Waiting'
  return 'Quiet'
}

function actionPillClass(action: string) {
  if (action === 'Paused') return 'slate-action-pill is-paused'
  if (action === 'Refresh odds' || action === 'Generate picks') return 'slate-action-pill is-attention'
  return 'slate-action-pill'
}

export default function TodaysGamesPage({
  overview,
  lineupCoverage,
  lineupWatch,
  automationStatus,
}: {
  overview: OverviewPayload
  lineupCoverage: LineupCoveragePayload | null
  lineupWatch: LineupWatchPayload | null
  automationStatus: AutomationStatusPayload | null
}) {
  const [selectedGame, setSelectedGame] = useState<GameSummaryRow | null>(null)
  const [showRawCoverage, setShowRawCoverage] = useState(false)
  const coverageSummary = lineupCoverage?.summary

  const slateRows = useMemo(() => {
    const summaryByMatchup = new Map<string, GameSummaryRow>()
    overview.games_summary.forEach((game) => {
      const { team, opponent } = splitMatchup(game.matchup)
      summaryByMatchup.set(matchupKey(team, opponent), game)
      summaryByMatchup.set(matchupKey(opponent, team), game)
    })

    const coverageRows = lineupCoverage?.rows ?? []
    if (coverageRows.length) {
      return coverageRows.map((row, index): SlateRow => {
        const key = matchupKey(row.away_team, row.home_team)
        return {
          key: `${row.game_pk ?? key}-${index}`,
          matchup: key,
          awayTeam: row.away_team,
          homeTeam: row.home_team,
          firstPitch: row.first_pitch_time_utc,
          venue: venueName(row.home_team, row.venue_name),
          weather: weatherText(row),
          gameStatus: row.game_status,
          awayLineupPosted: row.away_lineup_posted,
          homeLineupPosted: row.home_lineup_posted,
          awayBatters: Number(row.away_batters_imported ?? 0),
          homeBatters: Number(row.home_batters_imported ?? 0),
          summary: summaryByMatchup.get(key),
        }
      })
    }

    return overview.games_summary.map((game, index): SlateRow => {
      const { team, opponent } = splitMatchup(game.matchup)
      return {
        key: `${game.matchup}-${index}`,
        matchup: game.matchup,
        awayTeam: team,
        homeTeam: opponent,
        firstPitch: game.first_pitch_time_utc,
        venue: venueName(opponent),
        weather: 'Weather TBD',
        summary: game,
      }
    })
  }, [lineupCoverage?.rows, overview.games_summary])

  const predictionRows = slateRows.reduce((total, row) => total + (row.summary?.prediction_rows ?? 0), 0)
  const matchedOddsRows = slateRows.reduce((total, row) => total + (row.summary?.odds_matched_rows ?? row.summary?.edge_rows ?? 0), 0)
  const picksReady = slateRows.reduce((total, row) => total + (row.summary?.recommended_picks ?? 0), 0)
  const attentionRows = slateRows.filter((row) => {
    const action = gameAction(row)
    return action === 'Refresh odds' || action === 'Generate picks' || action === 'Review board' || action === 'Paused'
  })
  const nextCheckText = lineupWatch?.summary?.next_check_minutes
    ? `Next lineup check in ${lineupWatch.summary.next_check_minutes} min`
    : 'No extra lineup check needed right now'

  return (
    <>
      {coverageSummary ? (
        <section className="metric-grid todays-slate-metrics">
          <MetricCard label="Games" value={coverageSummary.total_games} icon={<CalendarDays size={22} />} tone="neutral" />
          <MetricCard label="Full Lineups" value={coverageSummary.games_with_both_lineups} icon={<ShieldCheck size={22} />} tone="green" />
          <MetricCard label="Prediction Rows" value={predictionRows} icon={<Activity size={22} />} tone="amber" />
          <MetricCard label="Matched Odds" value={matchedOddsRows} icon={<BarChart3 size={22} />} tone="neutral" />
          <MetricCard label="Picks Ready" value={picksReady} icon={<Target size={22} />} tone="green" />
        </section>
      ) : null}

      <section className="slate-automation-strip">
        <AutomationHealthBanner automationStatus={automationStatus} compact />
        <div className="slate-next-check">
          <Clock3 size={16} />
          <span>{nextCheckText}</span>
          {lineupWatch?.summary?.high_priority_games ? (
            <strong>{lineupWatch.summary.high_priority_games} need attention</strong>
          ) : (
            <strong>No urgent games</strong>
          )}
        </div>
      </section>

      <section className="panel todays-slate-panel">
        <div className="panel-header todays-slate-header">
          <div>
            <h2>Today&apos;s Slate</h2>
            <p>One row per game: first pitch, venue, lineups, model/odds readiness, and pick status.</p>
          </div>
          <div className="slate-filter-chips" aria-label="Slate filters">
            <span>All games</span>
            <span>Needs attention</span>
            <span>Ready</span>
            <span>Late games</span>
          </div>
        </div>

        {slateRows.length ? (
          <div className="slate-game-list">
            <div className="slate-game-header-row" aria-hidden="true">
              <span>Game</span>
              <span>Venue / Weather</span>
              <span>Lineups</span>
              <span>Model + Odds</span>
              <span>Pick Status</span>
              <span>Action</span>
            </div>
            {slateRows.map((row) => {
              const action = gameAction(row)
              const summary = row.summary
              const pickLabel =
                (summary?.recommended_picks ?? 0) > 0
                  ? `${summary?.recommended_picks} picks`
                  : (summary?.watchlist_rows ?? 0) > 0
                    ? `${summary?.watchlist_rows} watchlist`
                    : summary?.readiness_status ?? 'Waiting'

              return (
                <article className="slate-game-row" key={row.key}>
                  <div className="slate-game-matchup">
                    <div className="team-matchup-inline">
                      <TeamBadge team={row.awayTeam} />
                      <span>at</span>
                      <TeamBadge team={row.homeTeam} />
                    </div>
                    <strong>{formatTime(row.firstPitch)}</strong>
                  </div>

                  <div className="slate-venue-cell">
                    <strong>{row.venue}</strong>
                    <span>{String(row.gameStatus ?? '').toLowerCase().includes('postponed') ? 'Postponed' : row.weather}</span>
                  </div>

                  <div className="slate-lineup-cell">
                    <span className={lineupClass(row.awayLineupPosted)}>{lineupLabel(row.awayTeam, row.awayLineupPosted, row.awayBatters)}</span>
                    <span className={lineupClass(row.homeLineupPosted)}>{lineupLabel(row.homeTeam, row.homeLineupPosted, row.homeBatters)}</span>
                  </div>

                  <div className="slate-model-cell">
                    <span className={readinessClass(summary?.readiness_status)}>{summary?.readiness_status ?? 'Waiting'}</span>
                    <small>
                      {(summary?.prediction_rows ?? 0) > 0 || (summary?.odds_matched_rows ?? 0) > 0
                        ? `${summary?.prediction_rows ?? 0} predictions · ${summary?.odds_matched_rows ?? summary?.edge_rows ?? 0} odds`
                        : summary?.readiness_detail ?? 'Waiting for lineups'}
                    </small>
                  </div>

                  <div className="slate-pick-cell">
                    <strong>{pickLabel}</strong>
                    <span>{summary?.max_edge_pct !== null && summary?.max_edge_pct !== undefined ? `Max edge ${formatPercent(summary.max_edge_pct)}` : 'No edge board yet'}</span>
                  </div>

                  {action === 'Review board' && summary ? (
                    <button
                      className="primary-button compact-button"
                      onClick={() => setSelectedGame(summary)}
                      type="button"
                    >
                      Review board
                    </button>
                  ) : action === 'Waiting' || action === 'Quiet' ? (
                    <span className="slate-action-empty" aria-hidden="true" />
                  ) : (
                    <span className={actionPillClass(action)}>{action}</span>
                  )}
                </article>
              )
            })}
          </div>
        ) : (
          <EmptyState title="No games loaded" body="Run the lineup check to import today&apos;s schedule and game context." />
        )}
      </section>

      <section className="panel slate-attention-panel">
        <div className="panel-header">
          <div>
            <h2>Needs Attention</h2>
            <p>Only games where there is something useful to do or know.</p>
          </div>
          <button className="secondary-button compact-button" onClick={() => setShowRawCoverage((current) => !current)} type="button">
            {showRawCoverage ? 'Hide raw coverage' : 'Show raw coverage'}
          </button>
        </div>

        {attentionRows.length ? (
          <div className="slate-attention-list">
            {attentionRows.slice(0, 6).map((row) => {
              const action = gameAction(row)
              return (
                <div className="slate-attention-row" key={`attention-${row.key}`}>
                  <span className={action === 'Paused' ? 'status-badge danger' : action === 'Review board' ? 'status-badge ok' : 'status-badge warn'}>
                    {action}
                  </span>
                  <strong>
                    <TeamBadge team={row.awayTeam} /> at <TeamBadge team={row.homeTeam} />
                  </strong>
                  <p>
                    {action === 'Paused'
                      ? 'This game is not part of pick generation while postponed.'
                      : row.summary?.readiness_detail ?? 'This game has reached the next useful pipeline step.'}
                  </p>
                </div>
              )
            })}
          </div>
        ) : (
          <EmptyState title="Nothing needs attention" body="The slate is loaded and there is no manual action to take right now." />
        )}

        {showRawCoverage && lineupCoverage?.rows?.length ? (
          <div className="table-card raw-table-card slate-raw-table">
            <table>
              <thead>
                <tr>
                  <th>Game</th>
                  <th>First Pitch</th>
                  <th>Status</th>
                  <th>Away Lineup</th>
                  <th>Home Lineup</th>
                  <th>Away Batters</th>
                  <th>Home Batters</th>
                </tr>
              </thead>
              <tbody>
                {lineupCoverage.rows.map((row, index) => (
                  <tr key={`${row.game_pk}-raw-${index}`}>
                    <td data-label="Game">
                      <span className="team-matchup-inline">
                        <TeamBadge team={row.away_team} />
                        <span>at</span>
                        <TeamBadge team={row.home_team} />
                      </span>
                    </td>
                    <td data-label="First Pitch">{formatTime(row.first_pitch_time_utc)}</td>
                    <td data-label="Status">{row.game_status ?? 'Unknown'}</td>
                    <td data-label="Away Lineup">{row.away_lineup_posted ? 'Posted' : 'Pending'}</td>
                    <td data-label="Home Lineup">{row.home_lineup_posted ? 'Posted' : 'Pending'}</td>
                    <td data-label="Away Batters">{row.away_batters_imported ?? 0}</td>
                    <td data-label="Home Batters">{row.home_batters_imported ?? 0}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>
      <GameDrilldownDrawer game={selectedGame} onClose={() => setSelectedGame(null)} />
    </>
  )
}
