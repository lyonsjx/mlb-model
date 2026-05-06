
import { useMemo, useState } from 'react'
import {
  Activity,
  BarChart3,
  CalendarDays,
  Clock3,
  Cloud,
  CloudRain,
  CloudSun,
  ShieldCheck,
  Sun,
  Target,
  Thermometer,
  Wind,
} from 'lucide-react'
import AutomationHealthBanner from '../components/AutomationHealthBanner'
import EmptyState from '../components/EmptyState'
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
  weatherCondition?: string | null
  temperatureF?: number | null
  windText?: string | null
  windSpeedMph?: number | null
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
  if (!row) return 'Weather pending'
  const parts = [
    cleanWeatherCondition(row.weather_condition),
    validTemperature(row.temperature_f) !== null ? `${validTemperature(row.temperature_f)}F` : null,
    cleanWindText(row.wind_text, row.wind_speed_mph),
  ].filter(Boolean)
  return parts.length ? parts.join(' · ') : 'Weather pending'
}

function venueName(homeTeam?: string | null, venue?: string | null) {
  const teamVenue = HOME_VENUES[String(homeTeam ?? '').trim().toUpperCase()]
  const providedVenue = venue && !/tbd/i.test(venue) ? venue : null
  return teamVenue || providedVenue || 'Venue unavailable'
}

function lineupClass(posted?: boolean) {
  return posted ? 'status-badge ok' : 'status-badge warn'
}

function lineupLabel(team?: string, posted?: boolean) {
  if (posted) return `${team ?? 'Team'} posted`
  return `${team ?? 'Team'} pending`
}

function renderWeatherIcon(condition?: string | null) {
  const normalized = String(condition ?? '').toLowerCase()
  if (normalized.includes('rain') || normalized.includes('shower') || normalized.includes('storm')) return <CloudRain size={14} />
  if (normalized.includes('partly') || normalized.includes('mostly')) return <CloudSun size={14} />
  if (normalized.includes('sun') || normalized.includes('clear')) return <Sun size={14} />
  return <Cloud size={14} />
}

function cleanWeatherCondition(condition?: string | null) {
  const normalized = String(condition ?? '').trim()
  if (!normalized || /^(tbd|unknown|n\/a|weather tbd|weather pending)$/i.test(normalized)) return null
  return normalized
}

function validTemperature(value?: number | string | null) {
  const numeric = Number(value)
  if (!Number.isFinite(numeric)) return null
  if (numeric < 20 || numeric > 120) return null
  return Math.round(numeric)
}

function cleanWindText(windText?: string | null, windSpeedMph?: number | string | null) {
  const text = String(windText ?? '').trim()
  if (text && !/^(tbd|unknown|n\/a|none)$/i.test(text)) return text
  const speed = Number(windSpeedMph)
  if (!Number.isFinite(speed) || speed <= 0) return null
  return `${Math.round(speed)} mph wind`
}

function temperatureClass(value?: number | null) {
  if (!Number.isFinite(Number(value))) return 'is-neutral'
  if (Number(value) <= 55) return 'is-cold'
  if (Number(value) >= 80) return 'is-hot'
  return 'is-temperate'
}

function WeatherLine({ row }: { row: SlateRow }) {
  const conditionText = cleanWeatherCondition(row.weatherCondition)
  const weatherIcon = renderWeatherIcon(conditionText)
  const temperature = validTemperature(row.temperatureF)
  const tempText = temperature !== null ? `${temperature}F` : null
  const windText = cleanWindText(row.windText, row.windSpeedMph)

  if (!conditionText && !tempText && !windText) {
    return (
      <span className="slate-weather-line">
        <span className="slate-weather-item is-muted">
          <Cloud size={14} />
          <span>Weather pending</span>
        </span>
      </span>
    )
  }

  return (
    <span className="slate-weather-line">
      {conditionText ? (
        <span className="slate-weather-item">
          {weatherIcon}
          <span>{conditionText}</span>
        </span>
      ) : null}
      {tempText ? (
        <span className={`slate-weather-item ${temperatureClass(temperature)}`}>
          <Thermometer size={14} />
          <span>{tempText}</span>
        </span>
      ) : null}
      {windText ? (
        <span className="slate-weather-item">
          <Wind size={14} />
          <span>{windText}</span>
        </span>
      ) : null}
    </span>
  )
}

function modelOddsStatus(row: SlateRow) {
  const summary = row.summary
  const predictionRows = summary?.prediction_rows ?? 0
  const oddsRows = summary?.odds_matched_rows ?? summary?.edge_rows ?? 0

  if (String(row.gameStatus ?? '').toLowerCase().includes('postponed')) {
    return { label: 'Postponed', detail: null, className: 'status-badge danger' }
  }

  if (predictionRows > 0 && oddsRows > 0) {
    return {
      label: `${predictionRows} hitters · ${oddsRows} odds`,
      detail: null,
      className: 'status-badge ok',
    }
  }

  if (predictionRows > 0) {
    return {
      label: `${predictionRows} hitters · odds pending`,
      detail: null,
      className: 'status-badge warn',
    }
  }

  if (row.awayLineupPosted && row.homeLineupPosted) {
    return { label: 'Model pending', detail: null, className: 'status-badge warn' }
  }

  if (row.awayLineupPosted || row.homeLineupPosted) {
    return {
      label: row.awayLineupPosted ? 'Need home lineup' : 'Need away lineup',
      detail: null,
      className: 'status-badge warn',
    }
  }

  return { label: 'Need lineups', detail: null, className: 'status-badge' }
}

