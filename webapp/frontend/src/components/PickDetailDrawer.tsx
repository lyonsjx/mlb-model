import { X } from 'lucide-react'
import PlayerHeadshot from './PlayerHeadshot'
import TeamBadge from './TeamBadge'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import { getPickConfidence } from '../lib/pickConfidence'
import type { PickRow } from '../types/dashboard'

function formatContextValue(value?: string | number | null) {
  if (value === null || value === undefined || value === '') return 'Unknown'
  return String(value)
    .replace(/_/g, ' ')
    .replace(/\band\b/gi, '&')
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
}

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
  const isWatchlist = pick.recommendation_tier === 'Watchlist'

  return (
    <div className="drawer-backdrop" role="presentation" onClick={onClose}>
      <aside className="detail-drawer" role="dialog" aria-modal="true" aria-label="Pick details" onClick={(event) => event.stopPropagation()}>
        <div className="drawer-header drawer-hero">
          <div className="drawer-player">
            <PlayerHeadshot playerId={pick.batter_id} name={pick.batter_name} size="lg" />
            <div className="drawer-title-block">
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
            <span>Blended Prob</span>
            <strong>{formatPercent(pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct)}</strong>
          </div>
          <div>
            <span>Model Prob</span>
            <strong>{formatPercent(pick.calibrated_hit_probability_pct)}</strong>
          </div>
          <div>
            <span>Book Implied</span>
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

        <div className="drawer-section drawer-summary-card">
          <h3>Pick Summary</h3>
          {isWatchlist ? (
            <span className="status-badge warn">Watchlist · {formatContextValue(pick.watchlist_reason ?? 'Manual review')}</span>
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
            <div><span>Batting order</span><strong>{pick.batting_order ?? 'Unknown'}</strong></div>
            <div><span>Opposing starter</span><strong>{pick.opposing_starting_pitcher_name ?? 'Unknown'}</strong></div>
            <div><span>Data status</span><strong>{formatContextValue(pick.data_quality_flag)}</strong></div>
            {pick.watchlist_reason ? <div><span>Review reason</span><strong>{formatContextValue(pick.watchlist_reason)}</strong></div> : null}
            <div><span>Books found</span><strong>{pick.available_books_count ?? 'Unknown'}</strong></div>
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
