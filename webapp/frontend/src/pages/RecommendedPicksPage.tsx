

import { useEffect, useMemo, useState } from 'react'
import { Activity, BarChart3, CalendarDays, Clock3, RefreshCw, RotateCcw, ShieldCheck, Table2, Target } from 'lucide-react'
import EmptyState from '../components/EmptyState'
import MetricCard from '../components/MetricCard'
import PickDetailDrawer from '../components/PickDetailDrawer'
import PlayerHeadshot from '../components/PlayerHeadshot'
import PlayerIdentity from '../components/PlayerIdentity'
import TeamBadge from '../components/TeamBadge'
import ToastStack, { type ToastMessage } from '../components/ToastStack'
import { apiFetch } from '../lib/api'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import { radarTargetToPickRow } from '../lib/pickRows'
import type {
  DashboardPreferences,
  LeagueBenchmarksPayload,
  PageKey,
  PickBoardExplainer,
  PickBoardScanStatus,
  PickRadarRow,
  PickRow,
  RecommendationRulesPayload,
} from '../types/dashboard'

function pickProbability(pick: PickRow) {
  return pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct
}

function edgeBadgeClass(edgePct: number | null | undefined) {
  const edge = edgePct ?? -999;
  if (edge > 5) return 'edge-badge edge-high';
  if (edge >= 2) return 'edge-badge edge-medium';
  return 'edge-badge edge-low';
}

function radarStatusClass(status?: string) {
  if (status === 'Green light') return 'status-badge ok'
  if (status === 'Wait for price') return 'status-badge warn'
  return 'status-badge'
}

function rowKey(pick: PickRow) {
  return [
    pick.pick_key,
    pick.batter_id,
    pick.batter_name,
    pick.team,
    pick.opponent,
    pick.sportsbook,
    pick.american_odds,
    pick.market,
    pick.line,
  ]
    .filter((part) => part !== undefined && part !== null && part !== '')
    .join('|')
}

function rowRefreshKey(pick: PickRow) {
  return [
    pick.game_date,
    pick.batter_id || pick.batter_name,
    pick.team,
    pick.opponent,
    pick.sportsbook,
    pick.market,
    pick.line,
  ]
    .filter((part) => part !== undefined && part !== null && part !== '')
    .join('|')
}

function pickBoardContextKey(pick: PickRow) {
  const lineValue = Number(pick.line)
  const lineKey = Number.isFinite(lineValue) ? lineValue.toFixed(2) : String(pick.line ?? '').trim()

  return [
    pick.game_date ?? '',
    pick.batter_id ?? String(pick.batter_name ?? '').trim().toLowerCase(),
    String(pick.team ?? '').trim().toUpperCase(),
    String(pick.opponent ?? '').trim().toUpperCase(),
    String(pick.market ?? 'over_hits').trim().toLowerCase(),
    lineKey,
  ].join('|')
}

function pickBoardContextSet(rows: PickRow[]) {
  return new Set(rows.map((pick) => pickBoardContextKey(pick)))
}

function filterLowerTierDuplicates(rows: PickRow[], excludedContexts: Set<string>) {
  const seenContexts = new Set(excludedContexts)
  return rows.filter((pick) => {
    const contextKey = pickBoardContextKey(pick)
    if (seenContexts.has(contextKey)) return false
    seenContexts.add(contextKey)
    return true
  })
}

function tierLabel(pick: PickRow) {
  if (pick.recommendation_tier) return pick.recommendation_tier
  if (pick.radar_status || pick.price_target) return 'Radar'
  return 'Recommended'
}

function tierClass(pick: PickRow) {
  const tier = tierLabel(pick).toLowerCase()
  if (tier.includes('recommended')) return 'status-badge ok'
  if (tier.includes('radar')) return 'status-badge pick-board-radar-badge'
  return 'status-badge warn'
}

function pickReason(pick: PickRow) {
  if (pick.portfolio_cap_reason) return pick.portfolio_cap_reason

  if (tierLabel(pick).toLowerCase().includes('recommended')) {
    if (pick.portfolio_warning) return 'Official play, with stake trimmed for same-team exposure.'
    if (pick.data_quality_flag === 'complete') return 'Official play with complete matchup data.'
    return 'Official play from the current model and market board.'
  }

  return pick.price_target ?? pick.watchlist_reason ?? pick.radar_reason ?? 'Worth tracking before logging a bet.'
}

