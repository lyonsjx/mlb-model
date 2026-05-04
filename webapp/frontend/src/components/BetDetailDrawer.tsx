import { useEffect, useMemo, useState } from 'react'
import { CheckCircle2, Clock3, X } from 'lucide-react'
import PlayerHeadshot from './PlayerHeadshot'
import TeamBadge from './TeamBadge'
import { apiFetch } from '../lib/api'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import type { BatterGameStoryPayload, BatterGameStorySprayPoint, BetLogRow, PerformanceBetDetail } from '../types/dashboard'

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
    complete_matchup: 'Complete matchup',
  }
  if (knownLabels[text]) return knownLabels[text]
  return text
    .replace(/_/g, ' ')
    .replace(/\band\b/gi, '&')
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function resultBadgeClass(result?: string | null) {
  if (result === 'Win') return 'status-badge ok'
  if (result === 'Loss') return 'status-badge danger'
  return 'status-badge warn'
}

function sourceLabel(bet: BetLogRow | PerformanceBetDetail) {
  if (bet.strategy_mode) return strategyLabel(bet.strategy_mode)
  if (bet.notes?.toLowerCase().includes('watchlist')) return 'Watchlist'
  return bet.notes?.trim() ? 'Logged bet' : 'Manual'
}

function queryValue(value?: string | number | null) {
  return value === null || value === undefined ? '' : String(value)
}

function hasMetricValue(value?: number | null) {
  return value !== null && value !== undefined && !Number.isNaN(Number(value))
}

function signedPercent(value?: number | null) {
  if (!hasMetricValue(value)) return 'N/A'
  const numericValue = Number(value)
  return `${numericValue > 0 ? '+' : ''}${numericValue.toFixed(1)}%`
}

function formatStat(value?: number | null, suffix = '', decimals = 1) {
  if (!hasMetricValue(value)) return 'N/A'
  return `${Number(value).toFixed(decimals)}${suffix}`
}

function sprayPosition(point: BatterGameStorySprayPoint) {
  const x = Math.min(284, Math.max(36, 160 + ((Number(point.hc_x) || 125) - 125) * 1.05))
  const y = Math.min(224, Math.max(26, 226 - (205 - (Number(point.hc_y) || 205)) * 1.2))
  return { x, y }
}

function SprayChart({ points }: { points: BatterGameStorySprayPoint[] }) {
  return (
    <div className="spray-chart-card" aria-label="Batted ball spray chart">
      <div className="spray-chart-heading">
        <span>Spray Chart</span>
        <strong>{points.length} batted ball{points.length === 1 ? '' : 's'}</strong>
      </div>
      <svg className="spray-chart" viewBox="0 0 320 250" role="img">
        <path d="M160 226 L30 54 Q160 7 290 54 Z" className="spray-outfield" />
        <path d="M160 226 L98 164 L160 103 L222 164 Z" className="spray-infield" />
        <path d="M160 226 L30 54 M160 226 L290 54" className="spray-foul-lines" />
        <path d="M160 226 L98 164 M160 226 L222 164 M98 164 L160 103 M222 164 L160 103" className="spray-lines" />
        <path d="M72 74 Q160 38 248 74" className="spray-grass-arc" />
        <path d="M102 116 Q160 92 218 116" className="spray-grass-arc inner" />
        <circle cx="160" cy="226" r="5" className="spray-base home" />
        <circle cx="98" cy="164" r="4" className="spray-base" />
        <circle cx="160" cy="103" r="4" className="spray-base" />
        <circle cx="222" cy="164" r="4" className="spray-base" />
        {points.length ? (
          points.map((point) => {
            const { x, y } = sprayPosition(point)
            return (
              <g key={`${point.index}-${point.hc_x}-${point.hc_y}`}>
                <circle cx={x} cy={y} r={point.is_hit ? 8 : 6} className={point.is_hit ? 'spray-point hit' : 'spray-point out'} />
                <text x={x} y={y + 3.5} textAnchor="middle" className="spray-point-label">
                  {point.index}
                </text>
              </g>
            )
          })
        ) : (
          <text x="160" y="126" textAnchor="middle" className="spray-empty">
            No batted-ball location
          </text>
        )}
      </svg>
      <div className="spray-chart-legend">
        <span><i className="legend-dot hit" /> Hit</span>
        <span><i className="legend-dot out" /> Out</span>
      </div>
    </div>
  )
}

