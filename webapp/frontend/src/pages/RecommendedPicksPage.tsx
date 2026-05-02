

import { useEffect, useState } from 'react'
import { Activity, BarChart3, CalendarDays, RotateCcw, Save, ShieldCheck, Table2 } from 'lucide-react'
import EmptyState from '../components/EmptyState'
import MetricCard from '../components/MetricCard'
import PickCard from '../components/PickCard'
import PickDetailDrawer from '../components/PickDetailDrawer'
import PlayerIdentity from '../components/PlayerIdentity'
import TeamBadge from '../components/TeamBadge'
import { apiFetch } from '../lib/api'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import type { DashboardPreferences, PickRow } from '../types/dashboard'

export default function RecommendedPicksPage({
  picks,
  watchlistPicks,
  preferences,
  onRefresh,
}: {
  picks: PickRow[]
  watchlistPicks: PickRow[]
  preferences?: DashboardPreferences | null
  onRefresh: () => Promise<void>
}) {
  const [selectedTeam, setSelectedTeam] = useState('All')
  const [selectedSportsbook, setSelectedSportsbook] = useState('All')
  const [minEdge, setMinEdge] = useState(preferences?.min_edge_pct ?? 0)
  const [minProbability, setMinProbability] = useState(preferences?.min_probability_pct ?? 0)
  const [showRawTable, setShowRawTable] = useState(false)
  const [selectedPick, setSelectedPick] = useState<PickRow | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)

  const teamOptions = Array.from(new Set(picks.map((pick) => pick.team).filter(Boolean))).sort()
  const sportsbookOptions = Array.from(new Set(picks.map((pick) => pick.sportsbook).filter(Boolean))).sort()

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
    .filter((pick) => (pick.calibrated_hit_probability_pct ?? -999) >= minProbability)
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
    .filter((pick) => (pick.calibrated_hit_probability_pct ?? -999) >= minProbability)
    .sort((a, b) => (b.model_edge_pct ?? -999) - (a.model_edge_pct ?? -999))

  const avgEdge = filteredPicks.length
    ? filteredPicks.reduce((total, pick) => total + (pick.model_edge_pct ?? 0), 0) / filteredPicks.length
    : null

  const maxEdge = filteredPicks.length
    ? Math.max(...filteredPicks.map((pick) => pick.model_edge_pct ?? -999))
    : null

  const totalSuggestedStake = filteredPicks.reduce(
    (total, pick) => total + (pick.suggested_stake_dollars ?? 0),
    0,
  )

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMinEdge(preferences?.min_edge_pct ?? 0)
    setMinProbability(preferences?.min_probability_pct ?? 0)
  }, [preferences])

  async function updatePickStatus(pick: PickRow, status: string) {
    if (!pick.pick_key) return
    setStatusMessage(null)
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
      setStatusMessage(`Status save failed with ${response.status}`)
      return
    }
    setStatusMessage(`Marked ${pick.batter_name ?? 'pick'} as ${status}.`)
    await onRefresh()
  }

  return (
    <>
      <section className="metric-grid">
        <MetricCard label="Filtered Picks" value={filteredPicks.length} icon={<Activity size={22} />} tone="green" />
        <MetricCard label="Watchlist" value={filteredWatchlist.length} icon={<ShieldCheck size={22} />} tone="amber" />
        <MetricCard label="Max Edge" value={formatPercent(maxEdge)} icon={<ShieldCheck size={22} />} tone="green" />
        <MetricCard label="Avg Edge" value={formatPercent(avgEdge)} icon={<BarChart3 size={22} />} tone="neutral" />
        <MetricCard
          label="Suggested Stake"
          value={formatCurrency(totalSuggestedStake)}
          icon={<CalendarDays size={22} />}
          tone="amber"
        />
      </section>

      <section className="panel filters-panel">
        <div className="panel-header">
          <div>
            <h2>Filters</h2>
            <p>Refine the recommended-picks card before adding bet-tracking actions.</p>
          </div>
          <button
            className="secondary-button"
            onClick={() => {
              setSelectedTeam('All')
              setSelectedSportsbook('All')
              setMinEdge(preferences?.min_edge_pct ?? 0)
              setMinProbability(preferences?.min_probability_pct ?? 0)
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
            <span>Minimum edge: {minEdge.toFixed(1)}%</span>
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
            <span>Minimum model probability: {minProbability.toFixed(0)}%</span>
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
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Recommended Picks</h2>
            <p>
              Showing {filteredPicks.length} of {picks.length} recommended picks.
            </p>
          </div>
          <button className="secondary-button" onClick={() => setShowRawTable((current) => !current)}>
            <Table2 size={16} />
            {showRawTable ? 'Hide raw table' : 'Show raw table'}
          </button>
        </div>

        {filteredPicks.length ? (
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
                  <button className="secondary-button compact-button" onClick={() => updatePickStatus(pick, 'Viewed')}>
                    Viewed
                  </button>
                  <button className="secondary-button compact-button" onClick={() => updatePickStatus(pick, 'Skipped')}>
                    Skip
                  </button>
                  <button className="secondary-button compact-button" onClick={() => updatePickStatus(pick, 'Odds Moved')}>
                    <Save size={14} />
                    Odds moved
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No picks match these filters"
            body="Try lowering the edge or model probability filters, or generate picks again after lineups and odds refresh."
          />
        )}

        {statusMessage ? <p className="action-message">{statusMessage}</p> : null}

        {showRawTable ? (
          <div className="table-card raw-table-card">
            <table>
              <thead>
                <tr>
                  <th>Batter</th>
                  <th>Team</th>
                  <th>Opponent</th>
                  <th>Book</th>
                  <th>Odds</th>
                  <th>Model</th>
                  <th>Implied</th>
                  <th>Edge</th>
                  <th>Stake</th>
                </tr>
              </thead>
              <tbody>
                {filteredPicks.map((pick, index) => (
                  <tr key={`${pick.batter_name}-raw-${index}`}>
                    <td data-label="Batter"><PlayerIdentity playerId={pick.batter_id} name={pick.batter_name} /></td>
                    <td data-label="Team"><TeamBadge team={pick.team} /></td>
                    <td data-label="Opponent"><TeamBadge team={pick.opponent} /></td>
                    <td data-label="Book">{pick.sportsbook ?? 'N/A'}</td>
                    <td data-label="Odds">{formatOdds(pick.american_odds)}</td>
                    <td data-label="Model">{formatPercent(pick.calibrated_hit_probability_pct)}</td>
                    <td data-label="Implied">{formatPercent(pick.sportsbook_implied_probability_pct)}</td>
                    <td data-label="Edge">{formatPercent(pick.model_edge_pct)}</td>
                    <td data-label="Stake">{formatCurrency(pick.suggested_stake_dollars)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Watchlist</h2>
            <p>High-edge rows with a model prediction, but blocked from official recommendations by data-quality gates.</p>
          </div>
        </div>
        {filteredWatchlist.length ? (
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
        ) : (
          <EmptyState
            title="No watchlist rows"
            body="High-edge partial-data rows will appear here for manual review."
          />
        )}
      </section>

      <PickDetailDrawer pick={selectedPick} onClose={() => setSelectedPick(null)} />
    </>
  )
}