function tierRationale(pick: PickRow) {
  const tier = tierLabel(pick).toLowerCase()
  if (tier.includes('recommended')) {
    return 'Recommended: passed the current edge, probability, lineup, and price gates.'
  }

  if (tier.includes('watchlist')) {
    return `Watchlist: ${pick.watchlist_reason ?? 'close to qualifying but missing at least one gate.'}`
  }

  const radarBits = [pick.radar_reason, pick.price_target].filter(Boolean)
  if (radarBits.length) return `Radar: ${radarBits.join(' ')}`
  return 'Radar: track this row until price or context improves.'
}

function targetPriceLabel(pick: PickRow) {
  if (pick.target_american_odds === undefined || pick.target_american_odds === null) return null
  return `Target ${formatOdds(pick.target_american_odds)}`
}

function portfolioLabel(pick: PickRow) {
  const teamPick = Number(pick.portfolio_team_game_pick_number)
  const gamePick = Number(pick.portfolio_game_pick_number)
  if (Number.isFinite(teamPick) && teamPick > 0) {
    return `${teamPick}${teamPick === 1 ? 'st' : teamPick === 2 ? 'nd' : teamPick === 3 ? 'rd' : 'th'} ${pick.team ?? 'team'} pick · ${Number.isFinite(gamePick) ? `${gamePick} in game` : 'game cap tracked'}`
  }
  if (pick.portfolio_cap_reason) return 'Portfolio cap'
  return null
}

function explainerStatusClass(status?: string) {
  if (status === 'ready') return 'status-badge ok'
  if (status === 'error') return 'status-badge danger'
  if (status === 'waiting' || status === 'filtered') return 'status-badge warn'
  return 'status-badge'
}

function explainerStatusLabel(status?: string) {
  if (status === 'ready') return 'Ready'
  if (status === 'waiting') return 'Waiting'
  if (status === 'filtered') return 'Filtered'
  if (status === 'error') return 'Error'
  if (status === 'blocked') return 'Blocked'
  return 'Review'
}

function diagnosticClass(status?: string) {
  if (status === 'pass') return 'pick-board-diagnostic is-pass'
  if (status === 'warn') return 'pick-board-diagnostic is-warn'
  if (status === 'fail') return 'pick-board-diagnostic is-fail'
  return 'pick-board-diagnostic'
}

function formatClockTime(value?: string | null) {
  if (!value) return null
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return null
  return date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
}

function formatMinutesUntil(seconds?: number | null) {
  if (seconds === undefined || seconds === null) return null
  const minutes = Math.max(0, Math.ceil(seconds / 60))
  if (minutes <= 0) return 'checking now'
  if (minutes === 1) return 'in 1 min'
  return `in ${minutes} min`
}

function scanStatusLabel(scanStatus?: PickBoardScanStatus | null) {
  if (!scanStatus) return 'Unknown'
  if (scanStatus.last_error) return 'Review'
  if (!scanStatus.enabled) return 'Manual'
  if (!scanStatus.running) return 'Idle'
  const time = formatClockTime(scanStatus.next_scan_at_utc)
  const relative = formatMinutesUntil(scanStatus.seconds_until_next_scan)
  if (time && relative) return `${time} (${relative})`
  if (time) return time
  return 'Watching'
}

