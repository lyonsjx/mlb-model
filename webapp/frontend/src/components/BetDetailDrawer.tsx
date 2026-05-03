import { X } from 'lucide-react'
import PlayerIdentity from './PlayerIdentity'
import TeamBadge from './TeamBadge'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import type { BetLogRow, PerformanceBetDetail } from '../types/dashboard'

function strategyLabel(value?: string | null) {
  if (!value) return 'Untracked'
  return value
    .split(/[_\s-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ')
}

export default function BetDetailDrawer({
  bet,
  onClose,
}: {
  bet: (BetLogRow | PerformanceBetDetail) | null
  onClose: () => void
}) {
  if (!bet) return null
  const modelBet = bet as Partial<PerformanceBetDetail>
  const source =
    bet.notes?.toLowerCase().includes('watchlist')
      ? 'Watchlist'
      : bet.notes?.trim()
        ? 'Logged bet'
        : 'Manual or imported bet'
  const hasModelAudit =
    modelBet.blended_hit_probability_pct !== undefined ||
    modelBet.calibrated_hit_probability_pct !== undefined ||
    modelBet.model_edge_pct !== undefined ||
    modelBet.actual_hits !== undefined

  return (
    <div className="drawer-backdrop" role="presentation" onClick={onClose}>
      <aside className="detail-drawer" role="dialog" aria-modal="true" aria-label="Bet details" onClick={(event) => event.stopPropagation()}>
        <div className="drawer-header">
          <div>
            <h2>Bet Detail</h2>
            <p className="team-matchup-inline">
              <PlayerIdentity playerId={bet.batter_id} name={bet.batter_name} />
            </p>
          </div>
          <button className="icon-button secondary-button" onClick={onClose} aria-label="Close bet details">
            <X size={18} />
          </button>
        </div>

        <div className="drawer-stat-grid">
          <div><span>Stake</span><strong>{formatCurrency(Number(bet.stake_dollars))}</strong></div>
          <div><span>Odds</span><strong>{formatOdds(Number(bet.american_odds))}</strong></div>
          <div><span>Result</span><strong>{bet.result}</strong></div>
          <div><span>P/L</span><strong>{formatCurrency(Number(bet.profit_loss_dollars))}</strong></div>
        </div>

        <div className="drawer-section">
          <h3>Game Context</h3>
          <div className="drawer-list">
            <div><span>Matchup</span><strong><TeamBadge team={bet.team} /> vs <TeamBadge team={bet.opponent} /></strong></div>
            <div><span>Book</span><strong>{bet.sportsbook}</strong></div>
            <div><span>Market</span><strong>{bet.market || 'over_hits'} {Number(bet.line ?? 0.5)}</strong></div>
            <div><span>Bet date</span><strong>{bet.bet_date || 'N/A'}</strong></div>
            <div><span>Game date</span><strong>{bet.game_date || 'N/A'}</strong></div>
            <div><span>Status</span><strong>{bet.status}</strong></div>
            <div><span>Source</span><strong>{source}</strong></div>
            <div><span>Strategy</span><strong>{strategyLabel(bet.strategy_mode)}</strong></div>
          </div>
        </div>

        {hasModelAudit ? (
          <div className="drawer-section">
            <h3>Model Audit</h3>
            <div className="drawer-list">
              <div><span>Blended probability</span><strong>{formatPercent(modelBet.blended_hit_probability_pct ?? modelBet.calibrated_hit_probability_pct)}</strong></div>
              <div><span>Model probability</span><strong>{formatPercent(modelBet.calibrated_hit_probability_pct)}</strong></div>
              <div><span>Implied probability</span><strong>{formatPercent(modelBet.sportsbook_implied_probability_pct)}</strong></div>
              <div><span>Blend edge</span><strong>{formatPercent(modelBet.model_edge_pct)}</strong></div>
              <div><span>Raw edge</span><strong>{formatPercent(modelBet.raw_model_edge_pct)}</strong></div>
              <div><span>Actual hits</span><strong>{modelBet.actual_hits ?? 'N/A'}</strong></div>
              <div><span>Data quality</span><strong>{modelBet.data_quality_flag ?? 'N/A'}</strong></div>
            </div>
          </div>
        ) : (
          <div className="drawer-section">
            <h3>Model Audit</h3>
            <p>This saved bet does not have model audit fields attached in the current bet log.</p>
          </div>
        )}

        <div className="drawer-section">
          <h3>Closing Line Value</h3>
          <div className="drawer-list">
            <div><span>Status</span><strong>{modelBet.clv_status ?? 'No current match'}</strong></div>
            <div><span>Taken odds</span><strong>{formatOdds(Number(bet.american_odds))}</strong></div>
            <div><span>Latest odds</span><strong>{formatOdds(modelBet.latest_american_odds)}</strong></div>
            <div><span>Opening implied</span><strong>{formatPercent(modelBet.opening_implied_probability_pct)}</strong></div>
            <div><span>Latest implied</span><strong>{formatPercent(modelBet.latest_implied_probability_pct)}</strong></div>
            <div><span>CLV</span><strong>{formatPercent(modelBet.clv_implied_probability_pct)}</strong></div>
          </div>
        </div>

        {bet.notes ? (
          <div className="drawer-section">
            <h3>Notes</h3>
            <p>{bet.notes}</p>
          </div>
        ) : null}
      </aside>
    </div>
  )
}
