

import { useEffect, useMemo, useState } from 'react'
import { Activity, BarChart3, RotateCcw, Save, ShieldCheck, Sparkles, Table2, Target, Trophy } from 'lucide-react'
import EmptyState from '../components/EmptyState'
import MetricCard from '../components/MetricCard'
import PickCard from '../components/PickCard'
import PickDetailDrawer from '../components/PickDetailDrawer'
import PlayerHeadshot from '../components/PlayerHeadshot'
import PlayerIdentity from '../components/PlayerIdentity'
import TeamBadge from '../components/TeamBadge'
import ToastStack, { type ToastMessage } from '../components/ToastStack'
import { apiFetch } from '../lib/api'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import type { DashboardPreferences, PickRadarRow, PickRow } from '../types/dashboard'

function pickProbability(pick: PickRow) {
  return pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct
}

function radarProbability(row: PickRadarRow) {
  return row.blended_hit_probability_pct ?? row.calibrated_hit_probability_pct
}

function radarStatusClass(status?: string) {
  if (status === 'Green light') return 'status-badge ok'
  if (status === 'Wait for price') return 'status-badge warn'
  return 'status-badge'
}

function playerCardKey(pick: PickRow) {
  return String(pick.batter_id ?? pick.batter_name ?? '').toLowerCase()
}

