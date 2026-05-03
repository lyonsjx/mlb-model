
import { useState } from 'react'
import { Activity, CircleDollarSign, ShieldCheck, TrendingUp } from 'lucide-react'
import AlertsPanel from '../components/AlertsPanel'
import AutomationHealthBanner from '../components/AutomationHealthBanner'
import DataFreshnessPanel from '../components/DataFreshnessPanel'
import EmptyState from '../components/EmptyState'
import MetricCard from '../components/MetricCard'
import PickCard from '../components/PickCard'
import PickDetailDrawer from '../components/PickDetailDrawer'
import TeamBadge from '../components/TeamBadge'
import { formatCurrency, formatDateTime, formatPercent, formatTime } from '../lib/formatters'
import type { AlertsPayload, AutomationStatusPayload, FileStatusPayload, OverviewPayload, PickRow, PipelineStatus } from '../types/dashboard'

export default function OverviewPage({
  overview,
  pipelineStatus,
  fileStatus,
  alertsPayload,
  automationStatus,
  onRefresh,
}: {
  overview: OverviewPayload
  pipelineStatus: PipelineStatus | null
  fileStatus: FileStatusPayload | null
  alertsPayload: AlertsPayload | null
  automationStatus: AutomationStatusPayload | null
  onRefresh: () => Promise<void>
}) {
  const [selectedPick, setSelectedPick] = useState<PickRow | null>(null)
  const gamesWithPicks = overview.games_summary.filter((game) => game.recommended_picks > 0).length

  const topGames = [...overview.games_summary]
    .sort((a, b) => {
      if (b.recommended_picks !== a.recommended_picks) {
        return b.recommended_picks - a.recommended_picks
      }
      return (b.max_edge_pct ?? -999) - (a.max_edge_pct ?? -999)
    })
    .slice(0, 8)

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
      <section className="metric-grid">
        <MetricCard
          label="Recommended Picks"
          value={overview.recommended_picks_count}
          icon={<Activity size={22} />}
          tone="green"
        />
        <MetricCard
          label="Max Edge"
          value={formatPercent(overview.max_edge_pct)}
          icon={<TrendingUp size={22} />}
          tone="green"
        />
        <MetricCard
          label="Pipeline"
          value={pipelineStatus?.healthy ? 'Healthy' : 'Review'}
          icon={<ShieldCheck size={22} />}
          tone={pipelineStatus?.healthy ? 'green' : 'amber'}
        />
        <MetricCard
          label="Pending Exposure"
          value={formatCurrency(overview.bet_summary.pending_exposure)}
          icon={<CircleDollarSign size={22} />}
          tone="amber"
        />
      </section>

      <section className="freshness-strip" aria-label="Key data freshness">
        <span>Lineups {formatDateTime(fileStatus?.files.lineup_coverage_csv?.modified_at)}</span>
        <span>Odds {formatDateTime(fileStatus?.files.edge_report_csv?.modified_at)}</span>
        <span>Picks {formatDateTime(fileStatus?.files.recommended_picks_csv?.modified_at)}</span>
        <span>Bet log {formatDateTime(fileStatus?.files.bet_log_csv?.modified_at)}</span>
      </section>

      <AutomationHealthBanner automationStatus={automationStatus} compact />

      <AlertsPanel alertsPayload={alertsPayload} onRefresh={onRefresh} />

      <section className="content-grid two-column-main">
        <div className="panel">
          <div className="panel-header">
            <div>
              <h2>Top Recommended Picks</h2>
              <p>Best current picks with stake sizes based on your bankroll settings.</p>
            </div>
          </div>

          <div className="pick-grid">
            {overview.top_picks.length ? (
              overview.top_picks.map((pick, index) => (
                <PickCard key={`${pick.batter_name}-${index}`} pick={pick} onOpenDetails={setSelectedPick} />
              ))
            ) : (
              <EmptyState
                title="No recommended picks yet"
                body="Generate picks after lineups and odds are ready, or open Today's Games to see what is still missing."
              />
            )}
          </div>
        </div>

        <aside className="panel side-panel">
          <h2>Bankroll</h2>
          <div className="stacked-stat">
            <span>Current bankroll</span>
            <strong>{formatCurrency(overview.bankroll.settings.current_bankroll)}</strong>
          </div>
          <div className="stacked-stat">
            <span>Unit size</span>
            <strong>{formatCurrency(overview.bankroll.metrics.unit_size_dollars)}</strong>
          </div>
          <div className="stacked-stat">
            <span>Net P/L</span>
            <strong>{formatCurrency(overview.bankroll.metrics.profit_loss_dollars)}</strong>
          </div>
          <div className="stacked-stat">
            <span>Bankroll ROI</span>
            <strong>{formatPercent(overview.bankroll.metrics.roi_pct)}</strong>
          </div>
        </aside>
      </section>

      <DataFreshnessPanel fileStatus={fileStatus} />

      <section className="content-grid three-column">
        <div className="panel">
          <h2>Today&apos;s Games</h2>
          <div className="mini-metric-row">
            <span>{overview.games_summary.length} games with predictions</span>
            <span>{gamesWithPicks} with picks</span>
          </div>
          <div className="table-card">
            <table>
              <thead>
                <tr>
                  <th>Matchup</th>
                  <th>First Pitch</th>
                  <th>Picks</th>
                  <th>Max Edge</th>
                </tr>
              </thead>
              <tbody>
                {topGames.map((game) => (
                  <tr key={game.matchup}>
                    <td data-label="Matchup">{renderMatchup(game.matchup)}</td>
                    <td data-label="First Pitch">{formatTime(game.first_pitch_time_utc)}</td>
                    <td data-label="Picks">{game.recommended_picks}</td>
                    <td data-label="Max Edge">{formatPercent(game.max_edge_pct)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="panel">
          <h2>Bet Log</h2>
          <div className="stacked-stat compact">
            <span>Logged bets</span>
            <strong>{overview.bet_summary.logged_bets}</strong>
          </div>
          <div className="stacked-stat compact">
            <span>Settled P/L</span>
            <strong>{formatCurrency(overview.bet_summary.settled_profit_loss)}</strong>
          </div>
          <div className="stacked-stat compact">
            <span>Settled ROI</span>
            <strong>{formatPercent(overview.bet_summary.settled_roi_pct)}</strong>
          </div>
        </div>

        <div className="panel">
          <h2>Calibration</h2>
          {overview.calibration_summary ? (
            <>
              <div className="stacked-stat compact">
                <span>Evaluated Bets</span>
                <strong>{overview.calibration_summary.rows ?? 0}</strong>
              </div>
              <div className="stacked-stat compact">
                <span>Actual hit rate</span>
                <strong>{formatPercent(overview.calibration_summary.actual_hit_rate_pct)}</strong>
              </div>
              <div className="stacked-stat compact">
                <span>Calibration error</span>
                <strong>{formatPercent(overview.calibration_summary.calibration_error_pct)}</strong>
              </div>
            </>
          ) : (
            <p className="muted">Calibration will appear after predictions have been evaluated against final results.</p>
          )}
        </div>
      </section>
      <PickDetailDrawer pick={selectedPick} onClose={() => setSelectedPick(null)} />
    </>
  )
}
