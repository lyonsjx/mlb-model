import { X } from 'lucide-react'
import PlayerHeadshot from './PlayerHeadshot'
import TeamBadge from './TeamBadge'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import { getPickConfidence } from '../lib/pickConfidence'
import type { PickRow } from '../types/dashboard'

export default function PickDetailDrawer({
  pick,
  onClose,
}: {
  pick: PickRow | null
  onClose: () => void
}) {
  if (!pick) {
    return null
  }

  const confidence = getPickConfidence(pick)

  return (
    <div className="drawer-backdrop" role="presentation" onClick={onClose}>
      <aside className="detail-drawer" role="dialog" aria-modal="true" aria-label="Pick details" onClick={(event) => event.stopPropagation()}>
        <div className="drawer-header">
          <div className="drawer-player">
            <PlayerHeadshot playerId={pick.batter_id} name={pick.batter_name} size="lg" />
            <div>
              <span className={`pill ${confidence.className}`}>{confidence.label}</span>
              <h2>{pick.batter_name ?? 'Unknown batter'}</h2>
              <p className="team-matchup-inline">
                <TeamBadge team={pick.team} />
                <span>vs</span>
                <TeamBadge team={pick.opponent} />
              </p>
            </div>
          </div>
          <button className="icon-button secondary-button" onClick={onClose} aria-label="Close pick details">
            <X size={18} />
          </button>
        </div>

        <div className="drawer-stat-grid">
          <div>
            <span>Blended</span>
            <strong>{formatPercent(pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct)}</strong>
          </div>
          <div>
            <span>Model</span>
            <strong>{formatPercent(pick.calibrated_hit_probability_pct)}</strong>
          </div>
          <div>
            <span>Implied</span>
            <strong>{formatPercent(pick.sportsbook_implied_probability_pct)}</strong>
          </div>
          <div>
            <span>Blend Edge</span>
            <strong>{formatPercent(pick.model_edge_pct)}</strong>
          </div>
          <div>
            <span>Raw Edge</span>
            <strong>{formatPercent(pick.raw_model_edge_pct)}</strong>
          </div>
          <div>
            <span>Odds</span>
            <strong>{formatOdds(pick.american_odds)}</strong>
          </div>
        </div>

        <div className="drawer-section">
          <h3>Recommendation</h3>
          {pick.recommendation_tier === 'Watchlist' ? (
            <span className="status-badge warn">Watchlist: {pick.watchlist_reason ?? 'Manual review'}</span>
          ) : null}
          <p>{confidence.description}</p>
          <div className="mini-metric-row">
            <span>{pick.sportsbook ?? 'Sportsbook unavailable'}</span>
            <span>{pick.suggested_units?.toFixed(2) ?? '0.00'} units</span>
            <span>{formatCurrency(pick.suggested_stake_dollars)}</span>
          </div>
        </div>

        <div className="drawer-section">
          <h3>Context</h3>
          <div className="drawer-list">
            <div><span>Batting order</span><strong>{pick.batting_order ?? 'N/A'}</strong></div>
            <div><span>Opposing SP</span><strong>{pick.opposing_starting_pitcher_name ?? 'N/A'}</strong></div>
            <div><span>Data quality</span><strong>{pick.data_quality_flag ?? 'N/A'}</strong></div>
            {pick.watchlist_reason ? <div><span>Review reason</span><strong>{pick.watchlist_reason}</strong></div> : null}
            <div><span>Books found</span><strong>{pick.available_books_count ?? 'N/A'}</strong></div>
          </div>
        </div>

        {pick.other_books ? (
          <div className="drawer-section">
            <h3>Other Prices</h3>
            <p>{pick.other_books}</p>
          </div>
        ) : null}
      </aside>
    </div>
  )
}
