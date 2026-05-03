import { X } from 'lucide-react'
import PlayerHeadshot from './PlayerHeadshot'
import TeamBadge from './TeamBadge'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import { getPickConfidence } from '../lib/pickConfidence'
import type { PickRow } from '../types/dashboard'

function formatContextValue(value?: string | number | null) {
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

function lineupContext(order?: number | null) {
  if (!order) return 'Lineup spot unavailable'
  if (order <= 3) return 'Top of order'
  if (order <= 6) return 'Middle of order'
  return 'Lower order'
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
  const battingOrder = Number(pick.batting_order)
  const battingOrderValue = Number.isFinite(battingOrder) && battingOrder > 0 ? battingOrder : null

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
            <div>
              <span>Lineup Slot</span>
              <strong>{battingOrderValue ? `Batting ${battingOrderValue}` : 'Unknown'}</strong>
              <small>{lineupContext(battingOrderValue)}</small>
            </div>
            <div>
              <span>Opposing Starter</span>
              <strong>{pick.opposing_starting_pitcher_name ?? 'Unknown'}</strong>
              <small>Projected matchup input</small>
            </div>
            <div>
              <span>Data Status</span>
              <strong>{formatContextValue(pick.data_quality_flag)}</strong>
              <small>{pick.data_quality_flag === 'complete' ? 'Full matchup profile available' : 'Needs extra review before betting'}</small>
            </div>
            {pick.watchlist_reason ? (
              <div>
                <span>Review Reason</span>
                <strong>{formatContextValue(pick.watchlist_reason)}</strong>
                <small>Why this is not an automatic recommendation</small>
              </div>
            ) : null}
            <div>
              <span>Price Coverage</span>
              <strong>{pick.available_books_count ? `${pick.available_books_count} books` : 'Unknown'}</strong>
              <small>Sportsbooks found for this prop</small>
            </div>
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