function NoPicksExplainer({
  explainer,
  scanStatus,
  onNavigate,
  onRefresh,
  visible,
}: {
  explainer?: PickBoardExplainer | null
  scanStatus?: PickBoardScanStatus | null
  onNavigate?: (page: PageKey) => void
  onRefresh?: () => Promise<void>
  visible: boolean
}) {
  if (!visible || !explainer) return null

  const blockers = explainer.blockers ?? []
  const topRows = explainer.top_edge_rows ?? []
  const diagnostics = explainer.diagnostics ?? []
  const rowCount = Number(explainer.rows_evaluated ?? 0)

  return (
    <section className="pick-board-explainer" aria-label="Pick board explanation">
      <div className="pick-board-explainer-header">
        <div>
          <span className="label-text">Why the board is empty</span>
          <h3>{explainer.headline ?? 'No official plays yet'}</h3>
          <p>{explainer.display_detail ?? explainer.detail ?? 'No rows passed every current recommendation gate.'}</p>
        </div>
        <span className={explainerStatusClass(explainer.status)}>{explainerStatusLabel(explainer.status)}</span>
      </div>

      <div className="pick-board-explainer-stats">
        <div>
          <span>Rows scored</span>
          <strong>{rowCount.toLocaleString()}</strong>
        </div>
        <div>
          <span>Watchlist</span>
          <strong>{Number(explainer.watchlist_count ?? 0).toLocaleString()}</strong>
        </div>
        <div>
          <span>Radar</span>
          <strong>{Number(explainer.radar_bet_count ?? 0).toLocaleString()}</strong>
        </div>
        <div>
          <span>Next scan</span>
          <strong className="pick-board-next-scan">
            <Clock3 size={14} />
            {scanStatusLabel(scanStatus)}
          </strong>
        </div>
      </div>

      <div className="pick-board-explainer-actions">
        <button className="secondary-button compact-button" onClick={() => onNavigate?.('todays-games')} type="button">
          <CalendarDays size={15} />
          Check games
        </button>
        <button className="secondary-button compact-button" onClick={() => onNavigate?.('pipeline-status')} type="button">
          <ShieldCheck size={15} />
          Open pipeline
        </button>
        <button className="secondary-button compact-button" onClick={() => void onRefresh?.()} type="button">
          <RefreshCw size={15} />
          Refresh board
        </button>
      </div>

      {diagnostics.length ? (
        <div className="pick-board-diagnostic-list" aria-label="Pick board diagnostics">
          {diagnostics.slice(0, 5).map((item) => (
            <div className={diagnosticClass(item.status)} key={`${item.label}-${item.detail}`}>
              <strong>{item.label}</strong>
              <span>{item.detail}</span>
              {item.action ? <small>{item.action}</small> : null}
            </div>
          ))}
        </div>
      ) : null}

      {blockers.length ? (
        <div className="pick-board-blocker-grid">
          {blockers.slice(0, 4).map((blocker) => (
            <div className="pick-board-blocker" key={blocker.reason}>
              <span>{blocker.count.toLocaleString()}</span>
              <strong>{blocker.reason}</strong>
            </div>
          ))}
        </div>
      ) : null}

      {topRows.length ? (
        <div className="pick-board-near-miss-list">
          {topRows.slice(0, 4).map((row, index) => (
            <div className="pick-board-near-miss-row" key={`${row.batter_id ?? row.batter_name}-${index}`}>
              <PlayerIdentity playerId={row.batter_id} name={row.batter_name ?? 'Unknown batter'} />
              <span className="radar-matchup-row">
                <TeamBadge team={row.team ?? undefined} />
                <span>vs</span>
                <TeamBadge team={row.opponent ?? undefined} />
              </span>
              <strong className={edgeBadgeClass(row.model_edge_pct)}>{formatPercent(row.model_edge_pct)}</strong>
              <span>{row.block_reason ?? 'Needs review'}</span>
            </div>
          ))}
        </div>
      ) : null}
    </section>
  )
}