function pickStatus(summary?: GameSummaryRow) {
  if ((summary?.recommended_picks ?? 0) > 0) return `${summary?.recommended_picks} picks`
  if ((summary?.watchlist_rows ?? 0) > 0) return `${summary?.watchlist_rows} watchlist`
  if ((summary?.recommendation_candidate_rows ?? 0) > 0) return `${summary?.recommendation_candidate_rows} qualified`
  if ((summary?.odds_matched_rows ?? summary?.edge_rows ?? 0) > 0) return '0 picks'
  return 'No board'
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
          weatherCondition: row.weather_condition,
          temperatureF: row.temperature_f !== null && row.temperature_f !== undefined ? Number(row.temperature_f) : null,
          windText: row.wind_text ?? null,
          windSpeedMph: row.wind_speed_mph !== null && row.wind_speed_mph !== undefined ? Number(row.wind_speed_mph) : null,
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
          weather: 'Weather pending',
          weatherCondition: null,
        temperatureF: null,
        windText: null,
        windSpeedMph: null,
        summary: game,
      }
    })
  }, [lineupCoverage?.rows, overview.games_summary])

  const predictionRows = slateRows.reduce((total, row) => total + (row.summary?.prediction_rows ?? 0), 0)
  const matchedOddsRows = slateRows.reduce((total, row) => total + (row.summary?.odds_matched_rows ?? row.summary?.edge_rows ?? 0), 0)
  const picksReady = slateRows.reduce((total, row) => total + (row.summary?.recommended_picks ?? 0), 0)
  const attentionRows = slateRows.filter((row) => {
    const summary = row.summary
    return (
      String(row.gameStatus ?? '').toLowerCase().includes('postponed') ||
      (summary?.recommended_picks ?? 0) > 0 ||
      (summary?.watchlist_rows ?? 0) > 0 ||
      ((summary?.prediction_rows ?? 0) > 0 && (summary?.odds_matched_rows ?? 0) === 0) ||
      (row.awayLineupPosted && row.homeLineupPosted && (summary?.prediction_rows ?? 0) === 0)
    )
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
          </div>
        </div>

        {slateRows.length ? (
          <div className="slate-game-list">
            <div className="slate-game-header-row" aria-hidden="true">
              <span>Game</span>
              <span>Venue / Weather</span>
              <span>Lineups</span>
              <span>Model + Odds</span>
              <span>Picks</span>
            </div>
            {slateRows.map((row) => {
              const summary = row.summary
              const modelStatus = modelOddsStatus(row)
              const maxEdgeText =
                summary?.max_edge_pct !== null && summary?.max_edge_pct !== undefined
                  ? `Max ${formatPercent(summary.max_edge_pct)}`
                  : null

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
                    {String(row.gameStatus ?? '').toLowerCase().includes('postponed') ? (
                      <span className="slate-weather-line">
                        <span className="slate-weather-item is-muted">
                          <Cloud size={14} />
                          <span>Postponed</span>
                        </span>
                      </span>
                    ) : (
                      <WeatherLine row={row} />
                    )}
                  </div>

                  <div className="slate-lineup-cell">
                    <span className={lineupClass(row.awayLineupPosted)}>{lineupLabel(row.awayTeam, row.awayLineupPosted)}</span>
                    <span className={lineupClass(row.homeLineupPosted)}>{lineupLabel(row.homeTeam, row.homeLineupPosted)}</span>
                  </div>

                  <div className="slate-model-cell">
                    <span className={modelStatus.className}>{modelStatus.label}</span>
                    {modelStatus.detail ? <small>{modelStatus.detail}</small> : null}
                  </div>

                  <div className="slate-pick-cell">
                    <strong>{pickStatus(summary)}</strong>
                    {maxEdgeText ? <span>{maxEdgeText}</span> : null}
                  </div>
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
              const modelStatus = modelOddsStatus(row)
              const hasBoard =
                (row.summary?.recommended_picks ?? 0) > 0 ||
                (row.summary?.watchlist_rows ?? 0) > 0 ||
                (row.summary?.edge_rows ?? 0) > 0
              return (
                <div className="slate-attention-row" key={`attention-${row.key}`}>
                  <span className={modelStatus.className}>{modelStatus.label}</span>
                  <strong>
                    <TeamBadge team={row.awayTeam} /> at <TeamBadge team={row.homeTeam} />
                  </strong>
                  <p>
                    {hasBoard
                      ? pickStatus(row.summary)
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
    </>
  )
}
