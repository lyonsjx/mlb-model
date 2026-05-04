import { useEffect, useMemo, useState } from 'react'
import { ChevronUp, Info, UserRound, X } from 'lucide-react'
import PlayerHeadshot from './PlayerHeadshot'
import TeamBadge from './TeamBadge'
import { apiFetch } from '../lib/api'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import type { BatterGameStoryPayload, BatterGameStorySprayPoint, BetLogRow, PerformanceBetDetail } from '../types/dashboard'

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

function ordinalInning(value?: string | number | null) {
  const inning = Number(value)
  if (!Number.isFinite(inning) || inning <= 0) return 'Inning'
  const suffix = inning % 10 === 1 && inning % 100 !== 11
    ? 'st'
    : inning % 10 === 2 && inning % 100 !== 12
      ? 'nd'
      : inning % 10 === 3 && inning % 100 !== 13
        ? 'rd'
        : 'th'
  return `${inning}${suffix} Inning`
}

function compactInning(value?: string | number | null) {
  const inning = Number(value)
  if (!Number.isFinite(inning) || inning <= 0) return 'Inning'
  return ordinalInning(inning).replace(' Inning', '')
}

const FIELD_HOME = { x: 230, y: 322 }
const FIELD_FIRST = { x: 302, y: 250 }
const FIELD_SECOND = { x: 230, y: 178 }
const FIELD_THIRD = { x: 158, y: 250 }
const FIELD_MOUND = { x: 230, y: 254 }

function toDimension(value?: string | number | null, fallback = 0) {
  const numericValue = Number(value)
  return Number.isFinite(numericValue) && numericValue > 0 ? numericValue : fallback
}

function getParkDimensions(story: BatterGameStoryPayload | null) {
  const dimensions = story?.ballpark?.dimensions
  return {
    leftLine: toDimension(dimensions?.left_line_ft, 330),
    leftCenter: toDimension(dimensions?.left_center_ft, 375),
    center: toDimension(dimensions?.center_ft, 400),
    rightCenter: toDimension(dimensions?.right_center_ft, 375),
    rightLine: toDimension(dimensions?.right_line_ft, 330),
  }
}

function fencePoint(angleDegrees: number, distance: number, scale: number) {
  const angle = (angleDegrees * Math.PI) / 180
  return {
    x: FIELD_HOME.x + Math.sin(angle) * distance * scale,
    y: FIELD_HOME.y - Math.cos(angle) * distance * scale,
  }
}

function formatPoint(point: { x: number; y: number }) {
  return `${point.x.toFixed(1)} ${point.y.toFixed(1)}`
}

function buildFenceGeometry(story: BatterGameStoryPayload | null) {
  const dimensions = getParkDimensions(story)
  const maxDistance = Math.max(dimensions.leftLine, dimensions.leftCenter, dimensions.center, dimensions.rightCenter, dimensions.rightLine)
  const scale = 286 / maxDistance
  const outer = {
    left: fencePoint(-43, dimensions.leftLine, scale),
    leftCenter: fencePoint(-23, dimensions.leftCenter, scale),
    center: fencePoint(0, dimensions.center, scale),
    rightCenter: fencePoint(23, dimensions.rightCenter, scale),
    right: fencePoint(43, dimensions.rightLine, scale),
  }
  const inner = {
    left: fencePoint(-43, Math.max(0, dimensions.leftLine - 20), scale),
    leftCenter: fencePoint(-23, Math.max(0, dimensions.leftCenter - 20), scale),
    center: fencePoint(0, Math.max(0, dimensions.center - 20), scale),
    rightCenter: fencePoint(23, Math.max(0, dimensions.rightCenter - 20), scale),
    right: fencePoint(43, Math.max(0, dimensions.rightLine - 20), scale),
  }
  const grassInner = {
    left: fencePoint(-34, Math.max(0, dimensions.leftLine - 82), scale),
    center: fencePoint(0, Math.max(0, dimensions.center - 90), scale),
    right: fencePoint(34, Math.max(0, dimensions.rightLine - 82), scale),
  }
  const infieldGrass = {
    left: fencePoint(-30, Math.max(0, dimensions.leftCenter - 132), scale),
    center: fencePoint(0, Math.max(0, dimensions.center - 150), scale),
    right: fencePoint(30, Math.max(0, dimensions.rightCenter - 132), scale),
  }

  const fenceCurve = `M ${formatPoint(outer.left)} C ${formatPoint(outer.leftCenter)}, ${formatPoint(outer.center)}, ${formatPoint(outer.center)} C ${formatPoint(outer.center)}, ${formatPoint(outer.rightCenter)}, ${formatPoint(outer.right)}`
  const innerFenceCurve = `M ${formatPoint(inner.right)} C ${formatPoint(inner.rightCenter)}, ${formatPoint(inner.center)}, ${formatPoint(inner.center)} C ${formatPoint(inner.center)}, ${formatPoint(inner.leftCenter)}, ${formatPoint(inner.left)}`

  return {
    dimensions,
    outer,
    outfieldPath: `M ${formatPoint(FIELD_HOME)} L ${formatPoint(outer.left)} C ${formatPoint(outer.leftCenter)}, ${formatPoint(outer.center)}, ${formatPoint(outer.center)} C ${formatPoint(outer.center)}, ${formatPoint(outer.rightCenter)}, ${formatPoint(outer.right)} L ${formatPoint(FIELD_HOME)} Z`,
    warningTrackPath: `${fenceCurve} L ${formatPoint(inner.right)} ${innerFenceCurve} Z`,
    fenceCurve,
    grassArcPath: `M ${formatPoint(grassInner.left)} Q ${formatPoint(grassInner.center)} ${formatPoint(grassInner.right)}`,
    infieldGrassArcPath: `M ${formatPoint(infieldGrass.left)} Q ${formatPoint(infieldGrass.center)} ${formatPoint(infieldGrass.right)}`,
  }
}

