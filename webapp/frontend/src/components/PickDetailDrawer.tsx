import { useEffect } from 'react'
import { X } from 'lucide-react'
import PlayerHeadshot from './PlayerHeadshot'
import TeamBadge from './TeamBadge'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import { getPickConfidence } from '../lib/pickConfidence'
import type { LeagueBenchmarksPayload, LeagueBenchmarkValues, PickRow, RecommendationRulesPayload } from '../types/dashboard'

function formatContextValue(value?: string | number | null) {
  if (value === null || value === undefined || value === '') return 'Unknown'
  const text = String(value)
  const knownLabels: Record<string, string> = {
    missing_batter_history: 'Batter history missing',
    missing_pitcher_history: 'Pitcher history missing',
    missing_pitcher_history_and_split: 'Pitcher history + split data missing',
    missing_batter_history_and_split: 'Batter history + split data missing',
    missing_pitcher_split: 'Pitcher split data missing',
    complete: 'Complete',
    complete_matchup: 'Complete matchup',
  }
  if (knownLabels[text]) return knownLabels[text]
  return text
    .replace(/_/g, ' ')
    .replace(/\band\b/gi, '&')
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function numericValue(value?: number | string | null) {
  if (value === null || value === undefined || value === '') return null
  const numeric = Number(value)
  return Number.isFinite(numeric) ? numeric : null
}

function hasValue(value?: number | string | null) {
  return numericValue(value) !== null
}

function firstMetricValue(...values: Array<number | string | null | undefined>) {
  return values.find((value) => hasValue(value)) ?? null
}

function rateValue(value?: number | string | null) {
  const numeric = numericValue(value)
  if (numeric === null) return null
  return Math.abs(numeric) <= 1 ? numeric : numeric / 100
}

function formatDecimal(value?: number | string | null) {
  const numeric = numericValue(value)
  if (numeric === null) return 'N/A'
  const formatted = numeric.toFixed(3)
  return formatted.startsWith('0') ? formatted.slice(1) : formatted
}

function formatSignedDecimal(value?: number | string | null) {
  const numeric = numericValue(value)
  if (numeric === null) return 'N/A'
  const formatted = Math.abs(numeric).toFixed(3).replace(/^0/, '')
  return `${numeric > 0 ? '+' : numeric < 0 ? '-' : ''}${formatted}`
}

function formatSignedPercent(value?: number | string | null) {
  const numeric = numericValue(value)
  if (numeric === null) return 'N/A'
  const prefix = numeric > 0 ? '+' : ''
  return `${prefix}${numeric.toFixed(1)}%`
}

function formatRate(value?: number | string | null) {
  const rate = rateValue(value)
  if (rate === null) return 'N/A'
  return `${(rate * 100).toFixed(1)}%`
}

function formatMph(value?: number | string | null) {
  const numeric = numericValue(value)
  if (numeric === null) return 'N/A'
  return `${numeric.toFixed(1)} mph`
}

function formatDegrees(value?: number | string | null) {
  const numeric = numericValue(value)
  if (numeric === null) return 'N/A'
  return `${numeric.toFixed(1)}°`
}

type MetricDirection = 'higher-good' | 'lower-good' | 'higher-vulnerable'
type MetricKind = 'decimal' | 'rate' | 'mph' | 'degrees'
type MetricTone = 'positive' | 'negative' | 'neutral' | 'warn' | 'risk' | 'tough'

type MetricContext = {
  label: string
  tone: MetricTone
  deltaText: string
  markerPct: number
}

const DefaultLeagueBenchmarks: LeagueBenchmarkValues = {
  battingAverage: 0.243,
  woba: 0.316,
  xwoba: 0.316,
  xba: 0.243,
  xslg: 0.408,
  avgEv: 88.6,
  hardHitRate: 0.37,
  barrelRate: 0.076,
  hitGameRate: 0.565,
  launchAngle: 12.5,
}

function benchmarkDeltaText(delta: number, kind: MetricKind) {
  if (kind === 'mph') return `${delta >= 0 ? '+' : ''}${delta.toFixed(1)} mph vs MLB`
  if (kind === 'degrees') return `${delta >= 0 ? '+' : ''}${delta.toFixed(1)}° vs MLB`
  if (kind === 'rate') return `${delta >= 0 ? '+' : ''}${(delta * 100).toFixed(1)} pts vs MLB`
  return `${delta >= 0 ? '+' : ''}${delta.toFixed(3).replace(/^(-?)0/, '$1')} vs MLB`
}

function metricThresholds(kind: MetricKind) {
  if (kind === 'mph') return { good: 1.5, excellent: 3.5 }
  if (kind === 'rate') return { good: 0.035, excellent: 0.08 }
  if (kind === 'decimal') return { good: 0.02, excellent: 0.05 }
  return { good: 4, excellent: 9 }
}

function metricMarkerPct(delta: number, kind: MetricKind) {
  const thresholds = metricThresholds(kind)
  const scale = thresholds.excellent * 1.4
  if (scale <= 0) return 50
  return clamp(50 + (delta / scale) * 42, 8, 92)
}

function metricContext(
  value: number | string | null | undefined,
  benchmark: number,
  direction: MetricDirection,
  kind: MetricKind = 'decimal',
): MetricContext | null {
  const numeric = numericValue(value)
  if (numeric === null) return null
  const comparableValue = kind === 'rate' ? rateValue(numeric) : numeric
  if (comparableValue === null) return null
  const delta = comparableValue - benchmark
  const thresholds = metricThresholds(kind)
  const favorableDelta = direction === 'lower-good' ? -delta : delta
  let label = 'Around avg'
  let tone: MetricTone = 'neutral'

  if (direction === 'higher-vulnerable') {
    if (favorableDelta >= thresholds.excellent) {
      label = 'Very vulnerable'
      tone = 'risk'
    } else if (favorableDelta >= thresholds.good) {
      label = 'Vulnerable'
      tone = 'risk'
    } else if (favorableDelta <= -thresholds.excellent) {
      label = 'Very tough'
      tone = 'tough'
    } else if (favorableDelta <= -thresholds.good) {
      label = 'Tough'
      tone = 'tough'
    }
  } else if (favorableDelta >= thresholds.excellent) {
    label = 'Elite'
    tone = 'positive'
  } else if (favorableDelta >= thresholds.good) {
    label = 'Above avg'
    tone = 'positive'
  } else if (favorableDelta <= -thresholds.excellent) {
    label = 'Poor'
    tone = 'negative'
  } else if (favorableDelta <= -thresholds.good) {
    label = 'Below avg'
    tone = 'warn'
  }

  return {
    label,
    tone,
    deltaText: benchmarkDeltaText(delta, kind),
    markerPct: metricMarkerPct(delta, kind),
  }
}

function formContext(value?: number | string | null, benchmark = DefaultLeagueBenchmarks.hitGameRate): MetricContext | null {
  const rate = rateValue(value)
  if (rate === null) return null
  const delta = rate - benchmark
  if (rate >= 0.75) return { label: 'Hot', tone: 'positive', deltaText: benchmarkDeltaText(delta, 'rate'), markerPct: metricMarkerPct(delta, 'rate') }
  if (rate >= 0.62) return { label: 'Above avg', tone: 'positive', deltaText: benchmarkDeltaText(delta, 'rate'), markerPct: metricMarkerPct(delta, 'rate') }
  if (rate <= 0.40) return { label: 'Cold', tone: 'negative', deltaText: benchmarkDeltaText(delta, 'rate'), markerPct: metricMarkerPct(delta, 'rate') }
  return { label: 'Normal', tone: 'neutral', deltaText: benchmarkDeltaText(delta, 'rate'), markerPct: metricMarkerPct(delta, 'rate') }
}

function launchAngleContext(value?: number | string | null, benchmark = DefaultLeagueBenchmarks.launchAngle): MetricContext | null {
  const numeric = numericValue(value)
  if (numeric === null) return null
  const delta = numeric - benchmark
  if (numeric >= 8 && numeric <= 20) return { label: 'Ideal window', tone: 'positive', deltaText: 'Line-drive range', markerPct: metricMarkerPct(delta, 'degrees') }
  if (numeric > 28) return { label: 'Too much loft', tone: 'warn', deltaText: benchmarkDeltaText(delta, 'degrees'), markerPct: metricMarkerPct(delta, 'degrees') }
  if (numeric < 2) return { label: 'Grounder-heavy', tone: 'warn', deltaText: benchmarkDeltaText(delta, 'degrees'), markerPct: metricMarkerPct(delta, 'degrees') }
  return { label: 'Playable angle', tone: 'neutral', deltaText: benchmarkDeltaText(delta, 'degrees'), markerPct: metricMarkerPct(delta, 'degrees') }
}

function metricTooltip(context: MetricContext, actor: 'player' | 'pitcher' = 'player') {
  const delta = context.deltaText.replace(' vs MLB', '')

  if (actor === 'pitcher') {
    if (context.tone === 'risk') {
      return `This is a softer pitcher spot: ${delta} allowed compared with MLB average.`
    }
    if (context.tone === 'tough') {
      return `This pitcher has been tougher here: ${delta} allowed compared with MLB average.`
    }
    return `Pretty close to league average: ${delta} allowed.`
  }

  if (context.deltaText === 'Line-drive range') {
    return 'Good contact shape: right in the line-drive window.'
  }

  if (context.tone === 'positive') {
    return `Strong hitter signal: ${delta} better than MLB average.`
  }
  if (context.tone === 'negative' || context.tone === 'warn') {
    return `A weaker part of the profile: ${delta} from MLB average.`
  }
  return `Basically league-average: ${delta}.`
}

function lineupContext(order?: number | null) {
  if (!order) return 'Lineup spot unavailable'
  if (order <= 3) return 'Top of order'
  if (order <= 6) return 'Middle of order'
  return 'Lower order'
}

function formatSegmentValue(value?: string | null) {
  if (!value) return 'Unknown'
  const labels: Record<string, string> = {
    top_1_3: 'Top 1-3',
    middle_4_6: 'Middle 4-6',
    bottom_7_9: 'Bottom 7-9',
    complete: 'Complete data',
    incomplete: 'Partial data',
    unknown: 'Unknown',
  }
  return labels[value] ?? value.replace(/_/g, ' ')
}

function formatCalibrationScope(value?: string | null) {
  if (!value || value === 'global') return 'Overall history'
  if (value === 'lineup_bucket+probability_bucket') return 'Same lineup group + probability band'
  if (value === 'lineup_bucket+probability_bucket+data_quality_bucket') return 'Same lineup, probability, and data profile'
  if (value === 'probability_bucket+data_quality_bucket') return 'Same probability and data profile'
  return value.replace(/_/g, ' ').replace(/\+/g, ' + ')
}

function formatModelVariant(value?: string | null) {
  if (value === 'lineup_bucket_specialists') return 'Lineup specialists'
  if (value === 'global') return 'Global model'
  return formatContextValue(value)
}

function formatSampleSize(value?: number | string | null) {
  const numeric = numericValue(value)
  if (numeric === null) return 'N/A'
  if (numeric >= 1000) return `${(numeric / 1000).toFixed(numeric >= 10000 ? 1 : 2)}k`
  return String(Math.round(numeric))
}

function pickInputQuality(pick: PickRow) {
  const hasBatterSeason = hasValue(pick.batter_season_batting_avg_before)
  const hasPitcherSeason = hasValue(pick.opp_pitcher_season_xwoba_allowed_before)
  const hasBatterSplit = hasValue(pick.batter_split_xwoba_before)
  const hasPitcherSplit = hasValue(pick.pitcher_split_xwoba_allowed_before)
  const hasPitcherRecent = hasValue(pick.opp_pitcher_last_3_games_xwoba_allowed)

  if (hasBatterSeason && hasPitcherSeason && hasBatterSplit && hasPitcherSplit) {
    return {
      label: 'Complete matchup',
      bucket: 'Complete',
      pitcherData: hasPitcherRecent ? 'Ready' : 'Season only',
      isComplete: true,
      warning: null,
    }
  }

  const missing = []
  if (!hasBatterSeason) missing.push('batter season')
  if (!hasPitcherSeason) missing.push('pitcher season')
  if (!hasBatterSplit) missing.push('batter split')
  if (!hasPitcherSplit) missing.push('pitcher split')

  return {
    label: missing.length ? `Missing ${missing.join(' + ')}` : 'Partial matchup data',
    bucket: 'Partial',
    pitcherData: hasPitcherSeason && hasPitcherSplit ? 'Ready' : hasPitcherSeason ? 'Season only' : 'Thin',
    isComplete: false,
    warning: missing.length ? `Missing ${missing.join(' + ')}.` : 'Some matchup history is incomplete.',
  }
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

function evidenceWidth(value: number | null, fallback = 45) {
  if (value === null || Number.isNaN(value)) return fallback
  return clamp(value, 8, 92)
}

function pitcherDataScore(dataQualityFlag?: string | null) {
  const quality = String(dataQualityFlag ?? '')
  if (quality === 'complete_matchup' || quality === 'complete') return 82
  if (quality === 'missing_pitcher_split') return 56
  if (quality.includes('pitcher')) return 30
  return 46
}

function pickVerdict(pick: PickRow, confidence: ReturnType<typeof getPickConfidence>) {
  if (pick.recommendation_tier === 'Watchlist') return 'Watchlist, not auto-pick'
  if ((pick.model_edge_pct ?? 0) >= 5) return 'Recommended pick'
  return confidence.label
}

function pickThesis(pick: PickRow, confidence: ReturnType<typeof getPickConfidence>) {
  if (pick.recommendation_tier === 'Watchlist') {
    return 'The model found a hitter profile worth monitoring, but one or more matchup, price, or data checks needs manual review.'
  }
  if ((pick.model_edge_pct ?? 0) > 0) {
    return 'The model surfaced this because the blended hit probability is above the sportsbook implied probability at the current price.'
  }
  return confidence.description
}

type RationaleStatus = 'pass' | 'warn' | 'fail'

function rationaleClass(status: RationaleStatus) {
  return `pick-rationale-item is-${status}`
}

function recommendationThresholds(pick: PickRow, rules?: RecommendationRulesPayload | null) {
  const mode = String(pick.strategy_mode || 'balanced')
  return rules?.strategy_profiles?.[mode] ?? rules?.strategy_profiles?.balanced ?? {
    label: 'Balanced',
    description: '',
    min_edge_pct: 2,
    min_probability_pct: 60,
    max_implied_probability_pct: 62,
    min_american_odds: null,
  }
}

function lineupGateText(
  battingOrderValue: number | null,
  pick: PickRow,
  rules?: RecommendationRulesPayload | null,
) {
  if (!battingOrderValue) {
    return {
      status: 'warn' as RationaleStatus,
      value: 'Unknown',
      detail: 'No batting-order slot is available yet.',
    }
  }

  if (battingOrderValue <= 6) {
    return {
      status: 'pass' as RationaleStatus,
      value: `Batting ${battingOrderValue}`,
      detail: `${lineupContext(battingOrderValue)} clears the standard lineup gate.`,
    }
  }

  const edge = numericValue(pick.segment_calibrated_edge_pct ?? pick.model_edge_pct)
  const probability = numericValue(
    pick.segment_calibrated_probability_pct ?? pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct,
  )
  const slot7 = rules?.lineup_slot_rules?.slot_7
  const slot89 = rules?.lineup_slot_rules?.slots_8_9

  if (battingOrderValue === 7) {
    const minEdge = slot7?.min_edge_pct ?? 3
    const minProbability = slot7?.min_probability_pct ?? 60
    const passed = edge !== null && edge >= minEdge && probability !== null && probability >= minProbability
    return {
      status: passed ? 'pass' as RationaleStatus : 'warn' as RationaleStatus,
      value: `Batting ${battingOrderValue}`,
      detail: `Needs ${minEdge.toFixed(1)}%+ edge and ${minProbability.toFixed(0)}%+ model probability.`,
    }
  }

  const minEdge = slot89?.min_edge_pct ?? 4
  const minProbability = slot89?.min_probability_pct ?? 60
  const passed = edge !== null && edge >= minEdge && probability !== null && probability >= minProbability
  return {
    status: passed ? 'pass' as RationaleStatus : 'warn' as RationaleStatus,
    value: `Batting ${battingOrderValue}`,
    detail: `Lower-order gate: ${minEdge.toFixed(1)}%+ edge and ${minProbability.toFixed(0)}%+ model probability.`,
  }
}

function buildRationaleItems(
  pick: PickRow,
  inputQuality: ReturnType<typeof pickInputQuality>,
  battingOrderValue: number | null,
  rules?: RecommendationRulesPayload | null,
) {
  const thresholds = recommendationThresholds(pick, rules)
  const probability = numericValue(
    pick.segment_calibrated_probability_pct ?? pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct,
  )
  const edge = numericValue(pick.segment_calibrated_edge_pct ?? pick.model_edge_pct)
  const implied = numericValue(pick.sportsbook_implied_probability_pct)
  const americanOdds = numericValue(pick.american_odds)
  const maxImplied = thresholds.max_implied_probability_pct
  const minAmericanOdds = thresholds.min_american_odds
  const lineupGate = lineupGateText(battingOrderValue, pick, rules)
  const eventMatch = String(pick.event_matchup_matches_prediction ?? '').toLowerCase()
  const matchupOk = !eventMatch || eventMatch === 'true' || eventMatch === '1'
  const portfolioPickNumber = numericValue(pick.portfolio_team_game_pick_number)
  const gamePickNumber = numericValue(pick.portfolio_game_pick_number)
  const marketDetails: string[] = []
  if (minAmericanOdds !== null && minAmericanOdds !== undefined) {
    marketDetails.push(`Needs ${formatOdds(minAmericanOdds)} or better.`)
  }
  if (maxImplied !== null && maxImplied !== undefined) {
    marketDetails.push(`Implied probability must be ${maxImplied.toFixed(0)}% or lower.`)
  }
  if (implied !== null) {
    marketDetails.push(`Current implied: ${implied.toFixed(1)}%.`)
  }
  const marketStatus =
    minAmericanOdds !== null && minAmericanOdds !== undefined && (americanOdds === null || americanOdds < minAmericanOdds)
      ? 'warn' as RationaleStatus
      : maxImplied !== null && maxImplied !== undefined && implied !== null && implied > maxImplied
        ? 'warn' as RationaleStatus
        : 'pass' as RationaleStatus

  return [
    {
      label: 'Model gate',
      value: probability === null ? 'N/A' : `${probability.toFixed(1)}%`,
      detail: `Needs ${thresholds.min_probability_pct.toFixed(0)}%+ blended hit probability.`,
      status: probability !== null && probability >= thresholds.min_probability_pct ? 'pass' as RationaleStatus : 'warn' as RationaleStatus,
    },
    {
      label: 'Edge gate',
      value: edge === null ? 'N/A' : `${edge >= 0 ? '+' : ''}${edge.toFixed(1)}%`,
      detail: `Needs ${thresholds.min_edge_pct.toFixed(2)}%+ edge versus market.`,
      status: edge !== null && edge >= thresholds.min_edge_pct ? 'pass' as RationaleStatus : 'warn' as RationaleStatus,
    },
    {
      label: 'Market gate',
      value: americanOdds === null ? (implied === null ? 'N/A' : `${implied.toFixed(1)}%`) : formatOdds(americanOdds),
      detail: marketDetails.length ? marketDetails.join(' ') : 'No current market cap is applied to this strategy.',
      status: marketStatus,
    },
    {
      label: 'Lineup gate',
      value: lineupGate.value,
      detail: lineupGate.detail,
      status: lineupGate.status,
    },
    {
      label: 'Data quality',
      value: inputQuality.bucket,
      detail: matchupOk ? inputQuality.label : 'Odds event does not match the model matchup.',
      status: matchupOk && inputQuality.isComplete ? 'pass' as RationaleStatus : matchupOk ? 'warn' as RationaleStatus : 'fail' as RationaleStatus,
    },
    {
      label: 'Portfolio',
      value:
        portfolioPickNumber !== null
          ? `${Math.round(portfolioPickNumber)} team / ${gamePickNumber !== null ? Math.round(gamePickNumber) : '?'} game`
          : 'Not counted',
      detail: pick.portfolio_cap_reason || pick.portfolio_warning || 'No same-team/game cap was triggered.',
      status: pick.portfolio_cap_reason ? 'fail' as RationaleStatus : pick.portfolio_warning ? 'warn' as RationaleStatus : 'pass' as RationaleStatus,
    },
  ]
}

function MetricTile({
  label,
  value,
  detail,
  tone,
  context,
}: {
  label: string
  value: string
  detail?: string
  tone?: 'positive' | 'negative'
  context?: MetricContext | null
}) {
  const tooltip = context ? metricTooltip(context) : null

  return (
    <div className="pick-evidence-metric">
      <span>{label}</span>
      <strong className={tone === 'positive' ? 'positive-text' : tone === 'negative' ? 'negative-text' : undefined}>{value}</strong>
      {detail ? <small>{detail}</small> : null}
      {context ? (
        <div
          className={`metric-context metric-context-${context.tone}`}
          aria-label={tooltip ?? undefined}
          tabIndex={0}
          title={tooltip ?? undefined}
        >
          <div className="metric-benchmark-meter" aria-hidden="true">
            <i className="metric-average-tick" />
            <i className="metric-player-dot" style={{ left: `${context.markerPct}%` }} />
          </div>
          <span className="metric-context-tooltip" role="tooltip">{tooltip}</span>
        </div>
      ) : null}
    </div>
  )
}

function EvidenceBar({
  label,
  value,
  width,
  tone = 'good',
}: {
  label: string
  value: string
  width: number
  tone?: 'good' | 'warn'
}) {
  return (
    <div className="pick-evidence-bar-row">
      <span>{label}</span>
      <div className={tone === 'warn' ? 'pick-evidence-bar is-warn' : 'pick-evidence-bar'}>
        <i style={{ width: `${width}%` }} />
      </div>
      <strong>{value}</strong>
    </div>
  )
}

function PitcherRow({
  label,
  season,
  recent,
  split,
  formatter = formatDecimal,
  benchmark,
  contextKind = 'decimal',
}: {
  label: string
  season?: number | string | null
  recent?: number | string | null
  split?: number | string | null
  formatter?: (value?: number | string | null) => string
  benchmark?: number
  contextKind?: MetricKind
}) {
  const renderCell = (value?: number | string | null) => {
    const context = benchmark === undefined ? null : metricContext(value, benchmark, 'higher-vulnerable', contextKind)
    const tooltip = context ? metricTooltip(context, 'pitcher') : null
    return (
      <span className="pitcher-context-cell">
        <b>{formatter(value)}</b>
        {context ? (
          <i
            className="pitcher-mini-meter"
            aria-label={tooltip ?? undefined}
            tabIndex={0}
            title={tooltip ?? undefined}
          >
            <em className="metric-average-tick" aria-hidden="true" />
            <em className={`metric-player-dot metric-context-${context.tone}`} aria-hidden="true" style={{ left: `${context.markerPct}%` }} />
            <span className="metric-context-tooltip pitcher-meter-tooltip" role="tooltip">{tooltip}</span>
          </i>
        ) : null}
      </span>
    )
  }

  return (
    <div className="pick-pitcher-table-row">
      <strong>{label}</strong>
      {renderCell(season)}
      {renderCell(recent)}
      {renderCell(split)}
    </div>
  )
}

export default function PickDetailDrawer({
  pick,
  onClose,
  leagueBenchmarks,
  recommendationRules,
}: {
  pick: PickRow | null
  onClose: () => void
  leagueBenchmarks?: LeagueBenchmarksPayload | null
  recommendationRules?: RecommendationRulesPayload | null
}) {
  useEffect(() => {
    if (!pick) return undefined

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
  }, [pick, onClose])

  if (!pick) {
    return null
  }

  const confidence = getPickConfidence(pick)
  const isWatchlist = pick.recommendation_tier === 'Watchlist'
  const battingOrder = Number(pick.batting_order)
  const battingOrderValue = Number.isFinite(battingOrder) && battingOrder > 0 ? battingOrder : null
  const blendedProbability = pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct
  const wobaGap =
    hasValue(pick.batter_season_xwoba_before) && hasValue(pick.batter_season_woba_before)
      ? Number(pick.batter_season_xwoba_before) - Number(pick.batter_season_woba_before)
      : null
  const inputQuality = pickInputQuality(pick)
  const rationaleItems = buildRationaleItems(pick, inputQuality, battingOrderValue, recommendationRules)
  const hitterRecentHitRate = rateValue(pick.batter_last_7_games_hit_rate)
  const hitterSeasonHardHitRate = firstMetricValue(pick.batter_season_hard_hit_rate_before, pick.batter_last_7_games_hard_hit_rate)
  const hitterSeasonBarrelRate = firstMetricValue(pick.batter_season_barrel_rate_before, pick.batter_last_7_games_barrel_rate)
  const hitterContactRate = firstMetricValue(pick.batter_last_7_games_hard_hit_rate, pick.batter_season_hard_hit_rate_before)
  const hitterContactRateValue = rateValue(hitterContactRate)
  const hardHitDetail = hasValue(pick.batter_season_hard_hit_rate_before)
    ? 'season BBE'
    : hasValue(pick.batter_last_7_games_hard_hit_rate)
      ? 'recent BBE'
      : undefined
  const barrelDetail = hasValue(pick.batter_season_barrel_rate_before)
    ? 'season BBE'
    : hasValue(pick.batter_last_7_games_barrel_rate)
      ? 'recent BBE'
      : undefined
  const hitterFormScore = evidenceWidth(hitterRecentHitRate !== null ? hitterRecentHitRate * 100 : null)
  const contactScore = evidenceWidth(hitterContactRateValue !== null ? hitterContactRateValue * 100 : null)
  const pitcherScore = inputQuality.pitcherData === 'Ready' ? 82 : pitcherDataScore(pick.data_quality_flag)
  const priceScore = evidenceWidth((pick.model_edge_pct ?? 0) > 0 ? 45 + (pick.model_edge_pct ?? 0) * 4 : 18, 18)
  const segmentAdjustment = numericValue(pick.segment_calibration_adjustment_pct)
  const hasSegmentCalibration = numericValue(pick.segment_calibrated_probability_pct) !== null
  const lineupModelUsed = String(pick.lineup_bucket_model_used ?? '').toLowerCase()
  const modelUsed =
    ['true', 'yes', '1', 'lineup_bucket_specialists'].includes(lineupModelUsed) || pick.prediction_model_variant === 'lineup_bucket_specialists'
      ? 'Lineup specialist'
      : pick.prediction_model_variant
        ? formatModelVariant(pick.prediction_model_variant)
        : 'Current model'
  const baseProbability =
    pick.global_calibrated_hit_probability_pct
    ?? pick.global_raw_hit_probability_pct
    ?? pick.calibrated_hit_probability_pct
    ?? pick.blended_hit_probability_pct
  const matchupText = [
    pick.matchup_batter_stand ? `${pick.matchup_batter_stand}HB` : null,
    pick.opposing_starting_pitcher_throws ? `vs ${pick.opposing_starting_pitcher_throws}HP` : null,
  ].filter(Boolean).join(' ')
  const leagueBenchmarkValues: LeagueBenchmarkValues = {
    ...DefaultLeagueBenchmarks,
    ...(leagueBenchmarks?.values ?? {}),
  }
  const benchmarkSource = leagueBenchmarks
    ? `${leagueBenchmarks.degraded ? 'Fallback' : `${leagueBenchmarks.season_year} MLB`} benchmarks through ${leagueBenchmarks.as_of_date}. Barrel% is barrels per tracked batted ball.`
    : 'Default MLB benchmarks. Barrel% is barrels per tracked batted ball.'

  return (
    <div className="drawer-backdrop" role="presentation" onClick={onClose}>
      <aside className="detail-drawer pick-evidence-drawer" role="dialog" aria-modal="true" aria-labelledby="pick-detail-title" onClick={(event) => event.stopPropagation()}>
        <div className="drawer-header drawer-hero pick-evidence-header">
          <div className="drawer-player">
            <PlayerHeadshot playerId={pick.batter_id} name={pick.batter_name} size="lg" />
            <div className="drawer-title-block">
              <span className={`pill ${confidence.className}`}>{confidence.label}</span>
              <h2 id="pick-detail-title">{pick.batter_name ?? 'Unknown batter'}</h2>
              <p className="team-matchup-inline">
                <TeamBadge team={pick.team} />
                <span>vs</span>
                <TeamBadge team={pick.opponent} />
              </p>
              {pick.opposing_starting_pitcher_name ? (
                <p className="drawer-starter-line">vs {pick.opposing_starting_pitcher_name}</p>
              ) : null}
            </div>
          </div>
          <button autoFocus className="icon-button secondary-button" onClick={onClose} aria-label="Close pick details" type="button">
            <X size={18} />
          </button>
        </div>

        <section className="pick-verdict-card">
          <span className="pick-evidence-kicker">Pick Verdict</span>
          <h3>{pickVerdict(pick, confidence)}</h3>
          <p>{pickThesis(pick, confidence)}</p>
          <div className="pick-evidence-chip-row">
            <span>{pick.sportsbook ?? 'Book TBD'}</span>
            <span>{formatOdds(pick.american_odds)}</span>
            <span>{pick.suggested_units?.toFixed(2) ?? '0.00'} units</span>
            <span>{formatCurrency(pick.suggested_stake_dollars)}</span>
          </div>
        </section>

        <section className="pick-evidence-grid pick-evidence-grid-four">
          <MetricTile label="Model" value={formatPercent(pick.calibrated_hit_probability_pct)} detail="hit probability" />
          <MetricTile label="Market" value={formatPercent(pick.sportsbook_implied_probability_pct)} detail="implied" />
          <MetricTile
            label="Blend Edge"
            value={formatPercent(pick.model_edge_pct)}
            tone={(pick.model_edge_pct ?? 0) >= 0 ? 'positive' : 'negative'}
          />
          <MetricTile label="Lineup" value={battingOrderValue ? `${battingOrderValue}` : 'N/A'} detail={lineupContext(battingOrderValue)} />
        </section>

        <section className="pick-evidence-section pick-rationale-section">
          <div className="pick-evidence-section-title">
            <h3>Why This Bucket</h3>
            <span className="status-badge">{pick.recommendation_tier ?? 'Recommended'}</span>
          </div>
          <div className="pick-rationale-grid">
            {rationaleItems.map((item) => (
              <div className={rationaleClass(item.status)} key={item.label}>
                <span>{item.label}</span>
                <strong>{item.value}</strong>
                <small>{item.detail}</small>
              </div>
            ))}
          </div>
        </section>

        {hasSegmentCalibration ? (
          <section className="pick-evidence-section">
            <div className="pick-evidence-section-title">
              <h3>Segment Calibration</h3>
              <span className={segmentAdjustment !== null && segmentAdjustment >= 0 ? 'status-badge ok' : 'status-badge warn'}>
                {formatSignedPercent(segmentAdjustment)} adjustment
              </span>
            </div>
            <div className="pick-evidence-grid pick-evidence-grid-four">
              <MetricTile label="Segment Prob" value={formatPercent(pick.segment_calibrated_probability_pct)} detail="historical fit" />
              <MetricTile
                label="Segment Edge"
                value={formatSignedPercent(pick.segment_calibrated_edge_pct)}
                detail="vs market"
                tone={(pick.segment_calibrated_edge_pct ?? 0) >= 0 ? 'positive' : 'negative'}
              />
              <MetricTile label="Actual Rate" value={formatPercent(pick.segment_actual_hit_rate_pct)} detail="past results" />
              <MetricTile label="History" value={formatSampleSize(pick.segment_calibration_sample_size)} detail="similar past rows" />
            </div>
            <div className="pick-context-grid compact-context-grid">
              <div>
                <span>Compared against</span>
                <strong>{formatCalibrationScope(pick.segment_calibration_scope)}</strong>
              </div>
              <div>
                <span>Lineup segment</span>
                <strong>{formatSegmentValue(pick.lineup_bucket)}</strong>
              </div>
              <div>
                <span>Probability band</span>
                <strong>{pick.probability_bucket ?? 'Unknown'}</strong>
              </div>
              <div>
                <span>Input quality</span>
                <strong>{inputQuality.bucket}</strong>
              </div>
            </div>
          </section>
        ) : null}

        <section className="pick-evidence-section">
          <div className="pick-evidence-section-title">
            <h3>Offensive Quality</h3>
            <span className="status-badge ok">Model evidence</span>
          </div>
          <div className="pick-evidence-grid pick-evidence-grid-three">
            <MetricTile label="Last 7" value={formatRate(pick.batter_last_7_games_hit_rate)} detail="hit games" context={formContext(pick.batter_last_7_games_hit_rate, leagueBenchmarkValues.hitGameRate)} />
            <MetricTile label="Last 14" value={formatRate(pick.batter_last_14_games_hit_rate)} detail="hit games" context={formContext(pick.batter_last_14_games_hit_rate, leagueBenchmarkValues.hitGameRate)} />
            <MetricTile
              label="Season AVG"
              value={formatDecimal(pick.batter_season_batting_avg_before)}
              context={metricContext(pick.batter_season_batting_avg_before, leagueBenchmarkValues.battingAverage, 'higher-good')}
            />
            <MetricTile
              label="wOBA"
              value={formatDecimal(pick.batter_season_woba_before)}
              detail="actual"
              context={metricContext(pick.batter_season_woba_before, leagueBenchmarkValues.woba, 'higher-good')}
            />
            <MetricTile
              label="xwOBA"
              value={formatDecimal(pick.batter_season_xwoba_before)}
              detail="expected"
              context={metricContext(pick.batter_season_xwoba_before, leagueBenchmarkValues.xwoba, 'higher-good')}
            />
            <MetricTile
              label="xwOBA Gap"
              value={formatSignedDecimal(wobaGap)}
              detail={wobaGap === null ? 'pending' : wobaGap >= 0 ? 'underachieving' : 'overachieving'}
              tone={wobaGap === null ? undefined : wobaGap >= 0 ? 'positive' : 'negative'}
            />
          </div>
        </section>

        <section className="pick-evidence-section">
          <div className="pick-evidence-section-title">
            <h3>Contact Profile</h3>
            <span className="status-badge">Statcast signals</span>
          </div>
          <div className="pick-evidence-grid pick-evidence-grid-three">
            <MetricTile
              label="xBA"
              value={formatDecimal(pick.batter_season_xba_before)}
              detail="season"
              context={metricContext(pick.batter_season_xba_before, leagueBenchmarkValues.xba, 'higher-good')}
            />
            <MetricTile
              label="xSLG"
              value={formatDecimal(pick.batter_season_xslg_before)}
              detail="season"
              context={metricContext(pick.batter_season_xslg_before, leagueBenchmarkValues.xslg, 'higher-good')}
            />
            <MetricTile
              label="Avg EV"
              value={formatMph(pick.batter_last_7_games_avg_exit_velocity ?? pick.batter_season_avg_exit_velocity_before)}
              context={metricContext(pick.batter_last_7_games_avg_exit_velocity ?? pick.batter_season_avg_exit_velocity_before, leagueBenchmarkValues.avgEv, 'higher-good', 'mph')}
            />
            <MetricTile
              label="Hard hit"
              value={formatRate(hitterSeasonHardHitRate)}
              detail={hardHitDetail}
              context={metricContext(hitterSeasonHardHitRate, leagueBenchmarkValues.hardHitRate, 'higher-good', 'rate')}
            />
            <MetricTile
              label="Barrel %"
              value={formatRate(hitterSeasonBarrelRate)}
              detail={barrelDetail}
              context={metricContext(hitterSeasonBarrelRate, leagueBenchmarkValues.barrelRate, 'higher-good', 'rate')}
            />
            <MetricTile
              label="Launch angle"
              value={formatDegrees(pick.batter_last_7_games_avg_launch_angle ?? pick.batter_season_avg_launch_angle_before)}
              context={launchAngleContext(pick.batter_last_7_games_avg_launch_angle ?? pick.batter_season_avg_launch_angle_before, leagueBenchmarkValues.launchAngle)}
            />
          </div>
        </section>

        <section className="pick-evidence-section">
          <div className="pick-evidence-section-title">
            <h3>Pitcher Vulnerability</h3>
            <span className={inputQuality.pitcherData === 'Ready' ? 'status-badge ok' : 'status-badge warn'}>
              Pitcher data {inputQuality.pitcherData.toLowerCase()}
            </span>
          </div>
          <div className="pick-pitcher-table">
            <div className="pick-pitcher-table-row is-header">
              <span>Metric</span>
              <span>Season</span>
              <span>Recent</span>
              <span>Split</span>
            </div>
            <PitcherRow
              label="xBA allowed"
              season={pick.opp_pitcher_season_xba_allowed_before}
              recent={pick.opp_pitcher_last_3_games_xba_allowed}
              split={pick.pitcher_split_xba_allowed_before}
              benchmark={leagueBenchmarkValues.xba}
            />
            <PitcherRow
              label="xwOBA allowed"
              season={pick.opp_pitcher_season_xwoba_allowed_before}
              recent={pick.opp_pitcher_last_3_games_xwoba_allowed}
              split={pick.pitcher_split_xwoba_allowed_before}
              benchmark={leagueBenchmarkValues.xwoba}
            />
            <PitcherRow
              label="xSLG allowed"
              season={pick.opp_pitcher_season_xslg_allowed_before}
              recent={pick.opp_pitcher_last_3_games_xslg_allowed}
              split={pick.pitcher_split_xslg_allowed_before}
              benchmark={leagueBenchmarkValues.xslg}
            />
            <PitcherRow
              label="Hard-hit allowed"
              season={pick.opp_pitcher_season_hard_hit_rate_allowed_before}
              recent={pick.opp_pitcher_last_3_games_hard_hit_rate_allowed}
              split={pick.pitcher_split_hard_hit_rate_allowed_before}
              formatter={formatRate}
              benchmark={leagueBenchmarkValues.hardHitRate}
              contextKind="rate"
            />
            <PitcherRow
              label="Barrel % allowed"
              season={pick.opp_pitcher_season_barrel_rate_allowed_before}
              recent={pick.opp_pitcher_last_3_games_barrel_rate_allowed}
              split={pick.pitcher_split_barrel_rate_allowed_before}
              formatter={formatRate}
              benchmark={leagueBenchmarkValues.barrelRate}
              contextKind="rate"
            />
          </div>
        </section>

        <section className="pick-evidence-section">
          <div className="pick-evidence-section-title">
            <h3>Model Evidence</h3>
            <span className="status-badge">{matchupText || 'Matchup context'}</span>
          </div>
          <EvidenceBar label="Hitter form" value={formatRate(pick.batter_last_7_games_hit_rate)} width={hitterFormScore} />
          <EvidenceBar label="Contact quality" value={formatRate(hitterContactRate)} width={contactScore} />
          <EvidenceBar label="Pitcher data" value={inputQuality.pitcherData} width={pitcherScore} tone={inputQuality.pitcherData === 'Ready' ? 'good' : 'warn'} />
          <EvidenceBar label="Price value" value={formatPercent(pick.model_edge_pct)} width={priceScore} tone={(pick.model_edge_pct ?? 0) < 3 ? 'warn' : 'good'} />
          <p className="pick-evidence-source">{benchmarkSource}</p>
        </section>

        <section className="pick-evidence-section">
          <div className="pick-evidence-section-title">
            <h3>Stat Source Check</h3>
            <span className={inputQuality.isComplete ? 'status-badge ok' : 'status-badge warn'}>
              {inputQuality.bucket}
            </span>
          </div>
          <div className="pick-source-grid">
            <div>
              <span>Benchmarks</span>
              <strong>{leagueBenchmarks?.degraded ? 'Fallback MLB' : `${leagueBenchmarks?.season_year ?? 'Current'} MLB`}</strong>
              <small>{leagueBenchmarks?.as_of_date ? `Through ${leagueBenchmarks.as_of_date}` : 'Default values'}</small>
            </div>
            <div>
              <span>Matchup inputs</span>
              <strong>{formatContextValue(pick.data_quality_flag)}</strong>
              <small>{inputQuality.warning ?? 'Batter, pitcher, and split inputs are populated.'}</small>
            </div>
            <div>
              <span>Pitcher evidence</span>
              <strong>{inputQuality.pitcherData}</strong>
              <small>{hasValue(pick.opp_pitcher_last_3_games_xwoba_allowed) ? 'Season, recent, and split values are available.' : 'Recent pitcher evidence may be limited.'}</small>
            </div>
          </div>
        </section>

        <section className="pick-evidence-section">
          <h3>Qualification Flags</h3>
          <div className="pick-flag-list">
            <div className={(pick.model_edge_pct ?? 0) > 0 ? 'pick-flag ok' : 'pick-flag bad'}>
              <b>{(pick.model_edge_pct ?? 0) > 0 ? '✓' : '!'}</b>
              <span>{(pick.model_edge_pct ?? 0) > 0 ? 'Blended model probability beats the current market price.' : 'Current odds do not clear the blended edge threshold.'}</span>
            </div>
            <div className={inputQuality.isComplete ? 'pick-flag ok' : 'pick-flag warn'}>
              <b>{inputQuality.isComplete ? '✓' : '!'}</b>
              <span>{inputQuality.isComplete ? 'Full matchup inputs are available.' : inputQuality.warning}</span>
            </div>
            <div className={battingOrderValue && battingOrderValue <= 6 ? 'pick-flag ok' : 'pick-flag warn'}>
              <b>{battingOrderValue && battingOrderValue <= 6 ? '✓' : '!'}</b>
              <span>{battingOrderValue ? `${lineupContext(battingOrderValue)}: batting ${battingOrderValue}.` : 'Lineup slot is unavailable.'}</span>
            </div>
            {isWatchlist && pick.watchlist_reason ? (
              <div className="pick-flag warn">
                <b>!</b>
                <span>{formatContextValue(pick.watchlist_reason)}</span>
              </div>
            ) : null}
          </div>
        </section>

        <section className="pick-evidence-section">
          <h3>Context</h3>
          <div className="pick-context-grid">
            <div>
              <span>Opposing starter</span>
              <strong>{pick.opposing_starting_pitcher_name ?? 'Unknown'}</strong>
            </div>
            <div>
              <span>Price coverage</span>
              <strong>{pick.available_books_count ? `${pick.available_books_count} books` : 'Unknown'}</strong>
            </div>
            <div>
              <span>Blend probability</span>
              <strong>{formatPercent(blendedProbability)}</strong>
            </div>
            <div>
              <span>Raw model edge</span>
              <strong>{formatPercent(pick.raw_model_edge_pct)}</strong>
            </div>
            <div>
              <span>Model used</span>
              <strong>{modelUsed}</strong>
            </div>
            <div>
              <span>Base probability</span>
              <strong>{formatPercent(baseProbability)}</strong>
            </div>
          </div>
        </section>

        {pick.other_books ? (
          <section className="pick-evidence-section">
            <h3>Other Prices</h3>
            <p className="drawer-footnote">{pick.other_books}</p>
          </section>
        ) : null}
      </aside>
    </div>
  )
}