export default function RecommendedPicksPage({
  picks,
  watchlistPicks,
  radarBetPicks,
  pickRadarRows,
  preferences,
  onRefresh,
}: {
  picks: PickRow[]
  watchlistPicks: PickRow[]
  radarBetPicks: PickRow[]
  pickRadarRows: PickRadarRow[]
  preferences?: DashboardPreferences | null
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
  const [activePickTab, setActivePickTab] = useState<'recommended' | 'watchlist' | 'radar'>('recommended')
  const [toast, setToast] = useState<ToastMessage | null>(null)

  const allPickRows = [...picks, ...watchlistPicks, ...radarBetPicks]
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

  const filteredWatchlist = watchlistPicks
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

  const filteredRadarBets = radarBetPicks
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

  const spotlightPick = filteredPicks[0] ?? filteredWatchlist[0] ?? filteredRadarBets[0] ?? null
  const spotlightIsWatchlist = spotlightPick?.recommendation_tier === 'Watchlist'
  const spotlightIsRadar = Boolean(spotlightPick && filteredRadarBets.includes(spotlightPick))
  const recommendedEmptyBody = picks.length
    ? 'Your filters are hiding the current recommendations. Lower the edge/probability settings or reset team and sportsbook filters.'
    : "No current bets passed the recommendation rules. Check Today's Games to see what is missing, then regenerate picks after lineups and odds refresh."
  const watchlistEmptyBody = watchlistPicks.length
    ? 'Your filters are hiding the current watchlist. Reset filters to review the high-edge candidates that need manual review.'
    : 'There are no watchlist candidates in the current report. The latest odds and model run did not find partial-data opportunities worth flagging.'
  const radarEmptyBody = radarBetPicks.length
    ? 'Your filters are hiding the current radar candidates. Reset filters to review the best near-misses from the board.'
    : 'Radar candidates appear when odds and model rows exist but no players clear the official recommendation thresholds.'
  const topRadarRows = pickRadarRows.slice(0, 8)
  const playerCards = useMemo(() => {
    const bestByPlayer = new Map<string, PickRow>()

    for (const pick of allPickRows) {
      const key = playerCardKey(pick)
      if (!key) continue

      const currentBest = bestByPlayer.get(key)
      if (!currentBest || (pick.model_edge_pct ?? -999) > (currentBest.model_edge_pct ?? -999)) {
        bestByPlayer.set(key, pick)
      }
    }

    return Array.from(bestByPlayer.values())
      .sort((a, b) => (b.model_edge_pct ?? -999) - (a.model_edge_pct ?? -999))
      .slice(0, 8)
  }, [allPickRows])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMinEdge(0)
    setMinProbability(0)
    setMaxImpliedProbability(null)
  }, [preferences])

  const strategyLabel = preferences?.strategy_mode
    ? preferences.strategy_mode.charAt(0).toUpperCase() + preferences.strategy_mode.slice(1)
    : 'Balanced'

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
        <MetricCard label="Max Blend Edge" value={formatPercent(maxEdge)} icon={<ShieldCheck size={22} />} tone="green" />
        <MetricCard label="Avg Blend Edge" value={formatPercent(avgEdge)} icon={<BarChart3 size={22} />} tone="neutral" />
      </section>
      <ToastStack toast={toast} onDismiss={() => setToast(null)} />

      {spotlightPick ? (
        <section className={spotlightIsWatchlist || spotlightIsRadar ? 'spotlight-panel is-watchlist' : 'spotlight-panel'}>
          <div className="spotlight-player-block">
            <div className="spotlight-headshot-shell">
              <PlayerHeadshot playerId={spotlightPick.batter_id} name={spotlightPick.batter_name} size="lg" />
            </div>
            <div>
              <div className="spotlight-kicker">
                <Sparkles size={15} />
                {spotlightIsRadar ? 'Best Radar Candidate' : spotlightIsWatchlist ? 'Best Watchlist Candidate' : 'Best Bet Spotlight'}
              </div>
              <h2>{spotlightPick.batter_name ?? 'Unknown player'}</h2>
              <div className="spotlight-matchup">
                <TeamBadge team={spotlightPick.team} />
                <span>vs</span>
                <TeamBadge team={spotlightPick.opponent} />
                {spotlightPick.batting_order ? <span>Batting {spotlightPick.batting_order}</span> : null}
              </div>
              <p>
                {spotlightIsWatchlist
                  ? spotlightPick.watchlist_reason ?? 'High-upside candidate that needs one more manual check.'
                  : spotlightIsRadar
                    ? spotlightPick.radar_reason ?? spotlightPick.watchlist_reason ?? 'Near-miss candidate worth tracking for price movement.'
                  : `Best current blend of edge, price, and probability from the recommendation set.`}
              </p>
            </div>
          </div>

          <div className="spotlight-scoreboard" aria-label="Spotlight pick metrics">
            <div>
              <span>Blend Edge</span>
              <strong>{formatPercent(spotlightPick.model_edge_pct)}</strong>
            </div>
            <div>
              <span>Hit Probability</span>
              <strong>{formatPercent(pickProbability(spotlightPick))}</strong>
            </div>
            <div>
              <span>Best Price</span>
              <strong>{formatOdds(spotlightPick.american_odds)}</strong>
              <small>{spotlightPick.sportsbook ?? 'Unknown book'}</small>
            </div>
            <div>
              <span>Suggested Stake</span>
              <strong>{spotlightPick.suggested_units?.toFixed(2) ?? '0.00'}u</strong>
              <small>{formatCurrency(spotlightPick.suggested_stake_dollars)}</small>
            </div>
          </div>

          <div className="spotlight-actions">
            <span className={spotlightIsWatchlist || spotlightIsRadar ? 'status-badge warn' : 'status-badge ok'}>
              <Trophy size={14} /> {spotlightIsWatchlist || spotlightIsRadar ? 'Review before logging' : 'Ready to review'}
            </span>
            <button className="primary-button" onClick={() => setSelectedPick(spotlightPick)} type="button">
              <Target size={16} />
              Open spotlight
            </button>
          </div>
        </section>
      ) : null}

      <section className="panel pick-radar-panel">
        <div className="panel-header">
          <div>
            <h2>Pick Radar</h2>
            <p>Best current opportunities, near-misses, and odds targets from the full board.</p>
          </div>
          <span className="status-badge">{pickRadarRows.length} tracked</span>
        </div>

        {topRadarRows.length ? (
          <div className="pick-radar-grid">
            {topRadarRows.map((row, index) => (
              <button
                className="pick-radar-card"
                key={`${row.batter_id ?? row.batter_name}-${row.team}-${row.sportsbook}-${index}`}
                onClick={() => setSelectedPick(row as PickRow)}
                type="button"
              >
                <div className="pick-radar-card-header">
                  <PlayerIdentity playerId={row.batter_id} name={row.batter_name} />
                  <span className={radarStatusClass(row.radar_status)}>{row.radar_status ?? 'Watch'}</span>
                </div>
                <div className="radar-matchup-row">
                  <TeamBadge team={row.team} />
                  <span>vs</span>
                  <TeamBadge team={row.opponent} />
                </div>
                <div className="radar-price-line">
                  <Target size={16} />
                  <strong>{formatOdds(row.best_odds ?? row.american_odds)}</strong>
                  <span>{row.best_book ?? row.sportsbook ?? 'Best book'}</span>
                </div>
                <div className="radar-metric-strip">
                  <div>
                    <span>Edge</span>
                    <strong>{formatPercent(row.model_edge_pct)}</strong>
                  </div>
                  <div>
                    <span>Blend</span>
                    <strong>{formatPercent(radarProbability(row))}</strong>
                  </div>
                  <div>
                    <span>Books</span>
                    <strong>{row.available_books_count ?? 0}</strong>
                  </div>
                </div>
                <p className="radar-target">{row.price_target ?? 'No target price yet'}</p>
                <p className="radar-reason">{row.radar_reason ?? 'Watching for a better price.'}</p>
              </button>
            ))}
          </div>
        ) : (
          <EmptyState title="Pick radar is empty" body="Generate today&apos;s picks after lineups and odds refresh to fill this section." />
        )}
      </section>

      <section className="panel player-cards-panel">
        <div className="panel-header">
          <div>
            <h2>Player Cards</h2>
            <p>Quick player snapshots for the strongest recommendations and watchlist candidates.</p>
          </div>
          <span className="status-badge">{playerCards.length} players</span>
        </div>

        {playerCards.length ? (
          <div className="player-card-grid">
            {playerCards.map((pick, index) => (
              <button
                className="player-scout-card"
                key={`${pick.batter_id ?? pick.batter_name}-player-card-${index}`}
                onClick={() => setSelectedPick(pick)}
                type="button"
              >
                <div className="player-scout-card-header">
                  <PlayerIdentity playerId={pick.batter_id} name={pick.batter_name} />
                  <span className={pick.recommendation_tier === 'Watchlist' ? 'status-badge warn' : 'status-badge ok'}>
                    {pick.recommendation_tier ?? 'Recommended'}
                  </span>
                </div>
                <div className="radar-matchup-row">
                  <TeamBadge team={pick.team} />
                  <span>vs</span>
                  <TeamBadge team={pick.opponent} />
                </div>
                <div className="player-card-stat-grid">
                  <div>
                    <span>Best edge</span>
                    <strong>{formatPercent(pick.model_edge_pct)}</strong>
                  </div>
                  <div>
                    <span>Model</span>
                    <strong>{formatPercent(pickProbability(pick))}</strong>
                  </div>
                  <div>
                    <span>Odds</span>
                    <strong>{formatOdds(pick.american_odds)}</strong>
                  </div>
                  <div>
                    <span>Stake</span>
                    <strong>{formatCurrency(pick.suggested_stake_dollars)}</strong>
                  </div>
                </div>
                <p>{pick.sportsbook ?? 'Book TBD'} - {pick.opposing_starting_pitcher_name ?? 'Pitcher TBD'}</p>
              </button>
            ))}
          </div>
        ) : (
          <EmptyState title="No player cards yet" body="Recommendations and watchlist candidates will appear here after picks are generated." />
        )}
      </section>

      <section className="panel filters-panel">
        <div className="panel-header">
          <div>
            <h2>Filters</h2>
            <p>Filter the pick card by team, sportsbook, edge, probability, and price range.</p>
          </div>
          <button
            className="secondary-button"
            onClick={() => {
              setSelectedTeam('All')
              setSelectedSportsbook('All')
              setMinEdge(0)
              setMinProbability(0)
              setMaxImpliedProbability(null)
            }}
          >
            <RotateCcw size={16} />
            Reset filters
          </button>
        </div>

        <div className="filter-grid">
          <label className="filter-control">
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

          <label className="filter-control">
            <span>Sportsbook</span>
            <select value={selectedSportsbook} onChange={(event) => setSelectedSportsbook(event.target.value)}>
              <option value="All">All sportsbooks</option>
              {sportsbookOptions.map((sportsbook) => (
                <option key={sportsbook} value={sportsbook}>
                  {sportsbook}
                </option>
              ))}
            </select>
          </label>

          <label className="filter-control">
            <span>Minimum blended edge: {minEdge.toFixed(1)}%</span>
            <input
              type="range"
              min="0"
              max="20"
              step="0.5"
              value={minEdge}
              onChange={(event) => setMinEdge(Number(event.target.value))}
            />
          </label>

          <label className="filter-control">
            <span>Minimum blended probability: {minProbability.toFixed(0)}%</span>
            <input
              type="range"
              min="0"
              max="100"
              step="1"
              value={minProbability}
              onChange={(event) => setMinProbability(Number(event.target.value))}
            />
          </label>

          <label className="filter-control">
            <span>
              Max implied probability: {maxImpliedProbability === null ? 'Any' : `${maxImpliedProbability.toFixed(0)}%`}
            </span>
            <input
              type="range"
              min="45"
              max="75"
              step="1"
              value={maxImpliedProbability ?? 75}
              onChange={(event) => {
                const value = Number(event.target.value)
                setMaxImpliedProbability(value >= 75 ? null : value)
              }}
            />
          </label>
        </div>
        <p className="muted">
          Strategy: {strategyLabel}. Page filters are showing rows with blended edge {minEdge.toFixed(1)}%+, blended probability {minProbability.toFixed(0)}%+
          {maxImpliedProbability === null ? ', with no implied-probability cap.' : `, and implied probability ${maxImpliedProbability.toFixed(0)}% or lower.`}
        </p>
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>
              {activePickTab === 'recommended'
                ? 'Recommended Picks'
                : activePickTab === 'watchlist'
                  ? 'Watchlist'
                  : 'Radar Review'}
            </h2>
            <p>
              {activePickTab === 'recommended'
                ? `Showing ${filteredPicks.length} of ${picks.length} recommendations.`
                : activePickTab === 'watchlist'
                  ? `Showing ${filteredWatchlist.length} of ${watchlistPicks.length} watchlist candidates.`
                  : `Showing ${filteredRadarBets.length} of ${radarBetPicks.length} radar candidates.`}
            </p>
          </div>
          <div className="button-row header-actions pick-tier-actions">
            <div className="segmented-control pick-tier-tabs" role="tablist" aria-label="Pick tier">
              <button
                className={activePickTab === 'recommended' ? 'segmented-button is-active' : 'segmented-button'}
                onClick={() => setActivePickTab('recommended')}
                role="tab"
                aria-selected={activePickTab === 'recommended'}
                type="button"
              >
                Recommended <span>{filteredPicks.length}</span>
              </button>
              <button
                className={activePickTab === 'watchlist' ? 'segmented-button is-active' : 'segmented-button'}
                onClick={() => setActivePickTab('watchlist')}
                role="tab"
                aria-selected={activePickTab === 'watchlist'}
                type="button"
              >
                Watchlist <span>{filteredWatchlist.length}</span>
              </button>
              <button
                className={activePickTab === 'radar' ? 'segmented-button is-active' : 'segmented-button'}
                onClick={() => setActivePickTab('radar')}
                role="tab"
                aria-selected={activePickTab === 'radar'}
                type="button"
              >
                Radar <span>{filteredRadarBets.length}</span>
              </button>
            </div>
            {activePickTab === 'recommended' ? (
              <button className="secondary-button compact-button" onClick={() => setShowRawTable((current) => !current)}>
                <Table2 size={16} />
                {showRawTable ? 'Hide table' : 'Show table'}
              </button>
            ) : null}
          </div>
        </div>

        {activePickTab === 'recommended' && filteredPicks.length ? (
          <div className="pick-grid">
            {filteredPicks.map((pick, index) => (
              <div className="pick-workflow-card" key={`${pick.batter_name}-${pick.team}-${pick.sportsbook}-${index}`}>
                <PickCard
                  pick={pick}
                  onOpenDetails={setSelectedPick}
                />
                <div className="pick-workflow-row">
                  <span className={pick.workflow_status === 'Lineup Changed' ? 'status-badge warn' : 'status-badge'}>
                    {pick.workflow_status ?? 'New'}
                  </span>
                  <button
                    className="secondary-button compact-button"
                    onClick={() => updatePickStatus(pick, 'Viewed')}
                    disabled={savingPickKey === pick.pick_key}
                  >
                    {savingPickKey === pick.pick_key ? 'Saving...' : 'Viewed'}
                  </button>
                  <button
                    className="secondary-button compact-button"
                    onClick={() => updatePickStatus(pick, 'Skipped')}
                    disabled={savingPickKey === pick.pick_key}
                  >
                    Skip
                  </button>
                  <button
                    className="secondary-button compact-button"
                    onClick={() => updatePickStatus(pick, 'Odds Moved')}
                    disabled={savingPickKey === pick.pick_key}
                  >
                    <Save size={14} />
                    Odds moved
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : activePickTab === 'recommended' ? (
          <EmptyState
            title={picks.length ? 'No picks match these filters' : 'No recommended picks'}
            body={recommendedEmptyBody}
          />
        ) : null}

        {activePickTab === 'watchlist' && filteredWatchlist.length ? (
          <div className="pick-grid">
            {filteredWatchlist.map((pick, index) => (
              <div className="pick-workflow-card watchlist-card" key={`${pick.batter_name}-${pick.team}-${pick.sportsbook}-watch-${index}`}>
                <PickCard pick={pick} onOpenDetails={setSelectedPick} />
                <div className="pick-workflow-row">
                  <span className="status-badge warn">Watchlist</span>
                  <span className="pick-reason-text">{pick.watchlist_reason ?? 'Manual review'}</span>
                </div>
              </div>
            ))}
          </div>
        ) : activePickTab === 'watchlist' ? (
          <EmptyState
            title={watchlistPicks.length ? 'No watchlist candidates match these filters' : 'No watchlist candidates'}
            body={watchlistEmptyBody}
          />
        ) : null}

        {activePickTab === 'radar' && filteredRadarBets.length ? (
          <div className="pick-grid">
            {filteredRadarBets.map((pick, index) => (
              <div className="pick-workflow-card watchlist-card" key={`${pick.batter_name}-${pick.team}-${pick.sportsbook}-radar-${index}`}>
                <PickCard pick={pick} onOpenDetails={setSelectedPick} />
                <div className="pick-workflow-row">
                  <span className={radarStatusClass(pick.radar_status)}>{pick.radar_status ?? 'Radar'}</span>
                  <span className="pick-reason-text">
                    {pick.price_target ?? pick.watchlist_reason ?? pick.radar_reason ?? 'Track price movement'}
                  </span>
                </div>
              </div>
            ))}
          </div>
        ) : activePickTab === 'radar' ? (
          <EmptyState
            title={radarBetPicks.length ? 'No radar candidates match these filters' : 'No radar candidates'}
            body={radarEmptyBody}
          />
        ) : null}

        {activePickTab === 'watchlist' || activePickTab === 'radar' ? (
          <p className="watchlist-helper-text">
            {activePickTab === 'watchlist'
              ? 'Watchlist candidates can be added from Bet Tracking after you review them.'
              : 'Radar candidates are not official recommendations, but you can still log them from Bet Tracking after review.'}
          </p>
        ) : null}

        {statusMessage ? <p className="action-message">{statusMessage}</p> : null}

        {activePickTab === 'recommended' && showRawTable ? (
          <div className="table-card raw-table-card">
            <table>
              <thead>
                <tr>
                  <th>Batter</th>
                  <th>Team</th>
                  <th>Opponent</th>
                  <th>Book</th>
                  <th>Odds</th>
                  <th>Blended</th>
                  <th>Model</th>
                  <th>Implied</th>
                  <th>Blend Edge</th>
                  <th>Raw Edge</th>
                  <th>Stake</th>
                </tr>
              </thead>
              <tbody>
                {filteredPicks.map((pick, index) => (
                  <tr key={`${pick.batter_name}-raw-${index}`}>
                    <td data-label="Batter"><PlayerIdentity playerId={pick.batter_id} name={pick.batter_name} /></td>
                    <td data-label="Team"><TeamBadge team={pick.team} /></td>
                    <td data-label="Opponent"><TeamBadge team={pick.opponent} /></td>
                    <td data-label="Book">{pick.sportsbook ?? 'Unknown book'}</td>
                    <td data-label="Odds">{formatOdds(pick.american_odds)}</td>
                    <td data-label="Blended">{formatPercent(pickProbability(pick))}</td>
                    <td data-label="Model">{formatPercent(pick.calibrated_hit_probability_pct)}</td>
                    <td data-label="Implied">{formatPercent(pick.sportsbook_implied_probability_pct)}</td>
                    <td data-label="Blend Edge">{formatPercent(pick.model_edge_pct)}</td>
                    <td data-label="Raw Edge">{formatPercent(pick.raw_model_edge_pct)}</td>
                    <td data-label="Stake">{formatCurrency(pick.suggested_stake_dollars)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>

      <PickDetailDrawer pick={selectedPick} onClose={() => setSelectedPick(null)} />
    </>
  )
}
