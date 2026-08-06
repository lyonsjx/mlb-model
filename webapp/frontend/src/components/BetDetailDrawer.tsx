import { type ReactNode, useEffect, useMemo, useState } from 'react'
import { ChevronUp, Info, UserRound, X } from 'lucide-react'
import PlayerHeadshot from './PlayerHeadshot'
import TeamBadge from './TeamBadge'
import { apiFetch } from '../lib/api'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import { MLB_STADIUM_PATHS } from '../data/mlbStadiumPaths'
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

function reviewToneClass(tone?: string | null) {
  if (tone === 'good') return 'good'
  if (tone === 'bad') return 'bad'
  return 'neutral'
}

function compactReviewValue(value?: string | number | boolean | null) {
  if (value === null || value === undefined || value === '') return 'Unknown'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  return String(value)
}

function formatNumberValue(value?: number | null, suffix = '', digits = 1) {
  if (!hasMetricValue(value)) return 'N/A'
  return `${Number(value).toFixed(digits)}${suffix}`
}

function ScoreboardTile({
  label,
  value,
  detail,
  tooltip,
}: {
  label: string
  value: ReactNode
  detail?: string
  tooltip: string
}) {
  return (
    <div
      className="bet-story-scoreboard-tile"
      aria-label={tooltip}
      tabIndex={0}
      title={tooltip}
    >
      <span>{label}</span>
      <strong>{value}</strong>
      {detail ? <small>{detail}</small> : null}
      <span className="metric-context-tooltip scoreboard-tooltip" role="tooltip">{tooltip}</span>
    </div>
  )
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

function isSamePlateAppearance(
  left?: string | number | null,
  right?: string | number | null,
) {
  if (left === null || left === undefined || right === null || right === undefined) return false
  return String(left) === String(right)
}

const TEAM_STADIUM_KEYS: Record<string, string> = {
  AZ: 'diamondbacks',
  ARI: 'diamondbacks',
  ATH: 'athletics',
  ATL: 'braves',
  BAL: 'orioles',
  BOS: 'red_sox',
  CHC: 'cubs',
  CWS: 'white_sox',
  CIN: 'reds',
  CLE: 'indians',
  COL: 'rockies',
  DET: 'tigers',
  HOU: 'astros',
  KC: 'royals',
  LAA: 'angels',
  LAD: 'dodgers',
  MIA: 'marlins',
  MIL: 'brewers',
  MIN: 'twins',
  NYM: 'mets',
  NYY: 'yankees',
  PHI: 'phillies',
  PIT: 'pirates',
  SD: 'padres',
  SEA: 'mariners',
  SF: 'giants',
  STL: 'cardinals',
  TB: 'rays',
  TEX: 'rangers',
  TOR: 'blue_jays',
  WSH: 'nationals',
}

const SAVANT_INFIELD_SAND_PATH =
  'M163.9,166.7l-1-1c-5-16-20-27.7-37.7-27.7s-32.7,11.7-37.7,27.7l-1,1l32.7,32.7c-0.5,0.9-0.7,1.9-0.7,3c0,3.7,3,6.7,6.7,6.7s6.7-3,6.7-6.7c0-1.1-0.3-2.1-0.7-3L163.9,166.7z M122.5,154.7c0.8,0.5,1.7,0.8,2.7,0.8s1.9-0.3,2.7-0.8l16.8,16.8c-1.6,1.6-1.6,4.1,0,5.6l2.5,2.5l-17.7,17.7c-1.2-1-2.7-1.6-4.3-1.6s-3.2,0.6-4.3,1.6l-17.7-17.7l2.5-2.5c1.6-1.5,1.6-4,0-5.6L122.5,154.7z'
const SAVANT_INFIELD_GRASS_PATH = 'M125.2,156 L144,174.8 L125.2,193.5 L106.4,174.8 Z'
const SAVANT_MOUND_PATH =
  'M122.5,174.7c-1.5,1.5-1.5,3.9,0,5.4s3.9,1.5,5.4,0c1.5-1.5,1.5-3.9,0-5.4C126.5,173.2,124,173.2,122.5,174.7z'
const SAVANT_RUBBER_PATH = 'M123.2,176.6h4v1.6h-4V176.6z'
const SAVANT_HOME_PLATE_POINTS = '126.7,201.8 125.2,203.4 123.7,201.8 123.7,200.3 126.7,200.3'
const SAVANT_BASES = [
  {
    x: 99.2,
    y: 175.1,
    transform: 'matrix(0.7073 -0.7069 0.7069 0.7073 -95.3473 122.8833)',
  },
  {
    x: 148.1,
    y: 175.2,
    transform: 'matrix(0.7073 -0.7069 0.7069 0.7073 -81.1078 157.4629)',
  },
  {
    x: 123.7,
    y: 148.6,
    transform: 'matrix(0.707 -0.7073 0.7073 0.707 -69.4796 132.5406)',
  },
]
const SPRAY_DIMENSION_LABELS = {
  leftLine: { x: 36, y: 112, anchor: 'middle' as const },
  leftCenter: { x: 61, y: 45, anchor: 'middle' as const },
  center: { x: 129, y: 31, anchor: 'middle' as const },
  rightCenter: { x: 174, y: 52, anchor: 'middle' as const },
  rightLine: { x: 213, y: 113, anchor: 'middle' as const },
}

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

function pathFromChartPoints(points: Array<[number, number]> = []) {
  if (!points.length) return ''
  return `M ${points.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join(' L ')} Z`
}

function getStadiumKey(story: BatterGameStoryPayload | null) {
  const homeTeam = String(story?.ballpark?.home_team || '').trim().toUpperCase()
  return TEAM_STADIUM_KEYS[homeTeam] || 'generic'
}

function buildSprayField(story: BatterGameStoryPayload | null) {
  const dimensions = getParkDimensions(story)
  const stadium = MLB_STADIUM_PATHS[getStadiumKey(story)] || MLB_STADIUM_PATHS.generic
  const outfieldOuter = pathFromChartPoints(stadium.outfield_outer)

  return {
    dimensions,
    outfieldOuter,
  }
}

function sprayPosition(point: BatterGameStorySprayPoint) {
  const hcX = Number(point.hc_x)
  const hcY = Number(point.hc_y)
  return {
    x: Math.min(236, Math.max(14, Number.isFinite(hcX) ? hcX : 125)),
    y: Math.min(230, Math.max(18, Number.isFinite(hcY) ? hcY : 199)),
  }
}

function average(values: Array<number | null | undefined>) {
  const cleanValues = values.filter((value) => hasMetricValue(value)).map(Number)
  if (!cleanValues.length) return null
  return cleanValues.reduce((sum, value) => sum + value, 0) / cleanValues.length
}

function SprayChart({
  story,
  activePlateAppearanceIndex,
  onActivePlateAppearanceChange,
}: {
  story: BatterGameStoryPayload | null
  activePlateAppearanceIndex?: string | number | null
  onActivePlateAppearanceChange?: (plateAppearanceIndex: string | number | null) => void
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
  const field = buildSprayField(story)
  const venueName = story?.ballpark?.venue_name
  const outfieldClipId = useMemo(
    () => `spray-field-${String(story?.game_pk || 'generic').replace(/[^a-zA-Z0-9_-]/g, '')}`,
    [story?.game_pk],
  )
  const dimensionLabels = [
    { key: 'leftLine', value: field.dimensions.leftLine },
    { key: 'leftCenter', value: field.dimensions.leftCenter },
    { key: 'center', value: field.dimensions.center },
    { key: 'rightCenter', value: field.dimensions.rightCenter },
    { key: 'rightLine', value: field.dimensions.rightLine },
  ] as const

  return (
    <div className="spray-analysis-card" aria-label="Batted ball spray chart">
      <div className="spray-field-panel">
        <svg className="spray-chart" viewBox="0 0 250 250" role="img">
          <title>Batted ball spray chart</title>
          <defs>
            <clipPath id={outfieldClipId}>
              <path d={field.outfieldOuter} />
            </clipPath>
          </defs>
          <path d={field.outfieldOuter} className="spray-outfield" />
          <g clipPath={`url(#${outfieldClipId})`}>
            <polygon points="125.2,203.2 28.1,106.1 19,106.1 116,203.2" className="spray-foul-territory" />
            <polygon points="125.2,203.2 222.3,106 231,106 134.4,203.2" className="spray-foul-territory" />
          </g>
          <path d={SAVANT_INFIELD_SAND_PATH} className="spray-infield-dirt" />
          <path d={SAVANT_INFIELD_GRASS_PATH} className="spray-infield-grass" />
          <path d="M121.8,199.6 L28.1,106.1" className="spray-foul-lines" />
          <path d="M128.6,199.6 L222.3,106" className="spray-foul-lines" />
          <path d={SAVANT_MOUND_PATH} className="spray-mound-dirt" />
          <path d={SAVANT_RUBBER_PATH} className="spray-rubber" />
          {SAVANT_BASES.map((base) => (
            <rect
              key={`${base.x}-${base.y}`}
              x={base.x}
              y={base.y}
              width="3"
              height="3"
              className="spray-base"
              transform={base.transform}
            />
          ))}
          <polygon points={SAVANT_HOME_PLATE_POINTS} className="spray-home-plate" />
          {dimensionLabels.map(({ key, value }) => {
            const label = SPRAY_DIMENSION_LABELS[key]
            return (
              <text
                key={key}
                x={label.x}
                y={label.y}
                textAnchor={label.anchor}
                className="spray-dimension-label"
              >
                {Math.round(value)}
              </text>
            )
          })}
          {points.length ? (
            points.map((point) => {
              const { x, y } = sprayPosition(point)
              const pointClassName = point.is_hit ? 'hit' : 'out'
              const isActive = isSamePlateAppearance(point.index, activePlateAppearanceIndex)
              const pointRadius = isActive ? (point.is_hit ? 5 : 4.7) : (point.is_hit ? 4.1 : 3.8)
              return (
                <g
                  key={`${point.index}-${point.hc_x}-${point.hc_y}`}
                  className={isActive ? 'spray-point-group active' : 'spray-point-group'}
                  onMouseEnter={() => onActivePlateAppearanceChange?.(point.index)}
                  onMouseLeave={() => onActivePlateAppearanceChange?.(null)}
                  onFocus={() => onActivePlateAppearanceChange?.(point.index)}
                  onBlur={() => onActivePlateAppearanceChange?.(null)}
                  onClick={() => onActivePlateAppearanceChange?.(isActive ? null : point.index)}
                  tabIndex={0}
                >
                  <circle cx={x} cy={y} r="5.5" className="spray-point-halo" />
                  <circle cx={x} cy={y} r={pointRadius} className={`spray-point ${pointClassName}`} />
                  <text x={x} y={y + 1.25} textAnchor="middle" className={`spray-point-label ${pointClassName}`}>
                    {point.index}
                  </text>
                </g>
              )
            })
          ) : (
            <text x="125" y="122" textAnchor="middle" className="spray-empty">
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
  const [activePlateAppearanceIndex, setActivePlateAppearanceIndex] = useState<string | number | null>(null)

  useEffect(() => {
    let isActive = true

    const requestGameDate = bet?.game_date || bet?.bet_date || ''
    if (!requestGameDate || !bet?.batter_id) {
      queueMicrotask(() => {
        if (!isActive) return
        setStory(null)
        setIsStoryLoading(false)
        setActivePlateAppearanceIndex(null)
      })
      return () => {
        isActive = false
      }
    }

    const controller = new AbortController()
    const params = new URLSearchParams({
      game_date: queryValue(requestGameDate),
      batter_id: queryValue(bet.batter_id),
      game_pk: queryValue(bet.game_pk),
      team: queryValue(bet.team),
      opponent: queryValue(bet.opponent),
      sportsbook: queryValue(bet.sportsbook),
      market: queryValue(bet.market),
      line: queryValue(bet.line),
      american_odds: queryValue(bet.american_odds),
      result: queryValue(bet.result),
    })

    queueMicrotask(() => {
      if (!isActive || controller.signal.aborted) return
      setStory(null)
      setIsStoryLoading(true)
      setActivePlateAppearanceIndex(null)
    })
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

    return () => {
      isActive = false
      controller.abort()
    }
  }, [bet])

  useEffect(() => {
    if (!bet) return undefined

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
  }, [bet, onClose])

  const modelBet = bet as Partial<PerformanceBetDetail> | null
  const enrichedModel = story?.model_context ?? modelBet
  const blendedProbability = enrichedModel?.blended_hit_probability_pct ?? enrichedModel?.calibrated_hit_probability_pct
  const marketProbability = enrichedModel?.sportsbook_implied_probability_pct
  const modelEdge = enrichedModel?.model_edge_pct
  const hasModelSnapshot = Boolean(
    enrichedModel && [
      enrichedModel.calibrated_hit_probability_pct,
      enrichedModel.blended_hit_probability_pct,
      enrichedModel.sportsbook_implied_probability_pct,
      enrichedModel.model_edge_pct,
      enrichedModel.batting_order,
      enrichedModel.opposing_starting_pitcher_name,
      enrichedModel.data_quality_flag,
    ].some((value) => value !== null && value !== undefined && value !== ''),
  )
  const hasUsefulModelMetrics =
    hasMetricValue(blendedProbability) ||
    hasMetricValue(marketProbability) ||
    hasMetricValue(modelEdge)
  const storyText = useMemo(() => {
    if (isStoryLoading) return 'Loading Statcast plate appearances...'
    if (story?.summary) return story.summary
    return bet?.status === 'Settled'
      ? 'Settled bet. Statcast plate appearances are not attached yet.'
      : 'Pregame or open bet. Plate appearances will appear after first pitch.'
  }, [bet?.status, isStoryLoading, story?.summary])
  const modelQualityLabel = hasModelSnapshot ? formatDetailValue(enrichedModel?.data_quality_flag) : 'Unavailable'
  const battingOrderLabel = hasModelSnapshot ? (enrichedModel?.batting_order || 'Unknown') : 'Unavailable'
  const pitcherLabel = hasModelSnapshot ? (enrichedModel?.opposing_starting_pitcher_name || 'Unknown') : 'Unavailable'
  const recentFormLabel = modelQualityLabel === 'Complete Matchup' ? 'Ready' : hasModelSnapshot ? 'Limited' : 'Unavailable'
  const betReview = story?.bet_review

  if (!bet) return null

  return (
    <div className="drawer-backdrop" role="presentation" onClick={onClose}>
      <aside className="detail-drawer bet-story-drawer" role="dialog" aria-modal="true" aria-labelledby="bet-detail-title" onClick={(event) => event.stopPropagation()}>
        <div className="bet-story-header">
          <div className="bet-story-player">
            <PlayerHeadshot playerId={bet.batter_id} name={bet.batter_name} size="lg" />
            <div>
              <span className={resultBadgeClass(bet.result)}>{bet.result || bet.status}</span>
              <h2 id="bet-detail-title">{bet.batter_name || 'Saved bet'}</h2>
              <p>
                <TeamBadge team={bet.team} /> <span>vs</span> <TeamBadge team={bet.opponent} />
              </p>
            </div>
          </div>
          <button autoFocus className="icon-button secondary-button" onClick={onClose} aria-label="Close bet details" type="button">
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
            <ScoreboardTile
              label="Model"
              value={formatPercent(blendedProbability)}
              detail="Blended hit probability"
              tooltip="Our hit chance for this bet when it was logged."
            />
            <ScoreboardTile
              label="Market"
              value={formatPercent(marketProbability)}
              detail="Implied probability"
              tooltip="The book's price translated into a hit chance."
            />
            <ScoreboardTile
              label="Edge"
              value={<span className={Number(modelEdge) >= 0 ? 'positive-text' : 'negative-text'}>{signedPercent(modelEdge)}</span>}
              detail="Model vs market"
              tooltip="Our hit chance minus the book's implied chance. Positive means value at the logged price."
            />
            <ScoreboardTile
              label="Result"
              value={<span className={resultBadgeClass(bet.result)}>{bet.result || bet.status}</span>}
              tooltip="Where this bet stands right now."
            />
          </div>
        ) : (
          <div className="bet-story-scoreboard wager-scoreboard">
            <ScoreboardTile
              label="Odds"
              value={formatOdds(Number(bet.american_odds))}
              detail="Taken price"
              tooltip="The price you took."
            />
            <ScoreboardTile
              label="Stake"
              value={formatCurrency(Number(bet.stake_dollars))}
              detail="Amount risked"
              tooltip="How much was risked."
            />
            <ScoreboardTile
              label="Units"
              value={Number(bet.stake_units || 0).toFixed(2)}
              detail="Logged stake"
              tooltip="Stake size in bankroll units."
            />
            <ScoreboardTile
              label="Result"
              value={<span className={resultBadgeClass(bet.result)}>{bet.result || bet.status}</span>}
              tooltip="Where this bet stands right now."
            />
          </div>
        )}

        {betReview ? (
          <section className="drawer-card postgame-review-card">
            <div className="section-title-row">
              <div>
                <h3>Postgame Review</h3>
                <p>What the price, result, and saved model read say after settlement.</p>
              </div>
            </div>

            <div className="postgame-review-grid">
              <div className={`postgame-review-tile ${reviewToneClass(betReview.price?.tone)}`}>
                <span>Price</span>
                <strong>{betReview.price?.status || 'No read'}</strong>
                <small>{betReview.price?.summary || 'No market movement was matched.'}</small>
                <dl>
                  <div><dt>Taken</dt><dd>{formatOdds(betReview.price?.opening_american_odds)}</dd></div>
                  <div><dt>Later</dt><dd>{formatOdds(betReview.price?.latest_american_odds)}</dd></div>
                  <div><dt>CLV</dt><dd>{signedPercent(betReview.price?.clv_implied_probability_pct)}</dd></div>
                </dl>
              </div>

              <div className={`postgame-review-tile ${reviewToneClass(betReview.outcome?.tone)}`}>
                <span>Outcome</span>
                <strong>{betReview.outcome?.status || 'No result'}</strong>
                <small>{betReview.outcome?.summary || 'No Statcast outcome is attached yet.'}</small>
                <dl>
                  <div><dt>EV</dt><dd>{formatNumberValue(betReview.outcome?.avg_exit_velocity, ' mph')}</dd></div>
                  <div><dt>Hard hit</dt><dd>{formatPercent(betReview.outcome?.hard_hit_rate_pct)}</dd></div>
                  <div><dt>BIP</dt><dd>{betReview.outcome?.batted_balls ?? 'N/A'}</dd></div>
                </dl>
              </div>

              <div className={`postgame-review-tile ${reviewToneClass(betReview.model?.tone)}`}>
                <span>Model</span>
                <strong>{betReview.model?.status || 'No snapshot'}</strong>
                <small>{betReview.model?.summary || 'No saved model context was found.'}</small>
                <dl>
                  <div><dt>Prob</dt><dd>{formatPercent(betReview.model?.probability_pct)}</dd></div>
                  <div><dt>Edge</dt><dd>{signedPercent(betReview.model?.edge_pct)}</dd></div>
                  <div><dt>Adj</dt><dd>{signedPercent(betReview.model?.segment_adjustment_pct)}</dd></div>
                </dl>
              </div>
            </div>

            {betReview.checks?.length ? (
              <div className="postgame-check-list">
                {betReview.checks.map((check) => (
                  <div className={`postgame-check ${check.status || 'warn'}`} key={`${check.label}-${check.value}`}>
                    <span>{check.label}</span>
                    <strong>{compactReviewValue(check.value)}</strong>
                    <small>{check.detail}</small>
                  </div>
                ))}
              </div>
            ) : null}
          </section>
        ) : null}

        <section className="drawer-card plate-appearance-section">
          <div className="section-title-row">
            <h3>Plate Appearances</h3>
            <span>{story?.available ? `${story.totals.hits}-for-${story.totals.at_bats}` : `${story?.totals.plate_appearances ?? 0} PA`}</span>
          </div>
          <div className="pa-flow-timeline">
            {story?.plate_appearances.length ? (
              story.plate_appearances.map((pa) => (
                <div
                  className={[
                    'pa-flow-item',
                    pa.is_hit ? 'hit' : '',
                    isSamePlateAppearance(pa.index, activePlateAppearanceIndex) ? 'active' : '',
                  ].filter(Boolean).join(' ')}
                  key={`${pa.index}-${pa.at_bat_number}`}
                  onMouseEnter={() => setActivePlateAppearanceIndex(pa.index)}
                  onMouseLeave={() => setActivePlateAppearanceIndex(null)}
                  onClick={() => setActivePlateAppearanceIndex(isSamePlateAppearance(pa.index, activePlateAppearanceIndex) ? null : pa.index)}
                >
                  <span>{ordinalInning(pa.inning)}</span>
                  <strong>{pa.abbreviation}</strong>
                  <small>{pa.result}</small>
                </div>
              ))
            ) : (
              <div className="pa-empty-state">No plate appearances recorded yet.</div>
            )}
          </div>

          <SprayChart
            story={story}
            activePlateAppearanceIndex={activePlateAppearanceIndex}
            onActivePlateAppearanceChange={setActivePlateAppearanceIndex}
          />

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
                  <div
                    className={[
                      'at-bat-row',
                      pa.is_hit ? 'hit' : '',
                      isSamePlateAppearance(pa.index, activePlateAppearanceIndex) ? 'active' : '',
                    ].filter(Boolean).join(' ')}
                    key={`${pa.index}-${pa.event}`}
                    onMouseEnter={() => setActivePlateAppearanceIndex(pa.index)}
                    onMouseLeave={() => setActivePlateAppearanceIndex(null)}
                    onClick={() => setActivePlateAppearanceIndex(isSamePlateAppearance(pa.index, activePlateAppearanceIndex) ? null : pa.index)}
                  >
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
            <div><span><UserRound size={16} /> Batting order</span><strong>{battingOrderLabel}</strong></div>
            <div><span><UserRound size={16} /> Batter recent form</span><strong>{recentFormLabel}</strong></div>
            <div><span><UserRound size={16} /> Opposing starter</span><strong>{pitcherLabel}</strong></div>
            <div><span><UserRound size={16} /> Model inputs</span><strong>{modelQualityLabel}</strong></div>
          </div>
          {!hasModelSnapshot ? (
            <p className="drawer-note model-context-note">
              No saved model snapshot is attached to this older bet-log row.
            </p>
          ) : null}
        </section>

        {bet.notes ? (
          <p className="drawer-footnote">{bet.notes}</p>
        ) : null}
      </aside>
    </div>
  )
}
