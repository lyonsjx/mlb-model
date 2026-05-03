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

function formatDetailValue(value?: string | number | null) {
  if (value === null || value === undefined || value === '') return 'Unknown'
  const text = String(value)
  const knownLabels: Record<string, string> = {
    missing_batter_history: 'Batter history missing',
    missing_pitcher_history: 'Pitcher history missing',
    missing_pitcher_history_and_split: 'Pitcher history + split data missing',
    missing_batter_history_and_split: 'Batter history + split data missing',
    complete: 'Complete',
  }
  if (knownLabels[text]) return knownLabels[text]
  return text
    .replace(/_/g, ' ')
    .replace(/\band\b/gi, '&')
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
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
        <div className="drawer-header drawer-hero">
          <div className="drawer-title-block">
            <span className={bet.status === 'Settled' ? 'status-badge ok' : 'status-badge warn'}>{bet.status}</span>
            <h2>Bet Details</h2>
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
          <h3>Game Details</h3>
          <div className="drawer-list">
            <div><span>Matchup</span><strong><TeamBadge team={bet.team} /> vs <TeamBadge team={bet.opponent} /></strong><small>Game context</small></div>
            <div><span>Book</span><strong>{bet.sportsbook || 'Unknown'}</strong><small>Where the bet was placed</small></div>
            <div><span>Market</span><strong>{bet.market || 'over_hits'} {Number(bet.line ?? 0.5)}</strong><small>Tracked prop</small></div>
            <div><span>Bet Date</span><strong>{bet.bet_date || 'Unknown'}</strong><small>Date logged</small></div>
            <div><span>Game Date</span><strong>{bet.game_date || 'Unknown'}</strong><small>Date settled against results</small></div>
            <div><span>Status</span><strong>{bet.status}</strong><small>Current tracking state</small></div>
            <div><span>Source</span><strong>{source}</strong><small>How it entered the log</small></div>
            <div><span>Strategy</span><strong>{strategyLabel(bet.strategy_mode)}</strong><small>Bet grouping</small></div>
          </div>
        </div>

        {hasModelAudit ? (
          <div className="drawer-section">
            <h3>Model Details</h3>
            <div className="drawer-list">
              <div><span>Blended Prob.</span><strong>{formatPercent(modelBet.blended_hit_probability_pct ?? modelBet.calibrated_hit_probability_pct)}</strong><small>Model + market blend</small></div>
              <div><span>Model Prob.</span><strong>{formatPercent(modelBet.calibrated_hit_probability_pct)}</strong><small>Calibrated model output</small></div>
              <div><span>Book Implied</span><strong>{formatPercent(modelBet.sportsbook_implied_probability_pct)}</strong><small>Probability from odds</small></div>
              <div><span>Blend Edge</span><strong>{formatPercent(modelBet.model_edge_pct)}</strong><small>Primary betting edge</small></div>
              <div><span>Raw Edge</span><strong>{formatPercent(modelBet.raw_model_edge_pct)}</strong><small>Before market blend</small></div>
              <div><span>Actual Hits</span><strong>{modelBet.actual_hits ?? 'Unknown'}</strong><small>Result after settlement</small></div>
              <div><span>Data Status</span><strong>{formatDetailValue(modelBet.data_quality_flag)}</strong><small>Completeness of matchup inputs</small></div>
            </div>
          </div>
        ) : (
          <div className="drawer-section">
            <h3>Model Details</h3>
            <p>This saved bet does not have model details attached in the current bet log.</p>
          </div>
        )}

        <div className="drawer-section">
          <h3>Line Movement</h3>
          <div className="drawer-list">
            <div><span>Status</span><strong>{modelBet.clv_status ?? 'No current odds match'}</strong><small>Latest available price check</small></div>
            <div><span>Taken Odds</span><strong>{formatOdds(Number(bet.american_odds))}</strong><small>Your logged price</small></div>
            <div><span>Latest Odds</span><strong>{formatOdds(modelBet.latest_american_odds)}</strong><small>Most recent matched price</small></div>
            <div><span>Opening Implied</span><strong>{formatPercent(modelBet.opening_implied_probability_pct)}</strong><small>Market open probability</small></div>
            <div><span>Latest Implied</span><strong>{formatPercent(modelBet.latest_implied_probability_pct)}</strong><small>Current market probability</small></div>
            <div><span>Movement</span><strong>{formatPercent(modelBet.clv_implied_probability_pct)}</strong><small>Closing-line value proxy</small></div>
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
