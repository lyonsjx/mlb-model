
import { useState } from 'react'
import { Activity, BarChart3, CalendarDays, ShieldCheck } from 'lucide-react'
import AutomationHealthBanner from '../components/AutomationHealthBanner'
import EmptyState from '../components/EmptyState'
import GameDrilldownDrawer from '../components/GameDrilldownDrawer'
import MetricCard from '../components/MetricCard'
import LineupWatchPanel from '../components/LineupWatchPanel'
import TeamBadge from '../components/TeamBadge'
import { formatPercent, formatTime } from '../lib/formatters'
import type { AutomationStatusPayload, GameSummaryRow, LineupCoveragePayload, LineupWatchPayload, OverviewPayload } from '../types/dashboard'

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
  const coverageSummary = lineupCoverage?.summary

  function readinessClass(status?: string) {
    if (status === 'Picks available') return 'status-badge ok'
    if (status === 'No qualifying picks' || status === 'Predictions ready') return 'status-badge warn'
    if (status === 'Review') return 'status-badge danger'
    return 'status-badge'
  }

  function renderMatchup(matchup: string) {
    const [team, opponent] = matchup.split(' vs ')

    if (!team || !opponent) {
      return matchup
    }

    return (
      <span className="team-matchup-inline">
        <TeamBadge team={team} />
        <span>vs</span>
        <TeamBadge team={opponent} />
      </span>
    )
  }

  return (
    <>
      {coverageSummary ? (
        <section className="metric-grid">
          <MetricCard label="Games Today" value={coverageSummary.total_games} icon={<CalendarDays size={22} />} tone="neutral" />
          <MetricCard label="Both Lineups In" value={coverageSummary.games_with_both_lineups} icon={<ShieldCheck size={22} />} tone="green" />
          <MetricCard
            label="Team Lineups In"
            value={`${coverageSummary.posted_team_lineups}/${coverageSummary.total_team_lineups}`}
            icon={<Activity size={22} />}
            tone="amber"
          />
          <MetricCard label="Imported Batters" value={coverageSummary.imported_batters} icon={<BarChart3 size={22} />} tone="neutral" />
        </section>
      ) : null}

      <AutomationHealthBanner automationStatus={automationStatus} compact />

      <LineupWatchPanel lineupWatch={lineupWatch} />

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Lineup Coverage</h2>
            <p>Every scheduled game for today, with first pitch and official lineup status.</p>
          </div>
        </div>

        {lineupCoverage?.rows?.length ? (
          <div className="table-card">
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
                  <tr key={`${row.game_pk}-${index}`}>
                    <td data-label="Game">
                      <span className="team-matchup-inline">
                        <TeamBadge team={row.away_team} />
                        <span>at</span>
                        <TeamBadge team={row.home_team} />
                      </span>
                    </td>
                    <td data-label="First Pitch">{formatTime(row.first_pitch_time_utc)}</td>
                    <td data-label="Status">{row.game_status ?? 'Unknown'}</td>
                    <td data-label="Away Lineup">
                      <span className={row.away_lineup_posted ? 'status-badge ok' : 'status-badge warn'}>
                        {row.away_lineup_posted ? 'Posted' : 'Missing'}
                      </span>
                    </td>
                    <td data-label="Home Lineup">
                      <span className={row.home_lineup_posted ? 'status-badge ok' : 'status-badge warn'}>
                        {row.home_lineup_posted ? 'Posted' : 'Missing'}
                      </span>
                    </td>
                    <td data-label="Away Batters">{row.away_batters_imported ?? 0}</td>
                    <td data-label="Home Batters">{row.home_batters_imported ?? 0}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">Lineup coverage has not been generated yet. Check lineups or generate today&apos;s picks first.</p>
        )}
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Games Ready for Picks</h2>
            <p>Games that have enough lineup, model, and odds data to evaluate betting opportunities.</p>
          </div>
        </div>
        {overview.games_summary.length ? (
          <div className="table-card">
            <table>
              <thead>
                <tr>
                  <th>Matchup</th>
                  <th>First Pitch</th>
                  <th>Pick Status</th>
                  <th>Recommended Picks</th>
                  <th>Predictions</th>
                  <th>Matched Odds</th>
                  <th>Qualified Bets</th>
                  <th>Watchlist</th>
                  <th>Positive Edges</th>
                  <th>Max Blend Edge</th>
                  <th>Avg Blend Edge</th>
                  <th>Notes</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {overview.games_summary.map((game) => (
                  <tr key={game.matchup}>
                    <td data-label="Matchup">{renderMatchup(game.matchup)}</td>
                    <td data-label="First Pitch">{formatTime(game.first_pitch_time_utc)}</td>
                    <td data-label="Pick Status">
                      <span className={readinessClass(game.readiness_status)}>{game.readiness_status ?? 'Review'}</span>
                      {game.readiness_detail ? <p className="table-subtext">{game.readiness_detail}</p> : null}
                    </td>
                    <td data-label="Recommended Picks">{game.recommended_picks}</td>
                    <td data-label="Predictions">{game.prediction_rows ?? 0}</td>
                    <td data-label="Matched Odds">{game.odds_matched_rows ?? game.edge_rows}</td>
                    <td data-label="Qualified Bets">{game.recommendation_candidate_rows ?? 0}</td>
                    <td data-label="Watchlist">
                      {game.watchlist_rows ? <span className="status-badge warn">{game.watchlist_rows}</span> : 0}
                    </td>
                    <td data-label="Positive Edges">{game.edge_rows}</td>
                    <td data-label="Max Blend Edge">{formatPercent(game.max_edge_pct)}</td>
                    <td data-label="Avg Blend Edge">{formatPercent(game.avg_edge_pct)}</td>
                    <td data-label="Notes">
                      {game.recommended_picks > 0 ? (
                        <span className="status-badge ok">Picks ready</span>
                      ) : game.recommendation_block_reason ? (
                        <span className="pick-reason-text">{game.recommendation_block_reason}</span>
                      ) : (
                        <span className="muted">No notes</span>
                      )}
                    </td>
                    <td data-label="Details">
                      <button className="secondary-button compact-button" onClick={() => setSelectedGame(game)}>
                        Review
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            title="No games are ready yet"
            body="Check lineups and generate today&apos;s picks once official batting orders and odds are available."
          />
        )}
      </section>
      <GameDrilldownDrawer game={selectedGame} onClose={() => setSelectedGame(null)} />
    </>
  )
}
