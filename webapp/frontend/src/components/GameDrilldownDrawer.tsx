import { useEffect } from 'react'
import { X } from 'lucide-react'
import PlayerIdentity from './PlayerIdentity'
import TeamBadge from './TeamBadge'
import { formatOdds, formatPercent, formatTime } from '../lib/formatters'
import type { GameSummaryRow } from '../types/dashboard'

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

export default function GameDrilldownDrawer({
  game,
  onClose,
}: {
  game: GameSummaryRow | null
  onClose: () => void
}) {
  useEffect(() => {
    if (!game) return undefined

    const previouslyFocused = document.activeElement instanceof HTMLElement ? document.activeElement : null
    const previousBodyOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose()
      }
    }

    window.addEventListener('keydown', onKeyDown)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      document.body.style.overflow = previousBodyOverflow
      previouslyFocused?.focus()
    }
  }, [game, onClose])

  if (!game) {
    return null
  }

  return (
    <div className="drawer-backdrop" role="presentation" onClick={onClose}>
      <aside className="detail-drawer wide-drawer" role="dialog" aria-modal="true" aria-labelledby="game-detail-title" onClick={(event) => event.stopPropagation()}>
        <div className="drawer-header">
          <div>
            <h2 id="game-detail-title">{renderMatchup(game.matchup)}</h2>
            <p className="muted">First pitch {formatTime(game.first_pitch_time_utc)}</p>
          </div>
          <button autoFocus className="icon-button secondary-button" onClick={onClose} aria-label="Close game details" type="button">
            <X size={18} />
          </button>
        </div>

        <div className="drawer-stat-grid">
          <div><span>Picks</span><strong>{game.recommended_picks}</strong></div>
          <div><span>Qualified Bets</span><strong>{game.recommendation_candidate_rows ?? 0}</strong></div>
          <div><span>Watchlist</span><strong>{game.watchlist_rows ?? 0}</strong></div>
          <div><span>Positive Edges</span><strong>{game.edge_rows}</strong></div>
          <div><span>Max Edge</span><strong>{formatPercent(game.max_edge_pct)}</strong></div>
        </div>

        <div className="drawer-section">
          <h3>Pick Notes</h3>
          <p>
            {game.recommendation_block_reason ??
              (game.watchlist_rows
                ? 'This game has watchlist candidates that need review, plus at least one recommendation.'
                : 'This game has at least one recommended pick.')}
          </p>
        </div>

        <div className="drawer-section">
          <h3>Top Positive Edges</h3>
          {game.top_edge_rows?.length ? (
            <div className="table-card compact-table-card">
              <table>
                <thead>
                  <tr>
                    <th>Batter</th>
                    <th>Book</th>
                    <th>Odds</th>
                    <th>Blended</th>
                    <th>Implied</th>
                    <th>Blend Edge</th>
                    <th>Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {game.top_edge_rows.map((row, index) => (
                    <tr key={`${row.batter_name}-${row.sportsbook}-${index}`}>
                      <td data-label="Batter"><PlayerIdentity playerId={row.batter_id} name={row.batter_name} /></td>
                      <td data-label="Book">{row.sportsbook ?? 'Unknown book'}</td>
                      <td data-label="Odds">{formatOdds(row.american_odds)}</td>
                      <td data-label="Blended">{formatPercent(row.blended_hit_probability_pct ?? row.calibrated_hit_probability_pct)}</td>
                      <td data-label="Implied">{formatPercent(row.sportsbook_implied_probability_pct)}</td>
                      <td data-label="Blend Edge">{formatPercent(row.model_edge_pct)}</td>
                      <td data-label="Reason">{row.block_reason ?? 'No note'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="muted">No positive-edge bets are available for this game.</p>
          )}
        </div>
      </aside>
    </div>
  )
}
