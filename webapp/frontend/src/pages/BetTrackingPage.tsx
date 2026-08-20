

import { useEffect, useMemo, useState } from 'react'
import {
  Activity,
  Check,
  ChevronLeft,
  ChevronRight,
  CircleDollarSign,
  MoreVertical,
  Pencil,
  Plus,
  RefreshCw,
  ReceiptText,
  Save,
  Trash2,
  TrendingUp,
  X,
} from 'lucide-react'
import BetDetailDrawer from '../components/BetDetailDrawer'
import EmptyState from '../components/EmptyState'
import MetricCard from '../components/MetricCard'
import PickDetailDrawer from '../components/PickDetailDrawer'
import PlayerHeadshot from '../components/PlayerHeadshot'
import PlayerIdentity from '../components/PlayerIdentity'
import TeamBadge from '../components/TeamBadge'
import ToastStack, { type ToastMessage } from '../components/ToastStack'
import { apiFetch } from '../lib/api'
import { formatCurrency, formatOdds, formatPercent, getLocalDateString } from '../lib/formatters'
import { getPickConfidence } from '../lib/pickConfidence'
import type { BetLogRow, BetSummary, LeagueBenchmarksPayload, PickRow, PlayerOption, RecommendationRulesPayload } from '../types/dashboard'

function edgeBadgeClass(edgePct: number | null | undefined) {
  const edge = edgePct ?? -999;
  if (edge > 5) return 'edge-badge edge-high';
  if (edge >= 2) return 'edge-badge edge-medium';
  return 'edge-badge edge-low';
}
type BetIdentityInput = {
  gameDate?: string | null
  batterId?: string | number | null
  batterName?: string | null
  team?: string | null
  opponent?: string | null
  sportsbook?: string | null
  market?: string | null
  line?: string | number | null
  americanOdds?: string | number | null
}

type SmartSlipMode = 'conservative' | 'balanced' | 'aggressive'

const REVIEW_TIER_ROW_LIMIT = 6

function normalizeIdentityText(value?: string | number | null, options: { upper?: boolean; lower?: boolean } = {}) {
  const text = String(value ?? '').trim()
  if (options.upper) return text.toUpperCase()
  if (options.lower) return text.toLowerCase()
  return text
}

function normalizeIdentityNumber(value?: string | number | null, fallback = 0) {
  const numericValue = Number(value ?? fallback)
  if (!Number.isFinite(numericValue)) return String(fallback)
  return String(numericValue)
}

function safeNumber(value?: string | number | null, fallback = 0) {
  const numericValue = Number(value ?? fallback)
  return Number.isFinite(numericValue) ? numericValue : fallback
}

function safeText(value?: string | number | null) {
  if (value === null || value === undefined) return ''
  const text = String(value)
  return text === 'NaN' ? '' : text
}

async function responseErrorMessage(response: Response, fallback: string) {
  try {
    const payload = await response.json()
    const detail = payload?.detail
    if (typeof detail === 'string') {
      return `${fallback}: ${detail}`
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const firstError = detail[0]
      const location = Array.isArray(firstError?.loc) ? firstError.loc.join('.') : ''
      const message = firstError?.msg ?? 'Invalid request payload'
      return `${fallback}: ${location ? `${location} ` : ''}${message}`
    }
  } catch {
    // The backend may return plain text for unexpected failures.
  }

  return `${fallback} with ${response.status}`
}

function betIdentity({
  gameDate,
  batterId,
  batterName,
  team,
  sportsbook,
  market,
  line,
  americanOdds,
}: BetIdentityInput) {
  return [
    normalizeIdentityText(gameDate),
    batterId ? normalizeIdentityText(batterId) : normalizeIdentityText(batterName, { lower: true }),
    normalizeIdentityText(team, { upper: true }),
    normalizeIdentityText(sportsbook, { lower: true }),
    normalizeIdentityText(market ?? 'over_hits', { lower: true }),
    normalizeIdentityNumber(line, 0.5),
    normalizeIdentityNumber(americanOdds, 0),
  ].join('|')
}

function betMatchIdentity({
  gameDate,
  batterId,
  batterName,
  team,
  opponent,
  market,
  line,
}: BetIdentityInput) {
  const playerKey = normalizeIdentityText(batterName, { lower: true }) || normalizeIdentityText(batterId)
  return [
    normalizeIdentityText(gameDate),
    playerKey,
    normalizeIdentityText(team, { upper: true }),
    normalizeIdentityText(opponent, { upper: true }),
    normalizeIdentityText(market ?? 'over_hits', { lower: true }),
    normalizeIdentityNumber(line, 0.5),
  ].join('|')
}

function pickKey(pick: PickRow) {
  return (
    pick.pick_key ||
    betIdentity({
      gameDate: pick.game_date,
      batterId: pick.batter_id,
      batterName: pick.batter_name,
      team: pick.team,
      sportsbook: pick.sportsbook,
      market: pick.market,
      line: pick.line,
      americanOdds: pick.american_odds,
    })
  )
}

function pickBetCandidateIdentity(pick: PickRow) {
  return betMatchIdentity({
    gameDate: pick.game_date,
    batterId: pick.batter_id,
    batterName: pick.batter_name,
    team: pick.team,
    opponent: pick.opponent,
    market: pick.market,
    line: pick.line,
  })
}

function pickRefreshIdentity(pick: PickRow) {
  return [
    normalizeIdentityText(pick.game_date),
    pick.batter_id ? normalizeIdentityText(pick.batter_id) : normalizeIdentityText(pick.batter_name, { lower: true }),
    normalizeIdentityText(pick.team, { upper: true }),
    normalizeIdentityText(pick.opponent, { upper: true }),
    normalizeIdentityText(pick.sportsbook, { lower: true }),
    normalizeIdentityText(pick.market ?? 'over_hits', { lower: true }),
    normalizeIdentityNumber(pick.line, 0.5),
  ].join('|')
}

function pickTierPriority(pick: PickRow) {
  if (pick.recommendation_tier === 'Recommended') return 3
  if (pick.recommendation_tier === 'Watchlist') return 2
  if (pick.recommendation_tier === 'Radar') return 1
  return 0
}

function pickCandidateScore(pick: PickRow) {
  return (
    pickTierPriority(pick) * 1_000_000 +
    safeNumber(pick.model_edge_pct, -999) * 1_000 +
    safeNumber(pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct, 0) * 10 +
    safeNumber(pick.american_odds, 0)
  )
}

function pickCanBeAddedToBetSlip(pick: PickRow) {
  return (
    safeNumber(pick.american_odds, 0) !== 0 &&
    safeNumber(pick.suggested_units, 0) > 0 &&
    safeNumber(pick.suggested_stake_dollars, 0) > 0
  )
}

function dedupePickCandidates(picks: PickRow[]) {
  const byCandidate = new Map<string, PickRow>()

  picks.forEach((pick) => {
    const key = pickBetCandidateIdentity(pick)
    const existingPick = byCandidate.get(key)
    if (!existingPick || pickCandidateScore(pick) > pickCandidateScore(existingPick)) {
      byCandidate.set(key, pick)
    }
  })

  return Array.from(byCandidate.values())
}

function pickPortfolioGameKey(pick: PickRow) {
  const gamePk = normalizeIdentityText(pick.game_pk)
  if (gamePk) return `pk|${gamePk}`

  const gameDate = normalizeIdentityText(pick.game_date)
  const team = normalizeIdentityText(pick.team, { upper: true })
  const opponent = normalizeIdentityText(pick.opponent, { upper: true })
  if (gameDate && team && opponent) {
    return `date|${gameDate}|${[team, opponent].sort().join('@')}`
  }

  return pickRefreshIdentity(pick)
}

function pickPortfolioTeamGameKey(pick: PickRow) {
  const gamePk = normalizeIdentityText(pick.game_pk)
  const team = normalizeIdentityText(pick.team, { upper: true })
  if (gamePk && team) return `pk|${gamePk}|${team}`

  const gameDate = normalizeIdentityText(pick.game_date)
  const opponent = normalizeIdentityText(pick.opponent, { upper: true })
  if (gameDate && team && opponent) {
    return `date|${gameDate}|${team}|${opponent}`
  }

  return pickRefreshIdentity(pick)
}

function applySmartSlipPortfolioCaps(
  picks: PickRow[],
  maxRows: number,
  maxPerTeamGame: number,
  maxPerGame: number,
) {
  const teamGameCounts = new Map<string, number>()
  const gameCounts = new Map<string, number>()
  const selectedPicks: PickRow[] = []

  for (const pick of picks) {
    const teamGameKey = pickPortfolioTeamGameKey(pick)
    const gameKey = pickPortfolioGameKey(pick)
    const nextTeamGameCount = (teamGameCounts.get(teamGameKey) ?? 0) + 1
    const nextGameCount = (gameCounts.get(gameKey) ?? 0) + 1

    if (nextTeamGameCount > maxPerTeamGame || nextGameCount > maxPerGame) continue

    selectedPicks.push(pick)
    teamGameCounts.set(teamGameKey, nextTeamGameCount)
    gameCounts.set(gameKey, nextGameCount)
    if (selectedPicks.length >= maxRows) break
  }

  return selectedPicks
}

