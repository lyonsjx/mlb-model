import { X } from 'lucide-react'
import PlayerIdentity from './PlayerIdentity'
import TeamBadge from './TeamBadge'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import type { PerformanceBetDetail } from '../types/dashboard'

export default function BetDetailDrawer({
  bet,
  onClose,
}: {
  bet: PerformanceBetDetail | null
  onClose: () => void
}) {
  if (!bet) return null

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
            <div><span>Bet date</span><strong>{bet.bet_date || 'N/A'}</strong></div>
            <div><span>Game date</span><strong>{bet.game_date || 'N/A'}</strong></div>
            <div><span>Status</span><strong>{bet.status}</strong></div>
          </div>
        </div>

        <div className="drawer-section">
          <h3>Model Audit</h3>
          <div className="drawer-list">
            <div><span>Model probability</span><strong>{formatPercent(bet.calibrated_hit_probability_pct)}</strong></div>
            <div><span>Implied probability</span><strong>{formatPercent(bet.sportsbook_implied_probability_pct)}</strong></div>
            <div><span>Edge</span><strong>{formatPercent(bet.model_edge_pct)}</strong></div>
            <div><span>Actual hits</span><strong>{bet.actual_hits ?? 'N/A'}</strong></div>
            <div><span>Data quality</span><strong>{bet.data_quality_flag ?? 'N/A'}</strong></div>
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
