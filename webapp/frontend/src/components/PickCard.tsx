import PlayerHeadshot from './PlayerHeadshot'
import TeamBadge from './TeamBadge'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import { getPickConfidence } from '../lib/pickConfidence'
import type { PickRow } from '../types/dashboard'

function strategyLabel(value?: string | null) {
  if (!value) return null
  return value
    .split(/[_\s-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ')
}

export default function PickCard({
  pick,
  onOpenDetails,
}: {
  pick: PickRow
  onOpenDetails?: (pick: PickRow) => void
}) {
  const confidence = getPickConfidence(pick)

  return (
    <article className="pick-card">
      <div className="pick-card-header">
        <div className="pick-card-player">
          <PlayerHeadshot playerId={pick.batter_id} name={pick.batter_name} size="lg" />
          <div>
            <h3>{pick.batter_name ?? 'Unknown batter'}</h3>
            <p>
              <span className="team-matchup-inline">
                <TeamBadge team={pick.team} />
                <span>vs</span>
                <TeamBadge team={pick.opponent} />
                {pick.batting_order ? <span>Batting {pick.batting_order}</span> : null}
              </span>
            </p>
          </div>
        </div>
        <span className="pill pill-amber">
          {pick.sportsbook ?? 'Book'} {formatOdds(pick.american_odds)}
        </span>
      </div>

      {pick.opposing_starting_pitcher_name ? (
        <p className="muted">Opposing starter: {pick.opposing_starting_pitcher_name}</p>
      ) : null}

      <div className="pill-row">
        <span className={`pill ${confidence.className}`}>{confidence.label}</span>
        {pick.strategy_mode ? <span className="pill">{strategyLabel(pick.strategy_mode)} strategy</span> : null}
        {pick.portfolio_warning ? <span className="pill pill-amber">{pick.portfolio_warning}</span> : null}
        <span className="pill pill-green">Blend Edge {formatPercent(pick.model_edge_pct)}</span>
        <span className="pill">Blended Prob {formatPercent(pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct)}</span>
        <span className="pill">Model {formatPercent(pick.calibrated_hit_probability_pct)}</span>
        <span className="pill">Implied {formatPercent(pick.sportsbook_implied_probability_pct)}</span>
        <span className="pill pill-blue">
          Stake {pick.suggested_units?.toFixed(2) ?? '0.00'}u · {formatCurrency(pick.suggested_stake_dollars)}
        </span>
      </div>
      {onOpenDetails ? (
        <button className="secondary-button compact-button pick-detail-button" onClick={() => onOpenDetails(pick)}>
          Details
        </button>
      ) : null}
    </article>
  )
}
