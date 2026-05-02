import PlayerHeadshot from './PlayerHeadshot'
import TeamBadge from './TeamBadge'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import type { PickRow } from '../types/dashboard'

export default function PickCard({ pick }: { pick: PickRow }) {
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
                {pick.batting_order ? <span>· Batting order {pick.batting_order}</span> : null}
              </span>
            </p>
          </div>
        </div>
        <span className="pill pill-amber">
          {pick.sportsbook ?? 'Book'} {formatOdds(pick.american_odds)}
        </span>
      </div>

      {pick.opposing_starting_pitcher_name ? (
        <p className="muted">Opposing SP: {pick.opposing_starting_pitcher_name}</p>
      ) : null}

      <div className="pill-row">
        <span className="pill pill-green">Edge {formatPercent(pick.model_edge_pct)}</span>
        <span className="pill">Model {formatPercent(pick.calibrated_hit_probability_pct)}</span>
        <span className="pill">Implied {formatPercent(pick.sportsbook_implied_probability_pct)}</span>
        <span className="pill pill-blue">
          Stake {pick.suggested_units?.toFixed(2) ?? '0.00'}u · {formatCurrency(pick.suggested_stake_dollars)}
        </span>
      </div>
    </article>
  )
}