export default function RecommendedPicksPage({
  picks,
  watchlistPicks,
  radarBetPicks,
  pickRadarRows,
  boardExplainer,
  scanStatus,
  preferences,
  recommendationRules,
  leagueBenchmarks,
  onNavigate,
  onRefresh,
}: {
  picks: PickRow[]
  watchlistPicks: PickRow[]
  radarBetPicks: PickRow[]
  pickRadarRows: PickRadarRow[]
  boardExplainer?: PickBoardExplainer | null
  scanStatus?: PickBoardScanStatus | null
  preferences?: DashboardPreferences | null
  recommendationRules?: RecommendationRulesPayload | null
  leagueBenchmarks?: LeagueBenchmarksPayload | null
  onNavigate?: (page: PageKey) => void
  onRefresh: () => Promise<void>
}) {
  const [selectedTeam, setSelectedTeam] = useState('All')
  const [selectedSportsbook, setSelectedSportsbook] = useState('All')
  const [minEdge, setMinEdge] = useState(0)
  const [minProbability, setMinProbability] = useState(0)
  const [maxImpliedProbability, setMaxImpliedProbability] = useState<number | null>(null)
  const [showRawTable, setShowRawTable] = useState(false)
  const [selectedPick, setSelectedPick] = useState<PickRow | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [savingPickKey, setSavingPickKey] = useState<string | null>(null)
  const [activePickTab, setActivePickTab] = useState<'recommended' | 'watchlist' | 'radar' | 'all'>('recommended')
  const [toast, setToast] = useState<ToastMessage | null>(null)

  const recommendedContexts = useMemo(() => pickBoardContextSet(picks), [picks])
  const displayWatchlistPicks = useMemo(
    () => filterLowerTierDuplicates(watchlistPicks, recommendedContexts),
    [watchlistPicks, recommendedContexts],
  )
  const watchlistContexts = useMemo(() => pickBoardContextSet(displayWatchlistPicks), [displayWatchlistPicks])
  const lowerTierExcludedContexts = useMemo(
    () => new Set([...recommendedContexts, ...watchlistContexts]),
    [recommendedContexts, watchlistContexts],
  )
  const normalizedRadarTargetPicks = useMemo(
    () => pickRadarRows.map(radarTargetToPickRow),
    [pickRadarRows],
  )
  const displayRadarBetPicks = useMemo(
    () => filterLowerTierDuplicates(radarBetPicks, lowerTierExcludedContexts),
    [radarBetPicks, lowerTierExcludedContexts],
  )
  const radarBetContexts = useMemo(() => pickBoardContextSet(displayRadarBetPicks), [displayRadarBetPicks])
  const radarTargetExcludedContexts = useMemo(
    () => new Set([...lowerTierExcludedContexts, ...radarBetContexts]),
    [lowerTierExcludedContexts, radarBetContexts],
  )
  const displayRadarTargetPicks = useMemo(
    () => filterLowerTierDuplicates(normalizedRadarTargetPicks, radarTargetExcludedContexts),
    [normalizedRadarTargetPicks, radarTargetExcludedContexts],
  )
  const allPickRows = useMemo(
    () => [...picks, ...displayWatchlistPicks, ...displayRadarBetPicks, ...displayRadarTargetPicks],
    [picks, displayWatchlistPicks, displayRadarBetPicks, displayRadarTargetPicks],
  )
  const teamOptions = Array.from(new Set(allPickRows.map((pick) => pick.team).filter(Boolean))).sort()
  const sportsbookOptions = Array.from(new Set(allPickRows.map((pick) => pick.sportsbook).filter(Boolean))).sort()

  const filteredPicks = picks
    .filter((pick) => selectedTeam === 'All' || pick.team === selectedTeam)
    .filter((pick) => selectedSportsbook === 'All' || pick.sportsbook === selectedSportsbook)
    .filter(
      (pick) =>
        !preferences?.hide_unpreferred_books ||
        !preferences.preferred_sportsbooks.length ||
        preferences.preferred_sportsbooks.includes(pick.sportsbook ?? ''),
    )
    .filter((pick) => (pick.model_edge_pct ?? -999) >= minEdge)
    .filter((pick) => (pickProbability(pick) ?? -999) >= minProbability)
    .filter((pick) => maxImpliedProbability === null || (pick.sportsbook_implied_probability_pct ?? 999) <= maxImpliedProbability)
    .sort((a, b) => (b.model_edge_pct ?? -999) - (a.model_edge_pct ?? -999))

  const filteredWatchlist = displayWatchlistPicks
    .filter((pick) => selectedTeam === 'All' || pick.team === selectedTeam)
    .filter((pick) => selectedSportsbook === 'All' || pick.sportsbook === selectedSportsbook)
    .filter(
      (pick) =>
        !preferences?.hide_unpreferred_books ||
        !preferences.preferred_sportsbooks.length ||
        preferences.preferred_sportsbooks.includes(pick.sportsbook ?? ''),
    )
    .filter((pick) => (pick.model_edge_pct ?? -999) >= minEdge)
    .filter((pick) => (pickProbability(pick) ?? -999) >= minProbability)
    .filter((pick) => maxImpliedProbability === null || (pick.sportsbook_implied_probability_pct ?? 999) <= maxImpliedProbability)
    .sort((a, b) => (b.model_edge_pct ?? -999) - (a.model_edge_pct ?? -999))

  const filteredRadarBets = displayRadarBetPicks
    .filter((pick) => selectedTeam === 'All' || pick.team === selectedTeam)
    .filter((pick) => selectedSportsbook === 'All' || pick.sportsbook === selectedSportsbook)
    .filter(
      (pick) =>
        !preferences?.hide_unpreferred_books ||
        !preferences.preferred_sportsbooks.length ||
        preferences.preferred_sportsbooks.includes(pick.sportsbook ?? ''),
    )
    .filter((pick) => (pick.model_edge_pct ?? -999) >= minEdge)
    .filter((pick) => (pickProbability(pick) ?? -999) >= minProbability)
    .filter((pick) => maxImpliedProbability === null || (pick.sportsbook_implied_probability_pct ?? 999) <= maxImpliedProbability)
    .sort((a, b) => (b.model_edge_pct ?? -999) - (a.model_edge_pct ?? -999))

  const avgEdge = filteredPicks.length
    ? filteredPicks.reduce((total, pick) => total + (pick.model_edge_pct ?? 0), 0) / filteredPicks.length
    : null

  const maxEdge = filteredPicks.length
    ? Math.max(...filteredPicks.map((pick) => pick.model_edge_pct ?? -999))
    : null

  const recommendedEmptyBody = picks.length
    ? 'Check your filters—official plays are hidden.'
    : 'No official plays right now. A row must pass all edge, probability, and price gates to appear here.'
  const watchlistEmptyBody = displayWatchlistPicks.length
    ? 'Check your filters—watchlist rows are hidden.'
    : 'No watchlist candidates. Watchlist rows are near-misses that just barely failed a gate.'
  const radarEmptyBody = displayRadarBetPicks.length
    ? 'Check your filters—radar rows are hidden.'
    : 'No radar rows. These appear when a row just needs a better price.'
  const topRadarRows = normalizedRadarTargetPicks.slice(0, 8)
  const allFilteredPicks = [...filteredPicks, ...filteredWatchlist, ...filteredRadarBets]
    .sort((a, b) => (b.model_edge_pct ?? -999) - (a.model_edge_pct ?? -999))

  const boardRows =
    activePickTab === 'recommended'
      ? filteredPicks
      : activePickTab === 'watchlist'
        ? filteredWatchlist
        : activePickTab === 'radar'
          ? filteredRadarBets
          : allFilteredPicks

  const boardStatusText = allPickRows.length
    ? `${picks.length} ${picks.length === 1 ? 'play is' : 'plays are'} ready now. ${displayWatchlistPicks.length} ${displayWatchlistPicks.length === 1 ? 'needs' : 'need'} a manual look. ${displayRadarBetPicks.length} ${displayRadarBetPicks.length === 1 ? 'price target is' : 'price targets are'} worth tracking.`
    : 'No board is loaded yet. Generate picks after lineups and odds refresh to populate this page.'
  const shouldShowBoardExplainer =
    activePickTab === 'recommended' && !filteredPicks.length && !picks.length
  const activeDiagnostics = (boardExplainer?.diagnostics ?? []).filter((item) => item.status !== 'pass')

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMinEdge(0)
    setMinProbability(0)
    setMaxImpliedProbability(null)
  }, [preferences])

  useEffect(() => {
    if (!selectedPick) return

    const refreshRows =
      selectedPick.radar_status || selectedPick.price_target
        ? [...normalizedRadarTargetPicks, ...allPickRows]
        : allPickRows
    const latestPick = refreshRows.find((pick) => rowRefreshKey(pick) === rowRefreshKey(selectedPick))
    if (!latestPick || latestPick === selectedPick) return
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSelectedPick(latestPick)
  }, [allPickRows, normalizedRadarTargetPicks, selectedPick])

  const strategyLabel = preferences?.strategy_mode
    ? preferences.strategy_mode.charAt(0).toUpperCase() + preferences.strategy_mode.slice(1)
    : 'Balanced'
  const activeStrategyRules = recommendationRules?.strategy_profiles?.[preferences?.strategy_mode ?? 'balanced']
  const watchlistRelaxation = recommendationRules?.watchlist?.edge_relaxation_pct
  const slot7Rules = recommendationRules?.lineup_slot_rules?.slot_7
  const slot89Rules = recommendationRules?.lineup_slot_rules?.slots_8_9

  async function updatePickStatus(pick: PickRow, status: string) {
    if (!pick.pick_key) return
    setStatusMessage(null)
    setToast(null)
    setSavingPickKey(pick.pick_key)

    try {
      const nextStates = {
        ...Object.fromEntries(picks.filter((item) => item.pick_key).map((item) => [item.pick_key, item.workflow_status ?? 'New'])),
        [pick.pick_key]: status,
      }
      const response = await apiFetch('/api/pick-states', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ states: nextStates }),
      })
      if (!response.ok) {
        throw new Error(`Status save failed with ${response.status}`)
      }

      const message = `Marked ${pick.batter_name ?? 'pick'} as ${status}.`
      setStatusMessage(message)
      setToast({ message, tone: 'success' })
      await onRefresh()
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Unknown status save error'
      setStatusMessage(message)
      setToast({ message, tone: 'danger' })
      return
    } finally {
      setSavingPickKey(null)
    }
  }

  return (
    <>
      <section className="metric-grid">
        <MetricCard label="Recommended" value={filteredPicks.length} icon={<Activity size={22} />} tone="green" />
        <MetricCard label="Watchlist" value={filteredWatchlist.length} icon={<ShieldCheck size={22} />} tone="amber" />
        <MetricCard label="Radar" value={filteredRadarBets.length} icon={<Target size={22} />} tone="neutral" />
        <MetricCard label="Best Edge" value={formatPercent(maxEdge)} icon={<ShieldCheck size={22} />} tone="green" />
        <MetricCard label="Avg Edge" value={formatPercent(avgEdge)} icon={<BarChart3 size={22} />} tone="neutral" />
      </section>
      <ToastStack toast={toast} onDismiss={() => setToast(null)} />

      <section className="recommended-board-status">
        <div>
          <strong>{strategyLabel} board</strong>
          <span>{boardStatusText}</span>
        </div>
        <button
          className="secondary-button compact-button"
          onClick={() => {
            setSelectedTeam('All')
            setSelectedSportsbook('All')
            setMinEdge(0)
            setMinProbability(0)
            setMaxImpliedProbability(null)
          }}
          type="button"
        >
          <RotateCcw size={15} />
          Reset board
        </button>
      </section>

      {activeDiagnostics.length ? (
        <section className="pick-board-diagnostic-strip" aria-label="Board diagnostics">
          {activeDiagnostics.slice(0, 3).map((item) => (
            <div className={diagnosticClass(item.status)} key={`${item.label}-${item.detail}`}>
              <strong>{item.label}</strong>
              <span>{item.detail}</span>
            </div>
          ))}
        </section>
      ) : null}

      {activeStrategyRules ? (
        <section className="recommendation-rule-strip" aria-label="Recommendation bucket rules">
          <div>
            <span>Ready to bet</span>
            <strong>
              Requires {activeStrategyRules.min_edge_pct.toFixed(2)}%+ edge and {activeStrategyRules.min_probability_pct.toFixed(0)}%+ model probability.
            </strong>
          </div>
          <div>
            <span>Needs review</span>
            <strong>
              Close misses within {watchlistRelaxation?.toFixed(2) ?? '0.50'} pts of the edge cut.
            </strong>
          </div>
          <div>
            <span>Bottom-order</span>
            <strong>
              Batting 7th: {slot7Rules?.min_edge_pct.toFixed(1) ?? '3.0'}% edge. Spots 8-9: {slot89Rules?.min_edge_pct.toFixed(1) ?? '4.0'}% edge.
            </strong>
          </div>
        </section>
      ) : null}

      <section className="recommended-board-layout">
        <div className="panel recommended-board-panel">
          <div className="panel-header recommended-board-header">
            <div>
              <h2>Bet Board</h2>
              <p>Ranked by edge, price, and actionability.</p>
            </div>
            <button className="secondary-button compact-button" onClick={() => setShowRawTable((current) => !current)} type="button">
              <Table2 size={16} />
              {showRawTable ? 'Hide table' : 'Advanced table'}
            </button>
          </div>

          <div className="pick-board-tabs" role="tablist" aria-label="Pick tier">
            {[
              ['recommended', 'Recommended', filteredPicks.length],
              ['watchlist', 'Watchlist', filteredWatchlist.length],
              ['radar', 'Radar', filteredRadarBets.length],
              ['all', 'All', allFilteredPicks.length],
            ].map(([key, label, count]) => (
              <button
                className={activePickTab === key ? 'pick-board-tab is-active' : 'pick-board-tab'}
                key={key}
                onClick={() => setActivePickTab(key as typeof activePickTab)}
                role="tab"
                aria-controls="pick-tier-panel"
                aria-selected={activePickTab === key}
                id={`pick-tier-tab-${key}`}
                tabIndex={activePickTab === key ? 0 : -1}
                type="button"
              >
                {label}
                <span>{count}</span>
              </button>
            ))}
          </div>

          <div id="pick-tier-panel" role="tabpanel" aria-labelledby={`pick-tier-tab-${activePickTab}`}>
            <div className="pick-board-filter-bar">
              <label>
                <span>Team</span>
                <select value={selectedTeam} onChange={(event) => setSelectedTeam(event.target.value)}>
                  <option value="All">All teams</option>
                  {teamOptions.map((team) => (
                    <option key={team} value={team}>
                      {team}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <span>Book</span>
                <select value={selectedSportsbook} onChange={(event) => setSelectedSportsbook(event.target.value)}>
                  <option value="All">All books</option>
                  {sportsbookOptions.map((sportsbook) => (
                    <option key={sportsbook} value={sportsbook}>
                      {sportsbook}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <span>Edge {minEdge.toFixed(1)}%+</span>
                <input
                  type="range"
                  min="0"
                  max="20"
                  step="0.5"
                  value={minEdge}
                  onChange={(event) => setMinEdge(Number(event.target.value))}
                />
              </label>
              <label>
                <span>Probability {minProbability.toFixed(0)}%+</span>
                <input
                  type="range"
                  min="0"
                  max="100"
                  step="1"
                  value={minProbability}
                  onChange={(event) => setMinProbability(Number(event.target.value))}
                />
              </label>
            </div>

            <NoPicksExplainer
              explainer={boardExplainer}
              scanStatus={scanStatus}
              onNavigate={onNavigate}
              onRefresh={onRefresh}
              visible={shouldShowBoardExplainer}
            />

          {boardRows.length ? (
            <div className="pick-board-list">
              {boardRows.map((pick, index) => {
                const key = `${rowKey(pick)}-${index}`
                const portfolioContext = portfolioLabel(pick)
                return (
                  <article
                    className="pick-board-row"
                    key={key}
                    onClick={() => setSelectedPick(pick)}
                  >
                    <div className="pick-board-player">
                      <PlayerHeadshot playerId={pick.batter_id} name={pick.batter_name} size="md" />
                      <div>
                        <div className="pick-board-name-row">
                          <h3>{pick.batter_name ?? 'Unknown batter'}</h3>
                          <span className={tierClass(pick)}>{tierLabel(pick)}</span>
                          {pick.portfolio_warning ? <span className="status-badge warn">{pick.portfolio_warning}</span> : null}
                        </div>
                        <div className="pick-board-matchup">
                          <TeamBadge team={pick.team} />
                          <span>vs</span>
                          <TeamBadge team={pick.opponent} />
                          {pick.batting_order ? <span>Batting {pick.batting_order}</span> : null}
                        </div>
                        <p>{pickReason(pick)}</p>
                        <p className="muted-copy">{tierRationale(pick)}</p>
                        {portfolioContext ? (
                          <div className="pick-board-context-chips">
                            <span>{portfolioContext}</span>
                            {pick.portfolio_stake_multiplier && pick.portfolio_stake_multiplier < 1 ? (
                              <span>{Math.round(pick.portfolio_stake_multiplier * 100)}% stake</span>
                            ) : null}
                          </div>
                        ) : null}
                      </div>
                    </div>

                    <div className="pick-board-price">
                      <span>{pick.sportsbook ?? pick.best_book ?? 'Book TBD'}</span>
                      <strong>{formatOdds(pick.american_odds ?? pick.best_odds)}</strong>
                      {targetPriceLabel(pick) ? <small>{targetPriceLabel(pick)}</small> : null}
                      {tierLabel(pick).toLowerCase().includes('recommended') ? (
                        <small>{pick.suggested_units?.toFixed(2) ?? '0.00'}u · {formatCurrency(pick.suggested_stake_dollars)}</small>
                      ) : (
                        <small>{tierLabel(pick).toLowerCase().includes('watchlist') ? 'Review only' : 'Wait for target'}</small>
                      )}
                    </div>

                    <div className="pick-board-metrics">
                      <div>
                        <span>Model</span>
                        <strong>{formatPercent(pickProbability(pick))}</strong>
                      </div>
                      <div>
                        <span>Market</span>
                        <strong>{formatPercent(pick.sportsbook_implied_probability_pct)}</strong>
                      </div>
                      <div>
                        <span>Edge</span>
                        <strong className={edgeBadgeClass(pick.model_edge_pct)}>
                          {formatPercent(pick.model_edge_pct)}
                        </strong>
                      </div>
                    </div>

                    <div className="pick-board-actions">
                      {tierLabel(pick).toLowerCase().includes('recommended') ? (
                        <button
                          className="secondary-button compact-button"
                          onClick={(event) => {
                            event.stopPropagation()
                            updatePickStatus(pick, 'Viewed')
                          }}
                          disabled={savingPickKey === pick.pick_key}
                          type="button"
                        >
                          {savingPickKey === pick.pick_key ? 'Saving...' : 'Viewed'}
                        </button>
                      ) : null}
                    </div>
                  </article>
                )
              })}
            </div>
          ) : (
            <EmptyState
              title={
                activePickTab === 'recommended'
                  ? picks.length ? 'No official plays match these filters' : 'No official plays yet'
                  : activePickTab === 'watchlist'
                    ? watchlistPicks.length ? 'No watchlist rows match these filters' : 'No watchlist rows yet'
                    : activePickTab === 'radar'
                      ? radarBetPicks.length ? 'No radar rows match these filters' : 'No radar rows yet'
                      : 'No picks match these filters'
              }
              body={
                activePickTab === 'recommended'
                  ? recommendedEmptyBody
                  : activePickTab === 'watchlist'
                    ? watchlistEmptyBody
                    : activePickTab === 'radar'
                      ? radarEmptyBody
                      : 'Reset the board filters to see every current recommendation, watchlist row, and radar target.'
              }
            />
          )}

          {statusMessage ? <p className="action-message">{statusMessage}</p> : null}

            {showRawTable ? (
              <div className="table-card raw-table-card recommended-advanced-table table-container-scroll">
                <table>
                  <thead>
                    <tr>
                      <th className="sticky-col">Batter</th>
                      <th>Tier</th>
                      <th>Team</th>
                      <th>Opponent</th>
                      <th>Book</th>
                      <th>Odds</th>
                      <th>Target</th>
                      <th>Blended</th>
                      <th>Model</th>
                      <th>Implied</th>
                      <th>Blend Edge</th>
                      <th>Why this tier</th>
                      <th>Stake</th>
                    </tr>
                  </thead>
                  <tbody>
                    {allFilteredPicks.map((pick, index) => (
                      <tr key={`${pick.batter_name}-raw-${index}`}>
                        <td data-label="Batter" className="sticky-col"><PlayerIdentity playerId={pick.batter_id} name={pick.batter_name} /></td>
                        <td data-label="Tier">{tierLabel(pick)}</td>
                        <td data-label="Team"><TeamBadge team={pick.team} /></td>
                        <td data-label="Opponent"><TeamBadge team={pick.opponent} /></td>
                        <td data-label="Book">{pick.sportsbook ?? 'Unknown book'}</td>
                        <td data-label="Odds">{formatOdds(pick.american_odds)}</td>
                        <td data-label="Target">{targetPriceLabel(pick) ?? '—'}</td>
                        <td data-label="Blended">{formatPercent(pickProbability(pick))}</td>
                        <td data-label="Model">{formatPercent(pick.calibrated_hit_probability_pct)}</td>
                        <td data-label="Implied">{formatPercent(pick.sportsbook_implied_probability_pct)}</td>
                        <td data-label="Blend Edge"><span className={edgeBadgeClass(pick.model_edge_pct)}>{formatPercent(pick.model_edge_pct)}</span></td>
                        <td data-label="Why this tier">{tierRationale(pick)}</td>
                        <td data-label="Stake">{formatCurrency(pick.suggested_stake_dollars)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </div>
        </div>

      </section>

      <section className="panel compact-radar-panel">
        <div className="panel-header">
          <div>
            <h2>Price Targets</h2>
            <p>Near-misses and better-price candidates from the radar.</p>
          </div>
          <span className="status-badge">{normalizedRadarTargetPicks.length} tracked</span>
        </div>

        {topRadarRows.length ? (
          <div className="compact-radar-list">
            {topRadarRows.slice(0, 6).map((row, index) => (
              <button
                className="compact-radar-row"
                key={`${row.batter_id ?? row.batter_name}-${row.team}-${row.sportsbook}-${index}`}
                onClick={() => setSelectedPick(row)}
                type="button"
              >
                <PlayerIdentity playerId={row.batter_id} name={row.batter_name} />
                <div className="radar-matchup-row">
                  <TeamBadge team={row.team} />
                  <span>vs</span>
                  <TeamBadge team={row.opponent} />
                </div>
                <strong title="Current best odds">Now {formatOdds(row.best_odds ?? row.american_odds)}</strong>
                <span>{row.price_target ?? row.radar_reason ?? 'Watch price'}</span>
                <em className={radarStatusClass(row.radar_status)}>{row.radar_status ?? 'Radar'}</em>
              </button>
            ))}
          </div>
        ) : (
          <EmptyState title="No price targets yet" body="Radar rows will appear here when the board finds near-misses or better-price candidates." />
        )}
      </section>

      <PickDetailDrawer
        pick={selectedPick}
        leagueBenchmarks={leagueBenchmarks}
        recommendationRules={recommendationRules}
        onClose={() => setSelectedPick(null)}
      />
    </>
  )
}