function strategyLabel(value?: string | null) {
  if (!value) return 'Untracked'
  return value
    .split(/[_\s-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ')
}

function betLogRowDate(row: BetLogRow) {
  return row.bet_date || row.game_date || 'Undated'
}

function formatBetLogDate(value: string) {
  if (value === 'Undated') return value
  const parsed = new Date(`${value}T12:00:00`)
  if (Number.isNaN(parsed.getTime())) return value
  return parsed.toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

function normalizeBetLogRowsForSave(rows: BetLogRow[]) {
  return rows.map((row) => ({
    ...row,
    bet_date: safeText(row.bet_date),
    game_date: safeText(row.game_date),
    game_pk: safeText(row.game_pk),
    batter_id: safeText(row.batter_id),
    batter_name: safeText(row.batter_name),
    team: safeText(row.team),
    opponent: safeText(row.opponent),
    sportsbook: safeText(row.sportsbook),
    market: safeText(row.market || 'over_hits'),
    status: safeText(row.status || 'Pending'),
    result: safeText(row.result || 'Pending'),
    strategy_mode: safeText(row.strategy_mode || 'manual'),
    notes: safeText(row.notes),
    line: safeNumber(row.line, 0.5),
    american_odds: safeNumber(row.american_odds, 0),
    stake_units: safeNumber(row.stake_units, 0),
    stake_dollars: safeNumber(row.stake_dollars, 0),
    profit_loss_dollars: safeNumber(row.profit_loss_dollars, 0),
  }))
}

type BetLogMutationPayload = {
  summary?: BetSummary
  rows?: BetLogRow[]
}

type DashboardRefreshOptions = {
  showFullScreen?: boolean
  preservePicksOnEmpty?: boolean
}

export default function BetTrackingPage({
  picks,
  playerOptions,
  betRows,
  betSummary,
  leagueBenchmarks,
  recommendationRules,
  onRefresh,
  onBetLogSaved,
}: {
  picks: PickRow[]
  playerOptions: PlayerOption[]
  betRows: BetLogRow[]
  betSummary: BetSummary
  leagueBenchmarks?: LeagueBenchmarksPayload | null
  recommendationRules?: RecommendationRulesPayload | null
  onRefresh: (options?: DashboardRefreshOptions) => Promise<void>
  onBetLogSaved?: (payload: BetLogMutationPayload) => void
}) {
  const [selectedKeys, setSelectedKeys] = useState<string[]>([])
  const [betDate, setBetDate] = useState(getLocalDateString())
  const [notes, setNotes] = useState('')
  const [isSaving, setIsSaving] = useState(false)
  const [activeBetAction, setActiveBetAction] = useState<string | null>(null)
  const [isEditMode, setIsEditMode] = useState(false)
  const [actionMessage, setActionMessage] = useState<string | null>(null)
  const [editableBetRows, setEditableBetRows] = useState<BetLogRow[]>([])
  const [deleteIndexes, setDeleteIndexes] = useState<number[]>([])
  const [selectedPick, setSelectedPick] = useState<PickRow | null>(null)
  const [selectedBet, setSelectedBet] = useState<BetLogRow | null>(null)
  const [toast, setToast] = useState<ToastMessage | null>(null)
  const [isMobileSlipExpanded, setIsMobileSlipExpanded] = useState(false)
  const [isManualBetOpen, setIsManualBetOpen] = useState(false)
  const [pendingDeleteConfirmCount, setPendingDeleteConfirmCount] = useState<number | null>(null)
  const [manualPlayerSearch, setManualPlayerSearch] = useState('')
  const [manualOddsInput, setManualOddsInput] = useState('+100')
  const [smartSlipMode, setSmartSlipMode] = useState<SmartSlipMode>('balanced')
  const [selectedBetLogDate, setSelectedBetLogDate] = useState('')
  const [showReviewTiers, setShowReviewTiers] = useState(false)
  const [manualBet, setManualBet] = useState<BetLogRow>({
    bet_date: getLocalDateString(),
    game_date: getLocalDateString(),
    game_pk: '',
    batter_id: '',
    batter_name: '',
    team: '',
    opponent: '',
    sportsbook: '',
    market: 'over_hits',
    line: 0.5,
    american_odds: 100,
    stake_units: 1,
    stake_dollars: 10,
    status: 'Pending',
    result: 'Pending',
    profit_loss_dollars: 0,
    strategy_mode: 'manual',
    notes: '',
  })

  useEffect(() => {
    const sortedBetRows = [...betRows].sort((a, b) => {
      const dateA = new Date(a.bet_date || a.game_date || '1900-01-01').getTime()
      const dateB = new Date(b.bet_date || b.game_date || '1900-01-01').getTime()
      return dateB - dateA
    })

    // eslint-disable-next-line react-hooks/set-state-in-effect
    setEditableBetRows(sortedBetRows)
    setSelectedBetLogDate((currentDate) => {
      const dates = Array.from(new Set(sortedBetRows.map(betLogRowDate)))
      if (currentDate && dates.includes(currentDate)) {
        return currentDate
      }
      return dates[0] ?? ''
    })
    setDeleteIndexes([])
    setPendingDeleteConfirmCount(null)
    setIsEditMode(false)
  }, [betRows])

  const loggedBetKeys = useMemo(
    () =>
      new Set(
        betRows.map((bet) =>
          betMatchIdentity({
            gameDate: bet.game_date,
            batterId: bet.batter_id,
            batterName: bet.batter_name,
            team: bet.team,
            opponent: bet.opponent,
            market: bet.market,
            line: bet.line,
          }),
        ),
      ),
    [betRows],
  )

  const unloggedPickRows = useMemo(
    () =>
      picks.filter((pick) => !loggedBetKeys.has(pickBetCandidateIdentity(pick))),
    [loggedBetKeys, picks],
  )
  const visiblePicks = useMemo(
    () => dedupePickCandidates(unloggedPickRows),
    [unloggedPickRows],
  )
  const loggedPickRows = useMemo(
    () =>
      picks.filter((pick) => loggedBetKeys.has(pickBetCandidateIdentity(pick))),
    [loggedBetKeys, picks],
  )
  const loggedPicks = useMemo(
    () => dedupePickCandidates(loggedPickRows),
    [loggedPickRows],
  )

  const sortedPicks = useMemo(
    () => [...visiblePicks].sort((a, b) => (b.model_edge_pct ?? -999) - (a.model_edge_pct ?? -999)),
    [visiblePicks],
  )
  const slipCandidatePicks = useMemo(
    () => sortedPicks.filter(pickCanBeAddedToBetSlip),
    [sortedPicks],
  )
  const priceTargetPicks = useMemo(
    () =>
      sortedPicks
        .filter((pick) => !pickCanBeAddedToBetSlip(pick))
        .filter((pick) => pick.price_target || pick.radar_status || pick.recommendation_tier === 'Radar'),
    [sortedPicks],
  )
  const visiblePriceTargetPicks = useMemo(
    () => priceTargetPicks.slice(0, 6),
    [priceTargetPicks],
  )
  const officialAddablePicks = useMemo(
    () => slipCandidatePicks.filter((pick) => pick.recommendation_tier === 'Recommended'),
    [slipCandidatePicks],
  )
  const reviewTierAddablePicks = useMemo(
    () =>
      applySmartSlipPortfolioCaps(
        slipCandidatePicks.filter((pick) => pick.recommendation_tier !== 'Recommended'),
        REVIEW_TIER_ROW_LIMIT,
        2,
        4,
      ),
    [slipCandidatePicks],
  )
  const addablePicks = useMemo(
    () => showReviewTiers
      ? [...officialAddablePicks, ...reviewTierAddablePicks]
      : officialAddablePicks,
    [officialAddablePicks, reviewTierAddablePicks, showReviewTiers],
  )
  const sortedLoggedPicks = useMemo(
    () => [...loggedPicks].sort((a, b) => (b.model_edge_pct ?? -999) - (a.model_edge_pct ?? -999)),
    [loggedPicks],
  )
  const availablePickKeys = useMemo(
    () => new Set(addablePicks.filter(pickCanBeAddedToBetSlip).map((pick) => pickKey(pick))),
    [addablePicks],
  )
  const activeSelectedKeys = useMemo(
    () => selectedKeys.filter((key) => availablePickKeys.has(key)),
    [availablePickKeys, selectedKeys],
  )

  useEffect(() => {
    if (!selectedPick) return

    const latestPick = picks.find((pick) => pickRefreshIdentity(pick) === pickRefreshIdentity(selectedPick))
    if (!latestPick || latestPick === selectedPick) return
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSelectedPick(latestPick)
  }, [picks, selectedPick])

  const hiddenLoggedPickCount = loggedPicks.length
  const watchlistPickCount = slipCandidatePicks.filter((pick) => pick.recommendation_tier === 'Watchlist').length
  const radarPickCount = slipCandidatePicks.filter((pick) => pick.recommendation_tier === 'Radar').length
  const officialPickCount = officialAddablePicks.length
  const reviewSlipPickCount = watchlistPickCount + radarPickCount
  const hiddenReviewPickCount = showReviewTiers
    ? Math.max(0, reviewSlipPickCount - reviewTierAddablePicks.length) + Math.max(0, priceTargetPicks.length - visiblePriceTargetPicks.length)
    : reviewSlipPickCount + priceTargetPicks.length
  const selectedDeleteCount = deleteIndexes.length

  const selectedPickItems = addablePicks
    .map((pick) => ({ pick, key: pickKey(pick) }))
    .filter((item) => activeSelectedKeys.includes(item.key))
  const selectedPickCount = selectedPickItems.length
  const selectedStakeTotal = selectedPickItems.reduce(
    (total, item) => total + (item.pick.suggested_stake_dollars ?? 0),
    0,
  )
  const selectedUnitsTotal = selectedPickItems.reduce((total, item) => total + (item.pick.suggested_units ?? 0), 0)
  const betLogDates = useMemo(() => Array.from(new Set(editableBetRows.map(betLogRowDate))), [editableBetRows])
  const selectedBetLogDateIndex = betLogDates.indexOf(selectedBetLogDate)
  const selectedBetLogDateInputValue = selectedBetLogDate === 'Undated' ? '' : selectedBetLogDate
  const displayedBetItems = useMemo(
    () =>
      editableBetRows
        .map((bet, index) => ({ bet, index }))
        .filter((item) => betLogRowDate(item.bet) === selectedBetLogDate),
    [editableBetRows, selectedBetLogDate],
  )
  const displayedBetSummary = useMemo(
    () =>
      displayedBetItems.reduce(
        (summary, item) => ({
          count: summary.count + 1,
          pending: summary.pending + (item.bet.status === 'Pending' ? 1 : 0),
          settled: summary.settled + (item.bet.status === 'Settled' ? 1 : 0),
          profitLoss: summary.profitLoss + Number(item.bet.profit_loss_dollars ?? 0),
          exposure:
            summary.exposure +
            (item.bet.status === 'Pending' ? Number(item.bet.stake_dollars ?? 0) : 0),
        }),
        { count: 0, pending: 0, settled: 0, profitLoss: 0, exposure: 0 },
      ),
    [displayedBetItems],
  )
  const smartSlipCandidates = useMemo(() => {
    const modeConfig = {
      conservative: {
        maxRows: 2,
        minEdge: 2.0,
        minProbability: 62,
        maxImplied: null as number | null,
        includeWatchlist: false,
        maxPerTeamGame: 1,
        maxPerGame: 3,
      },
      balanced: {
        maxRows: 4,
        minEdge: 1.5,
        minProbability: 60,
        maxImplied: null as number | null,
        includeWatchlist: false,
        maxPerTeamGame: 2,
        maxPerGame: 4,
      },
      aggressive: {
        maxRows: 6,
        minEdge: 1.0,
        minProbability: 50,
        maxImplied: null as number | null,
        includeWatchlist: false,
        maxPerTeamGame: 3,
        maxPerGame: 5,
      },
    }[smartSlipMode]

    const rankedCandidates = sortedPicks
      .filter((pick) => modeConfig.includeWatchlist || pick.recommendation_tier === 'Recommended')
      .filter((pick) => (pick.model_edge_pct ?? -999) >= modeConfig.minEdge)
      .filter((pick) => (pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct ?? -999) >= modeConfig.minProbability)
      .filter((pick) => modeConfig.maxImplied === null || (pick.sportsbook_implied_probability_pct ?? 999) <= modeConfig.maxImplied)
      .filter((pick) => Number.isFinite(Number(pick.american_odds)) && Number(pick.american_odds) !== 0)
      .filter((pick) => (pick.suggested_stake_dollars ?? 0) > 0 || (pick.suggested_units ?? 0) > 0)
      .sort((a, b) => {
        const scoreA = (a.model_edge_pct ?? 0) * 2 + (a.blended_hit_probability_pct ?? a.calibrated_hit_probability_pct ?? 0)
        const scoreB = (b.model_edge_pct ?? 0) * 2 + (b.blended_hit_probability_pct ?? b.calibrated_hit_probability_pct ?? 0)
        return scoreB - scoreA
      })

    return applySmartSlipPortfolioCaps(
      rankedCandidates,
      modeConfig.maxRows,
      modeConfig.maxPerTeamGame,
      modeConfig.maxPerGame,
    )
  }, [smartSlipMode, sortedPicks])
  const smartSlipStake = smartSlipCandidates.reduce((total, pick) => total + (pick.suggested_stake_dollars ?? 0), 0)
  const smartSlipUnits = smartSlipCandidates.reduce((total, pick) => total + (pick.suggested_units ?? 0), 0)
  const smartSlipAvgEdge = smartSlipCandidates.length
    ? smartSlipCandidates.reduce((total, pick) => total + (pick.model_edge_pct ?? 0), 0) / smartSlipCandidates.length
    : null
  const filteredPlayerOptions = useMemo(() => {
    const query = manualPlayerSearch.trim().toLowerCase()
    if (!query) {
      return playerOptions.slice(0, 8)
    }

    return playerOptions
      .filter((player) =>
        `${player.batter_name} ${player.team ?? ''} ${player.opponent ?? ''}`.toLowerCase().includes(query),
      )
      .slice(0, 8)
  }, [manualPlayerSearch, playerOptions])

  function togglePick(key: string) {
    if (!availablePickKeys.has(key)) return

    setSelectedKeys((currentKeys) =>
      currentKeys.includes(key)
        ? currentKeys.filter((currentKey) => currentKey !== key && availablePickKeys.has(currentKey))
        : [...currentKeys.filter((currentKey) => availablePickKeys.has(currentKey)), key],
    )
  }

  function notesForPick(pick: PickRow) {
    const portfolioNote = pick.portfolio_warning ? `Portfolio: ${pick.portfolio_warning}` : null

    if (pick.recommendation_tier === 'Radar') {
      const radarParts = [
        `Radar: ${pick.radar_status ?? 'Watch'}`,
        pick.radar_reason,
        pick.price_target,
        portfolioNote,
      ].filter(Boolean)
      const radarNote = radarParts.join(' | ')
      return notes ? `${radarNote} | ${notes}` : radarNote
    }

    if (pick.recommendation_tier !== 'Watchlist') {
      return [portfolioNote, notes].filter(Boolean).join(' | ')
    }

    const watchlistNote = `Watchlist: ${pick.watchlist_reason ?? 'Manual review'}`
    return [watchlistNote, pick.price_target, portfolioNote, notes].filter(Boolean).join(' | ')
  }

  function modelSnapshotForPick(pick: PickRow) {
    return {
      prediction_model_variant: pick.prediction_model_variant ?? '',
      lineup_bucket_model_used: pick.lineup_bucket_model_used ?? '',
      global_calibrated_hit_probability_pct: pick.global_calibrated_hit_probability_pct ?? null,
      global_raw_hit_probability_pct: pick.global_raw_hit_probability_pct ?? null,
      calibrated_hit_probability_pct: pick.calibrated_hit_probability_pct ?? null,
      blended_hit_probability_pct: pick.blended_hit_probability_pct ?? null,
      raw_hit_probability_pct: pick.raw_hit_probability_pct ?? null,
      sportsbook_implied_probability_pct: pick.sportsbook_implied_probability_pct ?? null,
      model_edge_pct: pick.model_edge_pct ?? null,
      raw_model_edge_pct: pick.raw_model_edge_pct ?? null,
      data_quality_flag: pick.data_quality_flag ?? '',
      batting_order: pick.batting_order ?? '',
      opposing_starting_pitcher_name: pick.opposing_starting_pitcher_name ?? '',
      batter_stand: pick.batter_stand ?? '',
      matchup_batter_stand: pick.matchup_batter_stand ?? '',
      opposing_starting_pitcher_throws: pick.opposing_starting_pitcher_throws ?? '',
    }
  }

  function updateManualBet(key: keyof BetLogRow, value: string | number) {
    setManualBet((currentBet) => ({
      ...currentBet,
      [key]: value,
    }))
  }

  function selectManualPlayer(player: PlayerOption) {
    setManualPlayerSearch(player.batter_name)
    setManualBet((currentBet) => ({
      ...currentBet,
      batter_id: player.batter_id ? String(player.batter_id) : '',
      batter_name: player.batter_name,
      team: player.team ?? currentBet.team,
      opponent: player.opponent ?? currentBet.opponent,
      game_date: player.game_date ?? currentBet.game_date,
    }))
  }

  function parseAmericanOdds(value: string) {
    const trimmedValue = value.trim()
    if (!/^[-+]?\d+$/.test(trimmedValue)) {
      return null
    }

    const numericValue = Number(trimmedValue.replace(/^\+/, ''))
    return Number.isFinite(numericValue) && numericValue !== 0 ? numericValue : null
  }

  function formatAmericanOddsInput(value: number) {
    return value > 0 ? `+${value}` : String(value)
  }

  function updateManualOddsInput(value: string) {
    if (!/^[-+]?\d*$/.test(value)) {
      return
    }

    setManualOddsInput(value)
    const parsedOdds = parseAmericanOdds(value)
    if (parsedOdds !== null) {
      updateManualBet('american_odds', parsedOdds)
    }
  }

  function setManualOddsSign(sign: '+' | '-') {
    const digits = manualOddsInput.replace(/\D/g, '') || String(Math.abs(Number(manualBet.american_odds) || 100))
    updateManualOddsInput(`${sign}${digits}`)
  }

  function normalizeManualOddsInput() {
    const parsedOdds = parseAmericanOdds(manualOddsInput)
    if (parsedOdds === null) {
      setManualOddsInput(formatAmericanOddsInput(Number(manualBet.american_odds) || 100))
      return
    }

    setManualOddsInput(formatAmericanOddsInput(parsedOdds))
    updateManualBet('american_odds', parsedOdds)
  }

  function showFeedback(message: string, tone: ToastMessage['tone'] = 'info') {
    setActionMessage(message)
    setToast({ message, tone })
  }

  function applySmartSlip() {
    if (!smartSlipCandidates.length) {
      showFeedback('No unlogged picks currently fit this slip setting.', 'info')
      return
    }

    setSelectedKeys(smartSlipCandidates.map((pick) => pickKey(pick)))
    setNotes(`Smart slip: ${strategyLabel(smartSlipMode)}`)
    showFeedback(`Selected ${smartSlipCandidates.length} bets. Review them, then add them to the log.`, 'success')
  }

  async function addManualBet() {
    setIsSaving(true)
    setActiveBetAction('manual-add')
    setActionMessage(null)
    setToast(null)

    try {
      const selectedPlayer = playerOptions.find(
        (player) =>
          String(player.batter_id ?? '') === String(manualBet.batter_id ?? '') &&
          player.batter_name === manualBet.batter_name,
      )
      if (!selectedPlayer) {
        showFeedback('Choose a batter from the autocomplete list before adding a manual bet.', 'danger')
        return
      }

      const parsedOdds = parseAmericanOdds(manualOddsInput)
      if (parsedOdds === null) {
        showFeedback('Enter American odds like +100 or -125.', 'danger')
        return
      }

      if (!manualBet.bet_date || !manualBet.game_date) {
        showFeedback('Enter both the bet date and game date.', 'danger')
        return
      }

      if (!manualBet.team.trim() || !manualBet.opponent.trim() || !manualBet.sportsbook.trim()) {
        showFeedback('Enter the team, opponent, and sportsbook.', 'danger')
        return
      }

      if (Number(manualBet.line || 0) <= 0) {
        showFeedback('Manual bet line must be greater than 0.', 'danger')
        return
      }

      if (Number(manualBet.stake_units || 0) <= 0 || Number(manualBet.stake_dollars || 0) <= 0) {
        showFeedback('Units and stake dollars must be greater than 0.', 'danger')
        return
      }

      const row = {
        ...manualBet,
        batter_id: manualBet.batter_id ? String(manualBet.batter_id) : '',
        team: manualBet.team.toUpperCase(),
        opponent: manualBet.opponent.toUpperCase(),
        market: manualBet.market || 'over_hits',
        line: Number(manualBet.line || 0.5),
        american_odds: parsedOdds,
        stake_units: Number(manualBet.stake_units || 0),
        stake_dollars: Number(manualBet.stake_dollars || 0),
        status: 'Pending',
        result: 'Pending',
        profit_loss_dollars: 0,
        strategy_mode: 'manual',
      }

      const rowKey = betMatchIdentity({
        gameDate: row.game_date,
        batterId: row.batter_id,
        batterName: row.batter_name,
        team: row.team,
        opponent: row.opponent,
        market: row.market,
        line: row.line,
      })

      if (loggedBetKeys.has(rowKey)) {
        showFeedback('That manual bet is already in the bet log.', 'info')
        return
      }

      const response = await apiFetch('/api/bet-log/add', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ rows: [row] }),
      })

      if (!response.ok) {
        throw new Error(await responseErrorMessage(response, 'Manual add failed'))
      }

      const payload = (await response.json()) as BetLogMutationPayload
      onBetLogSaved?.(payload)
      showFeedback(`Added manual bet for ${row.batter_name}.`, 'success')
      setManualBet((currentBet) => ({
        ...currentBet,
        batter_id: '',
        batter_name: '',
        sportsbook: '',
        american_odds: 100,
        notes: '',
      }))
      setManualPlayerSearch('')
      setManualOddsInput('+100')
      setIsManualBetOpen(false)
      void onRefresh({ showFullScreen: false, preservePicksOnEmpty: true })
    } catch (error) {
      showFeedback(error instanceof Error ? error.message : 'Unknown manual add error', 'danger')
    } finally {
      setIsSaving(false)
      setActiveBetAction(null)
    }
  }

  async function addSelectedPicks() {
    setIsSaving(true)
    setActiveBetAction('add-picks')
    setActionMessage(null)
    setToast(null)

    try {
      const rows = addablePicks
        .map((pick) => ({ pick, key: pickKey(pick) }))
        .filter((item) => activeSelectedKeys.includes(item.key) && pickCanBeAddedToBetSlip(item.pick))
        .map(({ pick }) => ({
          bet_date: betDate,
          game_date: pick.game_date ?? '',
          game_pk: pick.game_pk ? String(pick.game_pk) : '',
          batter_id: pick.batter_id ? String(pick.batter_id) : '',
          batter_name: pick.batter_name ?? '',
          team: pick.team ?? '',
          opponent: pick.opponent ?? '',
          sportsbook: pick.sportsbook ?? '',
          market: pick.market ?? 'over_hits',
          line: safeNumber(pick.line, 0.5),
          american_odds: safeNumber(pick.american_odds, 0),
          stake_units: safeNumber(pick.suggested_units, 0),
          stake_dollars: safeNumber(pick.suggested_stake_dollars, 0),
          status: 'Pending',
          result: 'Pending',
          profit_loss_dollars: 0,
          strategy_mode:
            pick.strategy_mode ??
            (pick.recommendation_tier === 'Radar'
              ? 'radar'
              : pick.recommendation_tier === 'Watchlist'
                ? 'watchlist'
                : 'untracked'),
          ...modelSnapshotForPick(pick),
          notes: notesForPick(pick),
        }))

      if (!rows.length) {
        showFeedback('Select at least one pick first.', 'info')
        return
      }

      const existingKeys = loggedBetKeys

      const duplicateRows = rows.filter((row) =>
        existingKeys.has(
          betMatchIdentity({
            gameDate: row.game_date,
            batterId: row.batter_id,
            batterName: row.batter_name,
            team: row.team,
            opponent: row.opponent,
            market: row.market,
            line: row.line,
          }),
        ),
      )
      const rowsToAdd = rows.filter(
        (row) =>
          !existingKeys.has(
            betMatchIdentity({
              gameDate: row.game_date,
              batterId: row.batter_id,
              batterName: row.batter_name,
              team: row.team,
              opponent: row.opponent,
              market: row.market,
              line: row.line,
            }),
          ),
      )

      if (duplicateRows.length > 0 && rowsToAdd.length === 0) {
        showFeedback(`${duplicateRows.length} selected bets are already in the bet log.`, 'info')
        return
      }

      const response = await apiFetch('/api/bet-log/add', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ rows: rowsToAdd }),
      })

      if (!response.ok) {
        throw new Error(await responseErrorMessage(response, 'Add bets failed'))
      }

      const payload = (await response.json()) as BetLogMutationPayload & {
        skipped_duplicate_rows?: number
      }
      onBetLogSaved?.(payload)
      const skippedCount = Number(payload.skipped_duplicate_rows ?? 0)
      setSelectedKeys([])
      setNotes('')
      showFeedback(
        skippedCount || duplicateRows.length
          ? `Added ${rowsToAdd.length - skippedCount} open bets. ${skippedCount + duplicateRows.length} duplicates were already logged.`
          : `Added ${rowsToAdd.length} open bets.`,
        'success',
      )
      void onRefresh({ showFullScreen: false, preservePicksOnEmpty: true })
    } catch (error) {
      showFeedback(error instanceof Error ? error.message : 'Unknown add-bets error', 'danger')
    } finally {
      setIsSaving(false)
      setActiveBetAction(null)
    }
  }

  async function settlePendingBets() {
    setIsSaving(true)
    setActiveBetAction('settle')
    setActionMessage(null)
    setToast(null)

    try {
      const response = await apiFetch('/api/bet-log/settle', { method: 'POST' })

      if (!response.ok) {
        throw new Error(await responseErrorMessage(response, 'Settlement failed'))
      }

      const payload = (await response.json()) as BetLogMutationPayload
      onBetLogSaved?.(payload)
      const summary = payload.summary
      showFeedback(
        summary
          ? `Settlement complete: ${summary.settled_bets} settled, ${summary.pending_bets} still pending.`
          : 'Settlement complete.',
        'success',
      )
      void onRefresh({ showFullScreen: false, preservePicksOnEmpty: true })
    } catch (error) {
      showFeedback(error instanceof Error ? error.message : 'Unknown settlement error', 'danger')
    } finally {
      setIsSaving(false)
      setActiveBetAction(null)
    }
  }

  async function syncBankroll() {
    setIsSaving(true)
    setActiveBetAction('sync-bankroll')
    setActionMessage(null)
    setToast(null)

    try {
      const response = await apiFetch('/api/bankroll/sync-from-bets', { method: 'POST' })

      if (!response.ok) {
        throw new Error(await responseErrorMessage(response, 'Bankroll sync failed'))
      }

      showFeedback('Bankroll synced from settled bets.', 'success')
      await onRefresh()
    } catch (error) {
      showFeedback(error instanceof Error ? error.message : 'Unknown bankroll sync error', 'danger')
    } finally {
      setIsSaving(false)
      setActiveBetAction(null)
    }
  }

  function updateBetRow(index: number, key: keyof BetLogRow, value: string | number) {
    setEditableBetRows((currentRows) =>
      currentRows.map((row, rowIndex) =>
        rowIndex === index
          ? {
              ...row,
              [key]: value,
            }
          : row,
      ),
    )
  }

  function toggleDeleteIndex(index: number) {
    setPendingDeleteConfirmCount(null)
    setDeleteIndexes((currentIndexes) =>
      currentIndexes.includes(index)
        ? currentIndexes.filter((currentIndex) => currentIndex !== index)
        : [...currentIndexes, index],
    )
  }

  function resultBadgeClass(result: string) {
    const normalizedResult = String(result).toLowerCase()
    if (normalizedResult === 'win') {
      return 'status-badge ok'
    }
    if (normalizedResult === 'loss') {
      return 'status-badge danger'
    }
    if (normalizedResult === 'push/void') {
      return 'status-badge warn'
    }
    return 'status-badge'
  }

  function validateEditableBetRows(rows: BetLogRow[]) {
    for (const [index, row] of rows.entries()) {
      const rowLabel = row.batter_name || `row ${index + 1}`
      const status = String(row.status || '').trim()
      const result = String(row.result || '').trim()

      if (!row.bet_date && !row.game_date) {
        return `${rowLabel} needs either a bet date or game date.`
      }

      if (!row.batter_name || !row.team || !row.sportsbook) {
        return `${rowLabel} needs batter, team, and sportsbook values.`
      }

      if (!Number.isFinite(Number(row.american_odds)) || Number(row.american_odds) === 0) {
        return `${rowLabel} needs valid American odds.`
      }

      if (Number(row.stake_units) < 0 || Number(row.stake_dollars) < 0) {
        return `${rowLabel} cannot have negative units or stake dollars.`
      }

      if (status === 'Pending' && result !== 'Pending') {
        return `${rowLabel} is pending, so its result should also be Pending.`
      }

      if (status === 'Settled' && !['Win', 'Loss', 'Push/Void'].includes(result)) {
        return `${rowLabel} is settled, so choose Win, Loss, or Push/Void.`
      }
    }

    return null
  }

  async function saveBetLogChanges() {
    setIsSaving(true)
    setActiveBetAction('save-bet-log')
    setActionMessage(null)
    setToast(null)

    try {
      const validationMessage = validateEditableBetRows(editableBetRows)
      if (validationMessage) {
        showFeedback(validationMessage, 'danger')
        return
      }

      const response = await apiFetch('/api/bet-log', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ rows: normalizeBetLogRowsForSave(editableBetRows) }),
      })

      if (!response.ok) {
        throw new Error(await responseErrorMessage(response, 'Save bet log failed'))
      }

      const payload = (await response.json()) as BetLogMutationPayload
      onBetLogSaved?.(payload)
      showFeedback('Bet log changes saved.', 'success')
      setIsEditMode(false)
      void onRefresh({ showFullScreen: false, preservePicksOnEmpty: true })
    } catch (error) {
      showFeedback(error instanceof Error ? error.message : 'Unknown bet-log save error', 'danger')
    } finally {
      setIsSaving(false)
      setActiveBetAction(null)
    }
  }

  async function deleteSelectedBets() {
    setIsSaving(true)
    setActiveBetAction('delete-bets')
    setActionMessage(null)
    setToast(null)

    try {
      if (!deleteIndexes.length) {
        showFeedback('Select at least one bet to delete first.', 'info')
        return
      }

      if (pendingDeleteConfirmCount !== deleteIndexes.length) {
        setPendingDeleteConfirmCount(deleteIndexes.length)
        showFeedback(`Click Delete ${deleteIndexes.length} selected again to confirm. This cannot be undone.`, 'info')
        return
      }

      const rowsToKeep = normalizeBetLogRowsForSave(
        editableBetRows.filter((_, index) => !deleteIndexes.includes(index)),
      )

      const response = await apiFetch('/api/bet-log', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ rows: rowsToKeep }),
      })

      if (!response.ok) {
        throw new Error(await responseErrorMessage(response, 'Delete bets failed'))
      }

      const payload = (await response.json()) as BetLogMutationPayload
      onBetLogSaved?.(payload)
      showFeedback(`Deleted ${deleteIndexes.length} bet(s).`, 'success')
      setPendingDeleteConfirmCount(null)
      setIsEditMode(false)
      void onRefresh({ showFullScreen: false, preservePicksOnEmpty: true })
    } catch (error) {
      showFeedback(error instanceof Error ? error.message : 'Unknown delete-bets error', 'danger')
    } finally {
      setIsSaving(false)
      setActiveBetAction(null)
    }
  }

  return (
    <div
      className={[
        'bet-tracking-page',
        selectedPickCount ? 'has-mobile-slip' : '',
        selectedPickCount && isMobileSlipExpanded ? 'has-expanded-mobile-slip' : '',
      ].filter(Boolean).join(' ')}
    >
      <section className="metric-grid">
        <MetricCard label="Logged Bets" value={betSummary.logged_bets} icon={<ReceiptText size={22} />} tone="neutral" />
        <MetricCard label="Open Bets" value={betSummary.pending_bets} icon={<Activity size={22} />} tone="amber" />
        <MetricCard label="Pending Exposure" value={formatCurrency(betSummary.pending_exposure)} icon={<CircleDollarSign size={22} />} tone="amber" />
        <MetricCard label="Settled P/L" value={formatCurrency(betSummary.settled_profit_loss)} icon={<TrendingUp size={22} />} tone="green" />
      </section>
      <ToastStack toast={toast} onDismiss={() => setToast(null)} />

      <section className="panel smart-slip-panel">
        <div className="panel-header">
          <div>
            <h2>Smart Bet Slip Builder</h2>
            <p>Choose a preset to select a clean group of unlogged picks, then review before adding them.</p>
          </div>
          <button className="primary-button" onClick={applySmartSlip} type="button" disabled={!smartSlipCandidates.length}>
            <Check size={16} />
            Build slip
          </button>
        </div>

        <div className="smart-slip-layout">
          <div className="segmented-control smart-slip-modes" role="tablist" aria-label="Smart slip mode">
            {(['conservative', 'balanced', 'aggressive'] as SmartSlipMode[]).map((mode) => (
              <button
                key={mode}
                className={smartSlipMode === mode ? 'segmented-button is-active' : 'segmented-button'}
                onClick={() => setSmartSlipMode(mode)}
                role="tab"
                aria-controls="smart-slip-panel"
                aria-selected={smartSlipMode === mode}
                id={`smart-slip-tab-${mode}`}
                tabIndex={smartSlipMode === mode ? 0 : -1}
                type="button"
              >
                {strategyLabel(mode)}
              </button>
            ))}
          </div>
          <div className="smart-slip-summary">
            <div>
              <span>Picks</span>
              <strong>{smartSlipCandidates.length}</strong>
            </div>
            <div>
              <span>Units</span>
              <strong>{smartSlipUnits.toFixed(2)}</strong>
            </div>
            <div>
              <span>Stake</span>
              <strong>{formatCurrency(smartSlipStake)}</strong>
            </div>
            <div>
              <span>Avg edge</span>
              <strong>{formatPercent(smartSlipAvgEdge)}</strong>
            </div>
          </div>
        </div>

        <div id="smart-slip-panel" role="tabpanel" aria-labelledby={`smart-slip-tab-${smartSlipMode}`}>
          {smartSlipCandidates.length ? (
            <div className="smart-slip-picks">
              {smartSlipCandidates.map((pick) => (
                <button className="smart-slip-pick" key={pickKey(pick)} onClick={() => setSelectedPick(pick)} type="button">
                  <PlayerIdentity playerId={pick.batter_id} name={pick.batter_name} />
                  <span>{pick.sportsbook ?? 'Book TBD'} {formatOdds(pick.american_odds)}</span>
                  <strong>{formatPercent(pick.model_edge_pct)}</strong>
                </button>
              ))}
            </div>
          ) : (
            <p className="muted">No unlogged picks currently fit this slip setting.</p>
          )}
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Add Bets from Picks</h2>
            <p className="muted-copy">
              Official plays are ready to bet. Expand the review shortlist for borderline rows.
              {officialPickCount ? ` ${officialPickCount} official plays.` : ''}
              {hiddenReviewPickCount ? ` ${hiddenReviewPickCount} rows in review.` : ''}
              {hiddenLoggedPickCount ? ` ${hiddenLoggedPickCount} already logged.` : ''}
            </p>
          </div>
          {watchlistPickCount + radarPickCount + priceTargetPicks.length > 0 ? (
            <button
              className="primary-button compact-button"
              onClick={() => setShowReviewTiers((current) => !current)}
              type="button"
            >
              {showReviewTiers ? 'Hide review tiers' : 'Show review shortlist'}
            </button>
          ) : null}
        </div>

        <div className="filter-grid bet-entry-controls">
          <label className="filter-control">
            <span>Bet date</span>
            <input value={betDate} onChange={(event) => setBetDate(event.target.value)} type="date" />
          </label>
          <label className="filter-control wide-control">
            <span>Notes for selected bets</span>
            <input value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Optional notes" />
          </label>
          <button
            className="primary-button add-selected-button"
            onClick={addSelectedPicks}
            disabled={isSaving || selectedPickCount === 0}
          >
            <Plus size={16} />
            {activeBetAction === 'add-picks'
              ? 'Adding selected...'
              : selectedPickCount > 0
                ? `Add ${selectedPickCount} selected`
                : 'Select picks to add'}
          </button>
          <button
            className="secondary-button add-selected-button"
            onClick={() => setIsManualBetOpen((current) => !current)}
            type="button"
          >
            {isManualBetOpen ? <X size={16} /> : <Plus size={16} />}
            {isManualBetOpen ? 'Close manual bet' : 'Manual bet'}
          </button>
        </div>

        {actionMessage ? <p className="action-message">{actionMessage}</p> : null}

        {selectedPickItems.length ? (
          <div className="selected-slip-strip" aria-label="Selected bet slip">
            <div>
              <strong>{selectedPickCount} selected</strong>
              <span>{selectedUnitsTotal.toFixed(2)}u · {formatCurrency(selectedStakeTotal)}</span>
            </div>
            <div className="selected-slip-chip-list">
              {selectedPickItems.map(({ pick, key }) => (
                <button
                  className="selected-slip-chip"
                  key={key}
                  onClick={() => togglePick(key)}
                  type="button"
                  aria-label={`Remove ${pick.batter_name || 'pick'} from selected bets`}
                >
                  <PlayerIdentity playerId={pick.batter_id} name={pick.batter_name} />
                  <span>{pick.suggested_units?.toFixed(2) ?? '0.00'}u</span>
                  <X size={14} />
                </button>
              ))}
            </div>
          </div>
        ) : null}

        {isManualBetOpen ? (
          <div className="manual-bet-panel">
            <div>
              <strong>Manual Bet</strong>
              <p>Use this for a bet you placed outside the current pick list.</p>
            </div>
            <div className="filter-grid manual-bet-grid">
              <label className="filter-control manual-player-control">
                <span>Batter</span>
                <input
                  value={manualPlayerSearch}
                  onChange={(event) => {
                    const value = event.target.value
                    setManualPlayerSearch(value)
                    setManualBet((currentBet) => ({
                      ...currentBet,
                      batter_id: '',
                      batter_name: value,
                    }))
                  }}
                  placeholder="Search player"
                  autoComplete="off"
                />
                {manualPlayerSearch && !(manualBet.batter_id && manualPlayerSearch === manualBet.batter_name) ? (
                  <div className="player-autocomplete-list">
                    {filteredPlayerOptions.length ? (
                      filteredPlayerOptions.map((player) => (
                        <button
                          className="player-autocomplete-option"
                          key={`${player.batter_id}-${player.batter_name}`}
                          onClick={() => selectManualPlayer(player)}
                          type="button"
                        >
                          <PlayerIdentity playerId={player.batter_id} name={player.batter_name} />
                          <span>{player.team ?? 'Team'} vs {player.opponent ?? 'Opponent'}</span>
                        </button>
                      ))
                    ) : (
                      <span className="player-autocomplete-empty">No players found</span>
                    )}
                  </div>
                ) : null}
              </label>
              <div className="manual-selected-player">
                <PlayerHeadshot playerId={manualBet.batter_id} name={manualBet.batter_name} size="md" />
                <div>
                  <strong>{manualBet.batter_id ? manualBet.batter_name : 'Select a player'}</strong>
                  <span>{manualBet.team || 'Team'} vs {manualBet.opponent || 'Opponent'}</span>
                </div>
              </div>
              <label className="filter-control">
                <span>Bet date</span>
                <input value={manualBet.bet_date} onChange={(event) => updateManualBet('bet_date', event.target.value)} type="date" />
              </label>
              <label className="filter-control">
                <span>Game date</span>
                <input value={manualBet.game_date} onChange={(event) => updateManualBet('game_date', event.target.value)} type="date" />
              </label>
              <label className="filter-control">
                <span>Team</span>
                <input value={manualBet.team} onChange={(event) => updateManualBet('team', event.target.value)} placeholder="TB" />
              </label>
              <label className="filter-control">
                <span>Opponent</span>
                <input value={manualBet.opponent} onChange={(event) => updateManualBet('opponent', event.target.value)} placeholder="SF" />
              </label>
              <label className="filter-control">
                <span>Sportsbook</span>
                <input value={manualBet.sportsbook} onChange={(event) => updateManualBet('sportsbook', event.target.value)} placeholder="betmgm" />
              </label>
              <label className="filter-control">
                <span>Odds</span>
                <div className="odds-input-row">
                  <div className="segmented-control odds-sign-toggle" aria-label="Odds sign">
                    <button
                      className={manualOddsInput.trim().startsWith('-') ? 'segmented-button odds-sign-button' : 'segmented-button odds-sign-button is-active'}
                      onClick={() => setManualOddsSign('+')}
                      onMouseDown={(event) => event.preventDefault()}
                      type="button"
                    >
                      +
                    </button>
                    <button
                      className={manualOddsInput.trim().startsWith('-') ? 'segmented-button odds-sign-button is-active' : 'segmented-button odds-sign-button'}
                      onClick={() => setManualOddsSign('-')}
                      onMouseDown={(event) => event.preventDefault()}
                      type="button"
                    >
                      -
                    </button>
                  </div>
                  <input
                    autoCapitalize="off"
                    autoComplete="off"
                    autoCorrect="off"
                    className="manual-odds-input"
                    inputMode="text"
                    onBlur={normalizeManualOddsInput}
                    onChange={(event) => updateManualOddsInput(event.target.value)}
                    pattern="[-+]?[0-9]*"
                    placeholder="+100"
                    spellCheck={false}
                    type="text"
                    value={manualOddsInput}
                  />
                </div>
              </label>
              <label className="filter-control">
                <span>Line</span>
                <input value={manualBet.line} onChange={(event) => updateManualBet('line', Number(event.target.value))} type="number" step="0.5" />
              </label>
              <label className="filter-control">
                <span>Units</span>
                <input value={manualBet.stake_units} onChange={(event) => updateManualBet('stake_units', Number(event.target.value))} type="number" step="0.25" />
              </label>
              <label className="filter-control">
                <span>Stake $</span>
                <input value={manualBet.stake_dollars} onChange={(event) => updateManualBet('stake_dollars', Number(event.target.value))} type="number" step="0.01" />
              </label>
              <label className="filter-control wide-control">
                <span>Notes</span>
                <input value={manualBet.notes} onChange={(event) => updateManualBet('notes', event.target.value)} placeholder="Optional notes" />
              </label>
              <button className="secondary-button add-selected-button" onClick={addManualBet} disabled={isSaving}>
                <Plus size={16} />
                {activeBetAction === 'manual-add' ? 'Adding manual bet...' : 'Add manual bet'}
              </button>
            </div>
          </div>
        ) : null}

        {sortedLoggedPicks.length ? (
          <div className="already-logged-panel">
            <div>
              <strong>Already Logged</strong>
              <p>These picks are already in your bet log and cannot be added again.</p>
            </div>
            <div className="already-logged-list">
              {sortedLoggedPicks.map((pick, index) => (
                <div className="already-logged-item" key={`${pick.batter_name}-${pick.sportsbook}-logged-${index}`}>
                  <PlayerIdentity playerId={pick.batter_id} name={pick.batter_name} />
                  <span>{pick.sportsbook ?? 'Book'} {formatOdds(pick.american_odds)}</span>
                  <span className="status-badge ok">In bet log</span>
                </div>
              ))}
            </div>
          </div>
        ) : null}

        {showReviewTiers && priceTargetPicks.length ? (
          <div className="price-target-review-panel">
            <div>
              <strong>Price Targets</strong>
              <p>Useful to monitor, but not sized as bets yet. Open one for context or use Manual Bet if the price becomes playable.</p>
            </div>
            <div className="price-target-review-list">
              {visiblePriceTargetPicks.map((pick, index) => (
                <button
                  className="price-target-review-row"
                  key={`${pick.batter_id ?? pick.batter_name}-${pick.team}-${pick.sportsbook}-${index}`}
                  onClick={() => setSelectedPick(pick)}
                  type="button"
                >
                  <PlayerIdentity playerId={pick.batter_id} name={pick.batter_name} />
                  <span className="price-target-review-matchup">
                    <TeamBadge team={pick.team} />
                    <span>vs</span>
                    <TeamBadge team={pick.opponent} />
                  </span>
                  <strong>{formatOdds(pick.american_odds)}</strong>
                  <span>{pick.price_target ?? pick.radar_reason ?? 'Watch price'}</span>
                </button>
              ))}
            </div>
            {priceTargetPicks.length > visiblePriceTargetPicks.length ? (
              <p className="price-target-review-more">
                Showing the top {visiblePriceTargetPicks.length} of {priceTargetPicks.length}. The full target list lives on Recommended Picks.
              </p>
            ) : null}
          </div>
        ) : null}

        <div
          className={[
            'mobile-pick-selector',
            selectedPickCount ? 'has-active-slip' : '',
            isMobileSlipExpanded ? 'has-expanded-slip' : '',
          ].filter(Boolean).join(' ')}
          aria-label="Recommended picks mobile selector"
        >
          {addablePicks.length ? (
            addablePicks.map((pick) => {
              const key = pickKey(pick)
              const isSelected = activeSelectedKeys.includes(key)
              const confidence = getPickConfidence(pick)
              return (
                <article className={isSelected ? 'mobile-pick-row is-selected' : 'mobile-pick-row'} key={key}>
                  <button
                    className="mobile-pick-toggle"
                    onClick={() => togglePick(key)}
                    type="button"
                    aria-label={`${isSelected ? 'Remove' : 'Add'} ${pick.batter_name ?? 'pick'}`}
                    aria-pressed={isSelected}
                  >
                    {isSelected ? <Check size={17} /> : <Plus size={17} />}
                  </button>

                  <div className="mobile-pick-main">
                    <div className="mobile-pick-topline">
                      <div className="mobile-pick-player">
                        <PlayerHeadshot playerId={pick.batter_id} name={pick.batter_name} size="md" />
                        <div>
                          <h3>{pick.batter_name ?? 'Unknown batter'}</h3>
                          <p className="mobile-pick-market">
                            Over {pick.line ?? 0.5} hits
                            {pick.recommendation_tier === 'Watchlist' ? ' · Watchlist' : ''}
                            {pick.recommendation_tier === 'Radar' ? ` · Radar: ${pick.radar_status ?? 'Watch'}` : ''}
                          </p>
                        </div>
                      </div>
                      <span className="pill pill-green">Blend Edge {formatPercent(pick.model_edge_pct)}</span>
                    </div>

                    <div className="mobile-pick-matchup">
                      <TeamBadge team={pick.team} />
                      <span>vs</span>
                      <TeamBadge team={pick.opponent} />
                      {pick.batting_order ? <span className="mobile-pick-order">#{pick.batting_order}</span> : null}
                    </div>

                    <div className="mobile-pick-meta">
                      <span className={confidence.className}>{confidence.label}</span>
                      {pick.recommendation_tier === 'Watchlist' ? <span>Review only</span> : null}
                      {pick.recommendation_tier === 'Radar' ? <span>{pick.price_target ?? 'Radar row'}</span> : null}
                      {pick.recommendation_tier !== 'Radar' && pick.price_target ? <span>{pick.price_target}</span> : null}
                      <span>{pick.sportsbook ?? 'Book'} {formatOdds(pick.american_odds)}</span>
                      <span>{pick.suggested_units?.toFixed(2) ?? '0.00'}u</span>
                      <span>{formatCurrency(pick.suggested_stake_dollars)}</span>
                    </div>
                    <div className="mobile-pick-row-actions">
                      <button className="secondary-button compact-button mobile-pick-details" onClick={() => setSelectedPick(pick)}>
                        Details
                      </button>
                      {isSelected ? (
                        <button className="secondary-button compact-button mobile-pick-remove-inline" onClick={() => togglePick(key)} type="button">
                          <X size={14} />
                          Remove
                        </button>
                      ) : null}
                    </div>
                  </div>
                </article>
              )
            })
          ) : (
            <EmptyState
              title="No picks to add"
              body={
                picks.length
                  ? hiddenReviewPickCount
                    ? 'Only review-only rows are left hidden. Show review tiers if you intentionally want to log a watchlist or radar bet.'
                    : showReviewTiers && priceTargetPicks.length
                      ? 'No sized review bets are available. Price targets are listed below for monitoring.'
                    : 'All current picks are already in the bet log. Use Manual Bet for anything you placed outside this list.'
                  : 'Generate picks after lineups and odds are ready, then available bets will appear here.'
              }
            />
          )}

          <div className={selectedPickCount ? 'mobile-bet-slip is-active' : 'mobile-bet-slip'} aria-live="polite">
            <div className="mobile-bet-slip-summary">
              <div>
                <span className="mobile-bet-slip-label">Bet slip</span>
                <strong>{selectedPickCount} selected</strong>
                <p>
                  {selectedUnitsTotal.toFixed(2)}u · {formatCurrency(selectedStakeTotal)}
                </p>
              </div>
              <div className="mobile-bet-slip-summary-actions">
                {selectedPickCount > 0 ? (
                  <button
                    className="secondary-button compact-button mobile-bet-slip-clear"
                    onClick={() => setSelectedKeys([])}
                    type="button"
                  >
                    Clear
                  </button>
                ) : null}
                <button
                  className="secondary-button compact-button"
                  onClick={() => setIsMobileSlipExpanded((current) => !current)}
                  disabled={selectedPickCount === 0}
                  type="button"
                >
                  {isMobileSlipExpanded ? 'Hide' : 'Review'}
                </button>
              </div>
            </div>
            {isMobileSlipExpanded && selectedPickItems.length ? (
              <div className="mobile-slip-preview">
                {selectedPickItems.map(({ pick, key }) => (
                  <div className="mobile-slip-preview-row" key={key}>
                    <PlayerIdentity playerId={pick.batter_id} name={pick.batter_name} />
                    <span className="mobile-slip-preview-stake">{pick.suggested_units?.toFixed(2) ?? '0.00'}u</span>
                    <button
                      aria-label={`Remove ${pick.batter_name || 'pick'} from bet slip`}
                      className="mobile-slip-remove"
                      onClick={() => togglePick(key)}
                      type="button"
                    >
                      <X size={15} />
                    </button>
                  </div>
                ))}
              </div>
            ) : null}
            <div className="mobile-bet-slip-actions">
              <button
                className="primary-button mobile-bet-slip-button"
                onClick={addSelectedPicks}
                disabled={isSaving || selectedPickCount === 0}
              >
                <Plus size={16} />
                {activeBetAction === 'add-picks' ? 'Adding...' : `Add ${selectedPickCount || ''}`.trim()}
              </button>
            </div>
          </div>
        </div>

        {addablePicks.length ? (
          <div className="pick-board-list desktop-pick-table">
            {addablePicks.map((pick) => {
              const key = pickKey(pick)
              const isSelected = activeSelectedKeys.includes(key)
              const confidence = getPickConfidence(pick)
              return (
                <article
                  className={`pick-board-row ${isSelected ? 'is-selected' : ''}`}
                  key={key}
                  onClick={() => togglePick(key)}
                  style={{ cursor: 'pointer', border: isSelected ? '2px solid var(--brand-primary)' : undefined }}
                >
                  <div className="pick-board-player">
                    <PlayerHeadshot playerId={pick.batter_id} name={pick.batter_name} size="md" />
                    <div>
                      <div className="pick-board-name-row">
                        <h3>{pick.batter_name ?? 'Unknown batter'}</h3>
                        {pick.recommendation_tier === 'Watchlist' ? (
                          <span className="status-badge warn">Watchlist</span>
                        ) : pick.recommendation_tier === 'Radar' ? (
                          <span className="status-badge">Radar</span>
                        ) : (
                          <span className="status-badge ok">Recommended</span>
                        )}
                      </div>
                      <div className="pick-board-matchup">
                        <TeamBadge team={pick.team} />
                        <span>vs</span>
                        <TeamBadge team={pick.opponent} />
                      </div>
                    </div>
                  </div>

                  <div className="pick-board-price">
                    <span>{pick.sportsbook ?? 'Unknown book'}</span>
                    <strong>{formatOdds(pick.american_odds)}</strong>
                    <small>{pick.suggested_units?.toFixed(2) ?? '0.00'}u · {formatCurrency(pick.suggested_stake_dollars)}</small>
                  </div>

                  <div className="pick-board-metrics">
                    <div>
                      <span>Confidence</span>
                      <strong className={`pill ${confidence.className}`}>{confidence.label}</strong>
                    </div>
                    <div>
                      <span>Edge</span>
                      <strong className={edgeBadgeClass(pick.model_edge_pct)}>
                        {formatPercent(pick.model_edge_pct)}
                      </strong>
                    </div>
                  </div>

                  <div className="pick-board-actions">
                    <button
                      className={isSelected ? 'primary-button compact-button' : 'secondary-button compact-button'}
                      type="button"
                    >
                      {isSelected ? <Check size={16} /> : <Plus size={16} />}
                      {isSelected ? 'Selected' : 'Select'}
                    </button>
                    <button
                      aria-label={`Open pick details for ${pick.batter_name || 'pick'}`}
                      className="secondary-button compact-button icon-button row-action-button"
                      onClick={(event) => {
                        event.stopPropagation()
                        setSelectedPick(pick)
                      }}
                      title="Details"
                      type="button"
                    >
                      <MoreVertical size={17} />
                    </button>
                  </div>
                </article>
              )
            })}
          </div>
        ) : (
          <div className="desktop-pick-empty">
            <EmptyState
              title="No sized bets to add"
              body={
                showReviewTiers && priceTargetPicks.length
                  ? 'Price targets are summarized above. They are not sized as bet-slip rows until the price is playable.'
                  : 'All current picks are already logged, hidden by review settings, or waiting on a refreshed board.'
              }
            />
          </div>
        )}
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Bet Log</h2>
            <p>Your saved bets, settlement status, stake, and profit/loss.</p>
          </div>

          <div className="button-row">
            <button
              className="secondary-button"
              onClick={settlePendingBets}
              disabled={isSaving || isEditMode || betSummary.pending_bets === 0}
            >
              <ReceiptText size={16} />
              {isSaving
                ? activeBetAction === 'settle'
                  ? 'Settling...'
                  : 'Working...'
                : betSummary.pending_bets === 0
                  ? 'No open bets'
                  : `Settle ${betSummary.pending_bets} open`}
            </button>
            <button className="secondary-button" onClick={syncBankroll} disabled={isSaving || isEditMode}>
              <RefreshCw className={activeBetAction === 'sync-bankroll' ? 'spin-icon-small' : undefined} size={16} />
              {activeBetAction === 'sync-bankroll' ? 'Syncing...' : 'Sync bankroll'}
            </button>
            <button
              className="secondary-button"
              onClick={() => {
                setIsEditMode((current) => {
                  const next = !current
                  if (!next) {
                    const sortedBetRows = [...betRows].sort((a, b) => {
                      const dateA = new Date(a.bet_date || a.game_date || '1900-01-01').getTime()
                      const dateB = new Date(b.bet_date || b.game_date || '1900-01-01').getTime()
                      return dateB - dateA
                    })
                    setEditableBetRows(sortedBetRows)
                    setDeleteIndexes([])
                    setActionMessage('Editing canceled.')
                  }
                  return next
                })
              }}
              disabled={isSaving}
            >
              {isEditMode ? <X size={16} /> : <Pencil size={16} />}
              {isEditMode ? 'Cancel editing' : 'Edit bet log'}
            </button>
          </div>
        </div>

        {editableBetRows.length ? (
          <>
            {isEditMode ? (
              <div className="button-row bet-log-actions">
                <button className="primary-button" onClick={saveBetLogChanges} disabled={isSaving}>
                  <Save size={16} />
                  {activeBetAction === 'save-bet-log' ? 'Saving...' : 'Save bet log changes'}
                </button>
                <button
                  className="danger-button"
                  onClick={deleteSelectedBets}
                  disabled={isSaving || selectedDeleteCount === 0}
                >
                  <Trash2 size={16} />
                  {selectedDeleteCount > 0
                    ? pendingDeleteConfirmCount === selectedDeleteCount
                      ? `Confirm delete ${selectedDeleteCount}`
                      : `Delete ${selectedDeleteCount} selected`
                    : 'Select bets to delete'}
                </button>
              </div>
            ) : null}

            <div className="bet-log-date-pager">
              <div>
                <span className="label-text">Showing</span>
                <strong>{selectedBetLogDate ? formatBetLogDate(selectedBetLogDate) : 'No date selected'}</strong>
                <p>
                  {displayedBetSummary.count} bet{displayedBetSummary.count === 1 ? '' : 's'} ·{' '}
                  {displayedBetSummary.pending} open · {formatCurrency(displayedBetSummary.profitLoss)} P/L
                  {displayedBetSummary.exposure > 0 ? ` · ${formatCurrency(displayedBetSummary.exposure)} exposed` : ''}
                </p>
              </div>
              <div className="bet-log-date-controls">
                <button
                  aria-label="Show older bet date"
                  className="secondary-button compact-button icon-button date-nav-button"
                  disabled={selectedBetLogDateIndex >= betLogDates.length - 1 || selectedBetLogDateIndex === -1}
                  onClick={() => setSelectedBetLogDate(betLogDates[selectedBetLogDateIndex + 1])}
                  title="Older"
                  type="button"
                >
                  <ChevronLeft size={16} />
                </button>
                <input
                  aria-label="Bet log date"
                  className="bet-log-date-input"
                  max={betLogDates[0] === 'Undated' ? undefined : betLogDates[0]}
                  min={betLogDates.at(-1) === 'Undated' ? undefined : betLogDates.at(-1)}
                  onChange={(event) => setSelectedBetLogDate(event.target.value)}
                  type="date"
                  value={selectedBetLogDateInputValue}
                />
                <button
                  aria-label="Show newer bet date"
                  className="secondary-button compact-button icon-button date-nav-button"
                  disabled={selectedBetLogDateIndex <= 0}
                  onClick={() => setSelectedBetLogDate(betLogDates[selectedBetLogDateIndex - 1])}
                  title="Newer"
                  type="button"
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>

            <div className={`table-card raw-table-card bet-log-table-card ${isEditMode ? '' : 'is-compact-log'}`}>
              <table>
                {!isEditMode ? (
                  <colgroup>
                    <col className="bet-log-col-batter" />
                    <col className="bet-log-col-team" />
                    <col className="bet-log-col-strategy" />
                    <col className="bet-log-col-book" />
                    <col className="bet-log-col-odds" />
                    <col className="bet-log-col-units" />
                    <col className="bet-log-col-stake" />
                    <col className="bet-log-col-status" />
                    <col className="bet-log-col-result" />
                    <col className="bet-log-col-pl" />
                    <col className="bet-log-col-action" />
                  </colgroup>
                ) : null}
                <thead>
                  <tr>
                    {isEditMode ? <th style={{ width: '40px' }}>Delete</th> : null}
                    <th>Batter</th>
                    <th style={{ width: isEditMode ? '50px' : 'auto' }}>Team</th>
                    <th style={{ width: isEditMode ? '110px' : 'auto' }}>Strategy</th>
                    {!isEditMode ? <th>Book</th> : null}
                    <th style={{ width: isEditMode ? '70px' : 'auto' }}>Odds</th>
                    <th style={{ width: isEditMode ? '70px' : 'auto' }}>Units</th>
                    <th style={{ width: isEditMode ? '85px' : 'auto' }}>Stake $</th>
                    <th style={{ width: isEditMode ? '130px' : 'auto' }}>Status</th>
                    <th style={{ width: isEditMode ? '130px' : 'auto' }}>Result</th>
                    <th style={{ width: isEditMode ? '80px' : 'auto' }}>P/L</th>
                    {!isEditMode ? <th aria-label="Actions" className="row-action-column" /> : null}
                  </tr>
                </thead>
                <tbody>
                  {displayedBetItems.map(({ bet, index }) => (
                    <tr key={`${bet.batter_name}-${bet.bet_date}-${index}`}>
                      {isEditMode ? (
                        <td data-label="Delete">
                          <input
                            checked={deleteIndexes.includes(index)}
                            onChange={() => toggleDeleteIndex(index)}
                            type="checkbox"
                          />
                        </td>
                      ) : null}
                      <td data-label="Batter"><PlayerIdentity playerId={bet.batter_id} name={bet.batter_name} /></td>
                      <td data-label="Team"><TeamBadge team={bet.team} /></td>
                      <td data-label="Strategy">
                        {isEditMode ? (
                          <select
                            className="table-input"
                            value={bet.strategy_mode ?? 'untracked'}
                            onChange={(event) => updateBetRow(index, 'strategy_mode', event.target.value)}
                          >
                            <option value="balanced">Balanced</option>
                            <option value="selective">Selective</option>
                            <option value="aggressive">Aggressive</option>
                            <option value="custom">Custom</option>
                            <option value="watchlist">Watchlist</option>
                            <option value="radar">Radar</option>
                            <option value="manual">Manual</option>
                            <option value="untracked">Untracked</option>
                          </select>
                        ) : (
                          <span className="status-badge">{strategyLabel(bet.strategy_mode)}</span>
                        )}
                      </td>
                      {!isEditMode ? <td data-label="Book">{bet.sportsbook}</td> : null}
                      <td data-label="Odds">
                        {isEditMode ? (
                          <input
                            className="table-input small-input"
                            type="number"
                            value={Number(bet.american_odds)}
                            onChange={(event) => updateBetRow(index, 'american_odds', Number(event.target.value))}
                          />
                        ) : (
                          formatOdds(bet.american_odds)
                        )}
                      </td>
                      <td data-label="Units">
                        {isEditMode ? (
                          <input
                            className="table-input small-input"
                            type="number"
                            step="0.25"
                            value={Number(bet.stake_units)}
                            onChange={(event) => updateBetRow(index, 'stake_units', Number(event.target.value))}
                          />
                        ) : (
                          Number(bet.stake_units).toFixed(2)
                        )}
                      </td>
                      <td data-label="Stake $">
                        {isEditMode ? (
                          <input
                            className="table-input small-input"
                            type="number"
                            step="1"
                            value={Math.round(Number(bet.stake_dollars) * 100) / 100}
                            onChange={(event) => updateBetRow(index, 'stake_dollars', Number(event.target.value))}
                          />
                        ) : (
                          formatCurrency(Number(bet.stake_dollars))
                        )}
                      </td>
                      <td data-label="Status">
                        {isEditMode ? (
                          <select
                            className="table-input"
                            value={bet.status}
                            onChange={(event) => updateBetRow(index, 'status', event.target.value)}
                          >
                            <option value="Pending">Pending</option>
                            <option value="Settled">Settled</option>
                          </select>
                        ) : (
                          <span className={bet.status === 'Settled' ? 'status-badge ok' : 'status-badge warn'}>
                            {bet.status}
                          </span>
                        )}
                      </td>
                      <td data-label="Result">
                        {isEditMode ? (
                          <select
                            className="table-input"
                            value={bet.result}
                            onChange={(event) => updateBetRow(index, 'result', event.target.value)}
                          >
                            <option value="Pending">Pending</option>
                            <option value="Win">Win</option>
                            <option value="Loss">Loss</option>
                            <option value="Push/Void">Push/Void</option>
                          </select>
                        ) : (
                          <span className={resultBadgeClass(bet.result)}>{bet.result}</span>
                        )}
                      </td>
                      <td data-label="P/L">{formatCurrency(Number(bet.profit_loss_dollars))}</td>
                      {!isEditMode ? (
                        <td className="row-action-cell" data-label="Details">
                          <button
                            aria-label={`Open bet details for ${bet.batter_name || 'bet'}`}
                            className="secondary-button compact-button icon-button row-action-button"
                            onClick={() => setSelectedBet(bet)}
                            title="Details"
                          >
                            <MoreVertical size={17} />
                            <span className="row-action-label">Details</span>
                          </button>
                        </td>
                      ) : null}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <EmptyState
            title="No bets logged yet"
            body="Select recommended picks above and add them to start tracking open bets and bankroll exposure."
          />
        )}
      </section>
      <PickDetailDrawer
        pick={selectedPick}
        leagueBenchmarks={leagueBenchmarks}
        recommendationRules={recommendationRules}
        onClose={() => setSelectedPick(null)}
      />
      <BetDetailDrawer bet={selectedBet} onClose={() => setSelectedBet(null)} />
    </div>
  )
}