function sprayPosition(point: BatterGameStorySprayPoint) {
  const x = Math.min(410, Math.max(50, FIELD_HOME.x + ((Number(point.hc_x) || 125) - 125) * 1.34))
  const y = Math.min(318, Math.max(38, FIELD_HOME.y - (205 - (Number(point.hc_y) || 205)) * 1.42))
  return { x, y }
}

function average(values: Array<number | null | undefined>) {
  const cleanValues = values.filter((value) => hasMetricValue(value)).map(Number)
  if (!cleanValues.length) return null
  return cleanValues.reduce((sum, value) => sum + value, 0) / cleanValues.length
}

function SprayChart({
  story,
}: {
  story: BatterGameStoryPayload | null
}) {
  const points = story?.spray_points ?? []
  const plateAppearances = story?.plate_appearances ?? []
  const battedBalls = plateAppearances.filter((pa) => hasMetricValue(pa.launch_speed) || hasMetricValue(pa.launch_angle))
  const hitCount = story?.totals.hits ?? 0
  const outCount = plateAppearances.filter((pa) => pa.is_at_bat && !pa.is_hit).length
  const otherCount = Math.max(0, plateAppearances.length - hitCount - outCount)
  const avgExitVelocity = average(battedBalls.map((pa) => pa.launch_speed))
  const avgLaunchAngle = average(battedBalls.map((pa) => pa.launch_angle))
  const hardHitCount = battedBalls.filter((pa) => Number(pa.launch_speed) >= 95).length
  const hardHitRate = battedBalls.length ? (hardHitCount / battedBalls.length) * 100 : null
  const field = buildFenceGeometry(story)
  const venueName = story?.ballpark?.venue_name

  return (
    <div className="spray-analysis-card" aria-label="Batted ball spray chart">
      <div className="spray-field-panel">
        <svg className="spray-chart" viewBox="0 0 460 360" role="img">
          <path d={field.outfieldPath} className="spray-outfield" />
          <path d={field.warningTrackPath} className="spray-warning-track" />
          <path d={field.fenceCurve} className="spray-fence-line" />
          <path d={`M ${formatPoint(FIELD_HOME)} L ${formatPoint(field.outer.left)} M ${formatPoint(FIELD_HOME)} L ${formatPoint(field.outer.right)}`} className="spray-foul-lines" />
          <path d={field.grassArcPath} className="spray-grass-arc" />
          <path d={field.infieldGrassArcPath} className="spray-grass-arc inner" />
          <path
            d={`M ${FIELD_HOME.x} ${FIELD_HOME.y + 2} L ${FIELD_THIRD.x - 34} ${FIELD_THIRD.y - 5} Q ${FIELD_SECOND.x} ${FIELD_SECOND.y - 40} ${FIELD_FIRST.x + 34} ${FIELD_FIRST.y - 5} L ${FIELD_HOME.x} ${FIELD_HOME.y + 2} Z`}
            className="spray-infield-dirt"
          />
          <path d={`M ${formatPoint(FIELD_HOME)} L ${formatPoint(FIELD_FIRST)} L ${formatPoint(FIELD_SECOND)} L ${formatPoint(FIELD_THIRD)} Z`} className="spray-base-diamond" />
          <path d={`M ${formatPoint(FIELD_HOME)} L ${formatPoint(FIELD_FIRST)} M ${formatPoint(FIELD_HOME)} L ${formatPoint(FIELD_THIRD)}`} className="spray-baselines" />
          <circle cx={FIELD_MOUND.x} cy={FIELD_MOUND.y} r="18" className="spray-mound-dirt" />
          <ellipse cx={FIELD_MOUND.x} cy={FIELD_MOUND.y} rx="11" ry="5.5" className="spray-mound" />
          <line x1={FIELD_MOUND.x - 7} y1={FIELD_MOUND.y} x2={FIELD_MOUND.x + 7} y2={FIELD_MOUND.y} className="spray-rubber" />
          <rect x={FIELD_FIRST.x - 6} y={FIELD_FIRST.y - 6} width="12" height="12" className="spray-base" transform={`rotate(45 ${FIELD_FIRST.x} ${FIELD_FIRST.y})`} />
          <rect x={FIELD_SECOND.x - 6} y={FIELD_SECOND.y - 6} width="12" height="12" className="spray-base" transform={`rotate(45 ${FIELD_SECOND.x} ${FIELD_SECOND.y})`} />
          <rect x={FIELD_THIRD.x - 6} y={FIELD_THIRD.y - 6} width="12" height="12" className="spray-base" transform={`rotate(45 ${FIELD_THIRD.x} ${FIELD_THIRD.y})`} />
          <path d={`M ${FIELD_HOME.x} ${FIELD_HOME.y + 7} L ${FIELD_HOME.x - 8} ${FIELD_HOME.y - 1} L ${FIELD_HOME.x - 8} ${FIELD_HOME.y - 10} L ${FIELD_HOME.x + 8} ${FIELD_HOME.y - 10} L ${FIELD_HOME.x + 8} ${FIELD_HOME.y - 1} Z`} className="spray-home-plate" />
          <text x={field.outer.left.x + 6} y={field.outer.left.y - 8} className="spray-dimension-label">{Math.round(field.dimensions.leftLine)}</text>
          <text x={FIELD_HOME.x} y={field.outer.center.y + 18} textAnchor="middle" className="spray-dimension-label">{Math.round(field.dimensions.center)}</text>
          <text x={field.outer.right.x - 6} y={field.outer.right.y - 8} textAnchor="end" className="spray-dimension-label">{Math.round(field.dimensions.rightLine)}</text>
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
            <text x={FIELD_HOME.x} y="170" textAnchor="middle" className="spray-empty">
              No batted-ball location
            </text>
          )}
        </svg>
        {venueName ? <div className="spray-venue-label">{venueName} dimensions</div> : null}
        <div className="spray-chart-legend">
          <span><i className="legend-dot hit" /> Hit</span>
          <span><i className="legend-dot out" /> Out</span>
          <span><i className="legend-dot other" /> Other</span>
        </div>
      </div>
      <div className="spray-stats-panel">
        <div className="spray-stats-title">
          <h4>Spray Chart</h4>
          <Info size={16} />
        </div>
        <div className="spray-outcome-stack">
          <span><strong>{hitCount}</strong> Hit {plateAppearances.length ? `(${Math.round((hitCount / plateAppearances.length) * 100)}%)` : ''}</span>
          <span><strong>{outCount}</strong> Outs {plateAppearances.length ? `(${Math.round((outCount / plateAppearances.length) * 100)}%)` : ''}</span>
          <span><strong>{otherCount}</strong> Other</span>
        </div>
        <div className="spray-stat-lines">
          <div><span>Avg Exit Velocity</span><strong>{formatStat(avgExitVelocity, ' mph', 1)}</strong></div>
          <div><span>Avg Launch Angle</span><strong>{formatStat(avgLaunchAngle, '°', 1)}</strong></div>
          <div><span>Hard Hit Rate</span><strong>{formatStat(hardHitRate, '%', 1)}</strong></div>
        </div>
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

        <section className="drawer-card game-story-card">
          <div className="game-story-title">
            <div>
              <h3>Game Story</h3>
              <p>{storyText}</p>
            </div>
          </div>
          <div className="game-story-chips">
            <span>{bet.sportsbook || 'Book unknown'}</span>
            <span>{formatOdds(Number(bet.american_odds))}</span>
            <span>{Number(bet.stake_units || 0).toFixed(2)} units</span>
            <span className={Number(bet.profit_loss_dollars || 0) >= 0 ? 'positive-chip' : 'negative-chip'}>{formatCurrency(Number(bet.profit_loss_dollars || 0))}</span>
          </div>
          {story?.ambiguous_game ? (
            <small className="drawer-note">Multiple games matched this batter/date. New bets will use game ID when available.</small>
          ) : null}
        </section>

        {hasUsefulModelMetrics ? (
          <div className="bet-story-scoreboard">
            <div><span>Model</span><strong>{formatPercent(modelProbability)}</strong><small>Hit Probability</small></div>
            <div><span>Market</span><strong>{formatPercent(marketProbability)}</strong><small>Implied Probability</small></div>
            <div><span>Edge</span><strong className={Number(modelEdge) >= 0 ? 'positive-text' : 'negative-text'}>{signedPercent(modelEdge)}</strong><small>Model vs Market</small></div>
            <div><span>Result</span><strong><span className={resultBadgeClass(bet.result)}>{bet.result || bet.status}</span></strong></div>
          </div>
        ) : (
          <div className="bet-story-scoreboard wager-scoreboard">
            <div><span>Odds</span><strong>{formatOdds(Number(bet.american_odds))}</strong><small>Taken price</small></div>
            <div><span>Stake</span><strong>{formatCurrency(Number(bet.stake_dollars))}</strong><small>Amount risked</small></div>
            <div><span>Units</span><strong>{Number(bet.stake_units || 0).toFixed(2)}</strong><small>Logged stake</small></div>
            <div><span>Result</span><strong><span className={resultBadgeClass(bet.result)}>{bet.result || bet.status}</span></strong></div>
          </div>
        )}

        <section className="drawer-card plate-appearance-section">
          <div className="section-title-row">
            <h3>Plate Appearances</h3>
            <span>{story?.available ? `${story.totals.hits}-for-${story.totals.at_bats}` : `${story?.totals.plate_appearances ?? 0} PA`}</span>
          </div>
          <div className="pa-flow-timeline">
            {story?.plate_appearances.length ? (
              story.plate_appearances.map((pa) => (
                <div className={pa.is_hit ? 'pa-flow-item hit' : 'pa-flow-item'} key={`${pa.index}-${pa.at_bat_number}`}>
                  <span>{ordinalInning(pa.inning)}</span>
                  <strong>{pa.abbreviation}</strong>
                  <small>{pa.result}</small>
                </div>
              ))
            ) : (
              <div className="pa-empty-state">No plate appearances recorded yet.</div>
            )}
          </div>

          <SprayChart story={story} />

          <h3 className="at-bat-log-title">At-Bat Log</h3>
          <div className="at-bat-log">
            {story?.plate_appearances.length ? (
              <>
                <div className="at-bat-log-header" aria-hidden="true">
                  <span>Inning</span>
                  <span />
                  <span>Result</span>
                  <span>EV</span>
                  <span>LA</span>
                </div>
                {story.plate_appearances.map((pa) => (
                  <div className={pa.is_hit ? 'at-bat-row hit' : 'at-bat-row'} key={`${pa.index}-${pa.event}`}>
                    <strong className="at-bat-inning">{compactInning(pa.inning)}</strong>
                    <span className={pa.is_hit ? 'at-bat-result-code hit' : 'at-bat-result-code'}>{pa.abbreviation}</span>
                    <div>
                      <span>{pa.description || pa.result}</span>
                      <strong>{pa.result}</strong>
                    </div>
                    <div className="at-bat-number-stat">
                      <strong>{formatStat(pa.launch_speed, ' mph', 1)}</strong>
                    </div>
                    <div className="at-bat-number-stat">
                      <strong>{formatStat(pa.launch_angle, '°', 0)}</strong>
                    </div>
                  </div>
                ))}
              </>
            ) : null}
          </div>
        </section>

        <section className="drawer-card model-context-card">
          <div className="section-title-row">
            <h3>Model Context</h3>
            <ChevronUp size={18} />
          </div>
          <div className="model-context-grid">
            <div><span><UserRound size={16} /> Batting order</span><strong>{enrichedModel?.batting_order ?? 'Unknown'}</strong></div>
            <div><span><UserRound size={16} /> Batter recent form</span><strong>{formatDetailValue(enrichedModel?.data_quality_flag) === 'Complete Matchup' ? 'Ready' : 'Limited'}</strong></div>
            <div><span><UserRound size={16} /> Opposing starter</span><strong>{enrichedModel?.opposing_starting_pitcher_name ?? 'Unknown'}</strong></div>
            <div><span><UserRound size={16} /> Pitcher matchup</span><strong>{formatDetailValue(enrichedModel?.data_quality_flag)}</strong></div>
          </div>
        </section>

        {bet.notes ? (
          <p className="drawer-footnote">{bet.notes}</p>
        ) : null}
      </aside>
    </div>
  )
}