export default function BetDetailDrawer({
  bet,
  onClose,
}: {
  bet: (BetLogRow | PerformanceBetDetail) | null
  onClose: () => void
}) {
  const [story, setStory] = useState<BatterGameStoryPayload | null>(null)
  const [isStoryLoading, setIsStoryLoading] = useState(false)

  useEffect(() => {
    if (!bet?.game_date || !bet?.batter_id) {
      setStory(null)
      setIsStoryLoading(false)
      return
    }

    const controller = new AbortController()
    const params = new URLSearchParams({
      game_date: queryValue(bet.game_date),
      batter_id: queryValue(bet.batter_id),
      game_pk: queryValue(bet.game_pk),
      team: queryValue(bet.team),
      opponent: queryValue(bet.opponent),
      sportsbook: queryValue(bet.sportsbook),
      result: queryValue(bet.result),
    })

    setIsStoryLoading(true)
    apiFetch(`/api/batter-game-story?${params.toString()}`, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error('Game story unavailable')
        setStory(await response.json())
      })
      .catch((error) => {
        if (error.name !== 'AbortError') {
          setStory({
            available: false,
            status: 'unavailable',
            headline: 'Statcast unavailable',
            summary: 'The game story could not be loaded yet.',
            plate_appearances: [],
            spray_points: [],
            totals: { plate_appearances: 0, at_bats: 0, hits: 0, total_bases: 0 },
          })
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setIsStoryLoading(false)
      })

    return () => controller.abort()
  }, [bet])

  const modelBet = bet as Partial<PerformanceBetDetail> | null
  const enrichedModel = story?.model_context ?? modelBet
  const blendedProbability = enrichedModel?.blended_hit_probability_pct ?? enrichedModel?.calibrated_hit_probability_pct
  const modelProbability = enrichedModel?.calibrated_hit_probability_pct
  const marketProbability = enrichedModel?.sportsbook_implied_probability_pct
  const modelEdge = enrichedModel?.model_edge_pct
  const hasUsefulModelMetrics =
    hasMetricValue(blendedProbability) ||
    hasMetricValue(modelProbability) ||
    hasMetricValue(marketProbability) ||
    hasMetricValue(modelEdge)
  const storyText = useMemo(() => {
    if (isStoryLoading) return 'Loading Statcast plate appearances...'
    if (story?.summary) return story.summary
    return bet?.status === 'Settled'
      ? 'Settled bet. Statcast plate appearances are not attached yet.'
      : 'Pregame or open bet. Plate appearances will appear after first pitch.'
  }, [bet?.status, isStoryLoading, story?.summary])

  if (!bet) return null

  const hasModelAudit =
    hasUsefulModelMetrics ||
    modelBet?.actual_hits !== undefined ||
    story?.model_context?.actual_hits !== undefined

  return (
    <div className="drawer-backdrop" role="presentation" onClick={onClose}>
      <aside className="detail-drawer bet-story-drawer" role="dialog" aria-modal="true" aria-label="Bet details" onClick={(event) => event.stopPropagation()}>
        <div className="bet-story-header">
          <div className="bet-story-player">
            <PlayerHeadshot playerId={bet.batter_id} name={bet.batter_name} size="lg" />
            <div>
              <span className={resultBadgeClass(bet.result)}>{bet.result || bet.status}</span>
              <h2>{bet.batter_name || 'Saved bet'}</h2>
              <p>
                <TeamBadge team={bet.team} /> <span>vs</span> <TeamBadge team={bet.opponent} />
              </p>
            </div>
          </div>
          <button className="icon-button secondary-button" onClick={onClose} aria-label="Close bet details">
            <X size={18} />
          </button>
        </div>

        <section className="game-story-card">
          <div className="game-story-title">
            <div>
              <span>{story?.headline || 'Game Story'}</span>
              <h3>{story?.available ? `${story.totals.hits}-for-${story.totals.at_bats}` : bet.status === 'Settled' ? 'Result attached' : 'Waiting for game'}</h3>
            </div>
            <div className="story-result-orb">
              {story?.available ? <CheckCircle2 size={18} /> : <Clock3 size={18} />}
            </div>
          </div>
          <p>{storyText}</p>
          <div className="game-story-chips">
            <span>{bet.sportsbook || 'Book unknown'}</span>
            <span>{formatOdds(Number(bet.american_odds))}</span>
            <span>{Number(bet.stake_units || 0).toFixed(2)} units</span>
            <span>{formatCurrency(Number(bet.profit_loss_dollars || 0))}</span>
          </div>
          {story?.ambiguous_game ? (
            <small className="drawer-note">Multiple games matched this batter/date. New bets will use game ID when available.</small>
          ) : null}
        </section>

        {hasUsefulModelMetrics ? (
          <div className="bet-story-scoreboard">
            <div><span>Blend</span><strong>{formatPercent(blendedProbability)}</strong></div>
            <div><span>Model</span><strong>{formatPercent(modelProbability)}</strong></div>
            <div><span>Market</span><strong>{formatPercent(marketProbability)}</strong></div>
            <div><span>Edge</span><strong>{signedPercent(modelEdge)}</strong></div>
          </div>
        ) : (
          <div className="bet-story-scoreboard wager-scoreboard">
            <div><span>Odds</span><strong>{formatOdds(Number(bet.american_odds))}</strong></div>
            <div><span>Stake</span><strong>{formatCurrency(Number(bet.stake_dollars))}</strong></div>
            <div><span>Units</span><strong>{Number(bet.stake_units || 0).toFixed(2)}</strong></div>
            <div><span>P/L</span><strong>{formatCurrency(Number(bet.profit_loss_dollars || 0))}</strong></div>
          </div>
        )}

        <section className="drawer-section plate-appearance-section">
          <div className="section-title-row">
            <h3>Plate Appearances</h3>
            <span>{story?.totals.plate_appearances ?? 0} PA</span>
          </div>
          <div className="pa-timeline">
            {story?.plate_appearances.length ? (
              story.plate_appearances.map((pa) => (
                <div className={pa.is_hit ? 'pa-timeline-item hit' : 'pa-timeline-item'} key={`${pa.index}-${pa.at_bat_number}`}>
                  <span>{pa.inning_label}</span>
                  <strong>{pa.abbreviation}</strong>
                </div>
              ))
            ) : (
              <div className="pa-empty-state">No plate appearances recorded yet.</div>
            )}
          </div>

          <SprayChart points={story?.spray_points ?? []} />

          <div className="at-bat-log">
            {story?.plate_appearances.length ? (
              story.plate_appearances.map((pa) => (
                <div className={pa.is_hit ? 'at-bat-row hit' : 'at-bat-row'} key={`${pa.index}-${pa.event}`}>
                  <div>
                    <span>PA {pa.index} · {pa.inning_label}</span>
                    <strong>{pa.result}</strong>
                  </div>
                  <div>
                    <span>Exit Velo</span>
                    <strong>{formatStat(pa.launch_speed, ' mph', 1)}</strong>
                  </div>
                  <div>
                    <span>Launch Angle</span>
                    <strong>{formatStat(pa.launch_angle, '°', 0)}</strong>
                  </div>
                  <div>
                    <span>Distance</span>
                    <strong>{hasMetricValue(pa.hit_distance) ? `${Math.round(Number(pa.hit_distance))} ft` : 'N/A'}</strong>
                  </div>
                </div>
              ))
            ) : null}
          </div>
        </section>

        <section className="drawer-section">
          <div className="section-title-row">
            <h3>Bet Context</h3>
            <span>{sourceLabel(bet)}</span>
          </div>
          <div className="drawer-list compact-context-list">
            <div><span>Stake</span><strong>{formatCurrency(Number(bet.stake_dollars))}</strong><small>Amount risked</small></div>
            <div><span>Market</span><strong>{bet.market || 'over_hits'} {Number(bet.line ?? 0.5)}</strong><small>Tracked prop</small></div>
            <div><span>Game Date</span><strong>{bet.game_date || 'Unknown'}</strong><small>{bet.game_pk ? `Game ID ${bet.game_pk}` : 'Matched by date'}</small></div>
            <div><span>Data Status</span><strong>{formatDetailValue(enrichedModel?.data_quality_flag)}</strong><small>Model input completeness</small></div>
          </div>
        </section>

        {hasModelAudit || modelBet?.clv_status ? (
          <section className="drawer-section model-context-panel">
            <div className="section-title-row">
              <h3>Model and Market Context</h3>
              <span>{modelBet?.clv_status ?? 'Latest price check'}</span>
            </div>
            <div className="drawer-list compact-context-list">
              <div><span>Raw Edge</span><strong>{signedPercent(enrichedModel?.raw_model_edge_pct)}</strong><small>Before market blend</small></div>
              <div><span>Actual Hits</span><strong>{enrichedModel?.actual_hits ?? story?.totals.hits ?? 'Unknown'}</strong><small>Settlement source</small></div>
              <div><span>Taken Odds</span><strong>{formatOdds(Number(bet.american_odds))}</strong><small>Your logged price</small></div>
              <div><span>Latest Odds</span><strong>{formatOdds(modelBet?.latest_american_odds)}</strong><small>Most recent matched price</small></div>
            </div>
          </section>
        ) : null}

        {bet.notes ? (
          <section className="drawer-section">
            <h3>Notes</h3>
            <p>{bet.notes}</p>
          </section>
        ) : null}
      </aside>
    </div>
  )
}
