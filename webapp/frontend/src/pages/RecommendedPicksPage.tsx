

import { useEffect, useState } from 'react'
import { Activity, BarChart3, RotateCcw, ShieldCheck, Table2, Target } from 'lucide-react'
import EmptyState from '../components/EmptyState'
import MetricCard from '../components/MetricCard'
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

function formatStat(value?: number | null, digits = 3) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return 'N/A'
  return Number(value).toFixed(digits).replace(/^0(?=\.)/, '')
}

function formatRate(value?: number | null) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return 'N/A'
  const numeric = Number(value)
  return formatPercent(Math.abs(numeric) <= 1 ? numeric * 100 : numeric)
}

function dataQualityLabel(value?: string | null) {
  if (!value) return 'Unknown'
  return value
    .split(/[_\s-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ')
}

function pickReason(pick: PickRow) {
  if (tierLabel(pick).toLowerCase().includes('recommended')) {
    if (pick.data_quality_flag === 'complete') return 'Official play with complete matchup data.'
    return 'Official play from the current model and market board.'
  }

  return pick.price_target ?? pick.watchlist_reason ?? pick.radar_reason ?? 'Worth tracking before logging a bet.'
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
  const [selectedBoardKey, setSelectedBoardKey] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [savingPickKey, setSavingPickKey] = useState<string | null>(null)
  const [activePickTab, setActivePickTab] = useState<'recommended' | 'watchlist' | 'radar' | 'all'>('recommended')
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
  const recommendedEmptyBody = picks.length
    ? 'The current filters are hiding the official plays. Reset filters or loosen the edge and probability settings.'
    : "No official plays are on the board right now. That usually means lineups, matched odds, price, or model gates are not all lined up yet."
  const watchlistEmptyBody = watchlistPicks.length
    ? 'The current filters are hiding watchlist rows. Reset filters to review candidates that need manual review.'
    : 'No watchlist candidates are available in the latest board.'
  const radarEmptyBody = radarBetPicks.length
    ? 'The current filters are hiding radar rows. Reset filters to review price targets and near-misses.'
    : 'Radar fills when the model has playable-looking rows that need a better price or one more data check.'
  const topRadarRows = pickRadarRows.slice(0, 8)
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

  const selectedBoardPick =
    allFilteredPicks.find((pick) => rowKey(pick) === selectedBoardKey) ?? spotlightPick

  const boardStatusText = allPickRows.length
    ? `${picks.length} official ${picks.length === 1 ? 'play' : 'plays'}, ${watchlistPicks.length} watchlist ${watchlistPicks.length === 1 ? 'candidate' : 'candidates'}, and ${radarBetPicks.length} radar ${radarBetPicks.length === 1 ? 'target' : 'targets'} from the latest board.`
    : 'No board is loaded yet. Generate picks after lineups and odds refresh to populate this page.'

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMinEdge(0)
    setMinProbability(0)
    setMaxImpliedProbability(null)
  }, [preferences])

  useEffect(() => {
    if (!allFilteredPicks.length) {
      setSelectedBoardKey(null)
      return
    }

    const hasSelectedPick = allFilteredPicks.some((pick) => rowKey(pick) === selectedBoardKey)
    if (!hasSelectedPick) {
      setSelectedBoardKey(rowKey(allFilteredPicks[0]))
    }
  }, [allFilteredPicks, selectedBoardKey])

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
                aria-selected={activePickTab === key}
                type="button"
              >
                {label}
                <span>{count}</span>
              </button>
            ))}
          </div>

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

          {boardRows.length ? (
            <div className="pick-board-list">
              {boardRows.map((pick, index) => {
                const key = `${rowKey(pick)}-${index}`
                const isSelected = selectedBoardPick && rowKey(selectedBoardPick) === rowKey(pick)
                return (
                  <article
                    className={isSelected ? 'pick-board-row is-selected' : 'pick-board-row'}
                    key={key}
                    onClick={() => setSelectedBoardKey(rowKey(pick))}
                  >
                    <div className="pick-board-player">
                      <PlayerHeadshot playerId={pick.batter_id} name={pick.batter_name} size="md" />
                      <div>
                        <div className="pick-board-name-row">
                          <h3>{pick.batter_name ?? 'Unknown batter'}</h3>
                          <span className={tierClass(pick)}>{tierLabel(pick)}</span>
                        </div>
                        <div className="pick-board-matchup">
                          <TeamBadge team={pick.team} />
                          <span>vs</span>
                          <TeamBadge team={pick.opponent} />
                          {pick.batting_order ? <span>Batting {pick.batting_order}</span> : null}
                        </div>
                        <p>{pickReason(pick)}</p>
                      </div>
                    </div>

                    <div className="pick-board-price">
                      <span>{pick.sportsbook ?? pick.best_book ?? 'Book TBD'}</span>
                      <strong>{formatOdds(pick.american_odds ?? pick.best_odds)}</strong>
                      <small>{pick.suggested_units?.toFixed(2) ?? '0.00'}u · {formatCurrency(pick.suggested_stake_dollars)}</small>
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
                        <strong className={(pick.model_edge_pct ?? 0) >= 0 ? 'positive-number' : 'negative-number'}>
                          {formatPercent(pick.model_edge_pct)}
                        </strong>
                      </div>
                    </div>

                    <div className="pick-board-actions">
                      <button
                        className="secondary-button compact-button"
                        onClick={(event) => {
                          event.stopPropagation()
                          setSelectedPick(pick)
                        }}
                        type="button"
                      >
                        Details
                      </button>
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
            <div className="table-card raw-table-card recommended-advanced-table">
              <table>
                <thead>
                  <tr>
                    <th>Batter</th>
                    <th>Tier</th>
                    <th>Team</th>
                    <th>Opponent</th>
                    <th>Book</th>
                    <th>Odds</th>
                    <th>Blended</th>
                    <th>Model</th>
                    <th>Implied</th>
                    <th>Blend Edge</th>
                    <th>Stake</th>
                  </tr>
                </thead>
                <tbody>
                  {allFilteredPicks.map((pick, index) => (
                    <tr key={`${pick.batter_name}-raw-${index}`}>
                      <td data-label="Batter"><PlayerIdentity playerId={pick.batter_id} name={pick.batter_name} /></td>
                      <td data-label="Tier">{tierLabel(pick)}</td>
                      <td data-label="Team"><TeamBadge team={pick.team} /></td>
                      <td data-label="Opponent"><TeamBadge team={pick.opponent} /></td>
                      <td data-label="Book">{pick.sportsbook ?? 'Unknown book'}</td>
                      <td data-label="Odds">{formatOdds(pick.american_odds)}</td>
                      <td data-label="Blended">{formatPercent(pickProbability(pick))}</td>
                      <td data-label="Model">{formatPercent(pick.calibrated_hit_probability_pct)}</td>
                      <td data-label="Implied">{formatPercent(pick.sportsbook_implied_probability_pct)}</td>
                      <td data-label="Blend Edge">{formatPercent(pick.model_edge_pct)}</td>
                      <td data-label="Stake">{formatCurrency(pick.suggested_stake_dollars)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </div>

        <aside className="panel pick-evidence-rail">
          {selectedBoardPick ? (
            <>
              <div className="pick-evidence-rail-player">
                <PlayerHeadshot playerId={selectedBoardPick.batter_id} name={selectedBoardPick.batter_name} size="lg" />
                <div>
                  <span className={tierClass(selectedBoardPick)}>{tierLabel(selectedBoardPick)}</span>
                  <h2>{selectedBoardPick.batter_name ?? 'Selected pick'}</h2>
                  <div className="pick-board-matchup">
                    <TeamBadge team={selectedBoardPick.team} />
                    <span>vs</span>
                    <TeamBadge team={selectedBoardPick.opponent} />
                  </div>
                </div>
              </div>

              <div className="pick-evidence-callout">
                <span>Why this row matters</span>
                <strong>{pickReason(selectedBoardPick)}</strong>
                <button className="primary-button compact-button" onClick={() => setSelectedPick(selectedBoardPick)} type="button">
                  Open full evidence
                </button>
              </div>

              <div className="pick-evidence-mini-grid">
                <div>
                  <span>Model</span>
                  <strong>{formatPercent(pickProbability(selectedBoardPick))}</strong>
                </div>
                <div>
                  <span>Market</span>
                  <strong>{formatPercent(selectedBoardPick.sportsbook_implied_probability_pct)}</strong>
                </div>
                <div>
                  <span>Edge</span>
                  <strong>{formatPercent(selectedBoardPick.model_edge_pct)}</strong>
                </div>
                <div>
                  <span>Stake</span>
                  <strong>{selectedBoardPick.suggested_units?.toFixed(2) ?? '0.00'}u</strong>
                </div>
              </div>

              <section className="pick-rail-section">
                <h3>Hitter Form</h3>
                <div className="pick-rail-stat-list">
                  <div><span>Last 7 hit rate</span><strong>{formatRate(selectedBoardPick.batter_last_7_games_hit_rate)}</strong></div>
                  <div><span>wOBA</span><strong>{formatStat(selectedBoardPick.batter_season_woba_before)}</strong></div>
                  <div><span>xwOBA</span><strong>{formatStat(selectedBoardPick.batter_season_xwoba_before)}</strong></div>
                  <div><span>Avg EV</span><strong>{selectedBoardPick.batter_season_avg_exit_velocity_before?.toFixed(1) ?? 'N/A'}</strong></div>
                </div>
              </section>

              <section className="pick-rail-section">
                <h3>Pitcher Vulnerability</h3>
                <div className="pick-rail-stat-list">
                  <div><span>xwOBA allowed</span><strong>{formatStat(selectedBoardPick.opp_pitcher_season_xwoba_allowed_before)}</strong></div>
                  <div><span>Hard-hit allowed</span><strong>{formatRate(selectedBoardPick.opp_pitcher_season_hard_hit_rate_allowed_before)}</strong></div>
                  <div><span>Barrel allowed</span><strong>{formatRate(selectedBoardPick.opp_pitcher_season_barrel_rate_allowed_before)}</strong></div>
                  <div><span>Data quality</span><strong>{dataQualityLabel(selectedBoardPick.data_quality_flag)}</strong></div>
                </div>
              </section>

              <section className="pick-rail-section">
                <h3>Market Check</h3>
                <div className="pick-rail-stat-list">
                  <div><span>Best book</span><strong>{selectedBoardPick.sportsbook ?? selectedBoardPick.best_book ?? 'Unknown'}</strong></div>
                  <div><span>Price</span><strong>{formatOdds(selectedBoardPick.american_odds ?? selectedBoardPick.best_odds)}</strong></div>
                  <div><span>Books found</span><strong>{selectedBoardPick.available_books_count ?? 'Unknown'}</strong></div>
                  <div><span>Target</span><strong>{selectedBoardPick.price_target ?? 'Playable now'}</strong></div>
                </div>
              </section>
            </>
          ) : (
            <EmptyState title="No pick selected" body="The board will explain the strongest current row once picks are available." />
          )}
        </aside>
      </section>

      <section className="panel compact-radar-panel">
        <div className="panel-header">
          <div>
            <h2>Price Targets</h2>
            <p>Near-misses and better-price candidates from the radar.</p>
          </div>
          <span className="status-badge">{pickRadarRows.length} tracked</span>
        </div>

        {topRadarRows.length ? (
          <div className="compact-radar-list">
            {topRadarRows.slice(0, 6).map((row, index) => (
              <button
                className="compact-radar-row"
                key={`${row.batter_id ?? row.batter_name}-${row.team}-${row.sportsbook}-${index}`}
                onClick={() => setSelectedPick(row as PickRow)}
                type="button"
              >
                <PlayerIdentity playerId={row.batter_id} name={row.batter_name} />
                <div className="radar-matchup-row">
                  <TeamBadge team={row.team} />
                  <span>vs</span>
                  <TeamBadge team={row.opponent} />
                </div>
                <strong>{formatOdds(row.best_odds ?? row.american_odds)}</strong>
                <span>{row.price_target ?? row.radar_reason ?? 'Watch price'}</span>
                <em className={radarStatusClass(row.radar_status)}>{row.radar_status ?? 'Radar'}</em>
              </button>
            ))}
          </div>
        ) : (
          <EmptyState title="No price targets yet" body="Radar rows will appear here when the board finds near-misses or better-price candidates." />
        )}
      </section>

      <PickDetailDrawer pick={selectedPick} onClose={() => setSelectedPick(null)} />
    </>
  )
}
