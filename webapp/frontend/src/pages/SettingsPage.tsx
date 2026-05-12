import { useEffect, useState } from 'react'
import { Save, ShieldCheck } from 'lucide-react'
import { apiFetch } from '../lib/api'
import { formatOdds } from '../lib/formatters'
import type { PreferencesPayload } from '../types/dashboard'

export default function SettingsPage({
  preferencesPayload,
  onRefresh,
}: {
  preferencesPayload: PreferencesPayload | null
  onRefresh: () => Promise<void>
}) {
  const [selectedBooks, setSelectedBooks] = useState<string[]>([])
  const [hideUnpreferred, setHideUnpreferred] = useState(false)
  const [strategyMode, setStrategyMode] = useState('balanced')
  const [minEdge, setMinEdge] = useState(2)
  const [minProbability, setMinProbability] = useState(60)
  const [maxImpliedProbability, setMaxImpliedProbability] = useState<number | ''>('')
  const [minAmericanOdds, setMinAmericanOdds] = useState<number | ''>('')
  const [message, setMessage] = useState<string | null>(null)
  const [messageTone, setMessageTone] = useState<'info' | 'danger'>('info')
  const [isSaving, setIsSaving] = useState(false)

  useEffect(() => {
    if (!preferencesPayload) return
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSelectedBooks(preferencesPayload.preferences.preferred_sportsbooks ?? [])
    setHideUnpreferred(preferencesPayload.preferences.hide_unpreferred_books ?? false)
    setStrategyMode(preferencesPayload.preferences.strategy_mode ?? 'balanced')
    setMinEdge(preferencesPayload.preferences.min_edge_pct ?? 2)
    setMinProbability(preferencesPayload.preferences.min_probability_pct ?? 60)
    setMaxImpliedProbability(preferencesPayload.preferences.max_implied_probability_pct ?? '')
    setMinAmericanOdds(preferencesPayload.preferences.min_american_odds ?? '')
  }, [preferencesPayload])

  function toggleBook(book: string) {
    setSelectedBooks((current) =>
      current.includes(book) ? current.filter((item) => item !== book) : [...current, book],
    )
  }

  async function savePreferences() {
    setIsSaving(true)
    setMessage(null)
    setMessageTone('info')
    try {
      if (minEdge < 0) {
        setMessageTone('danger')
        setMessage('Minimum edge cannot be negative.')
        return
      }
      if (minProbability < 0 || minProbability > 100) {
        setMessageTone('danger')
        setMessage('Minimum probability must be between 0% and 100%.')
        return
      }
      if (maxImpliedProbability !== '' && (maxImpliedProbability < 0 || maxImpliedProbability > 100)) {
        setMessageTone('danger')
        setMessage('Max implied probability must be between 0% and 100%.')
        return
      }
      if (minAmericanOdds !== '' && minAmericanOdds === 0) {
        setMessageTone('danger')
        setMessage('American odds cannot be 0.')
        return
      }

      const response = await apiFetch('/api/preferences', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          preferred_sportsbooks: selectedBooks,
          hide_unpreferred_books: hideUnpreferred,
          strategy_mode: strategyMode,
          min_edge_pct: minEdge,
          min_probability_pct: minProbability,
          max_implied_probability_pct: maxImpliedProbability === '' ? null : maxImpliedProbability,
          min_american_odds: minAmericanOdds === '' ? null : minAmericanOdds,
        }),
      })
      if (!response.ok) {
        throw new Error(`Save preferences failed with ${response.status}`)
      }
      setMessage('Preferences saved.')
      await onRefresh()
    } catch (error) {
      setMessageTone('danger')
      setMessage(error instanceof Error ? error.message : 'Unknown preference save error')
    } finally {
      setIsSaving(false)
    }
  }

  const availableBooks = preferencesPayload?.available_sportsbooks ?? []
  const strategyProfiles = preferencesPayload?.strategy_profiles ?? {}
  const activeStrategyProfile = strategyProfiles[strategyMode]
  const recommendationRules = preferencesPayload?.recommendation_rules
  const portfolioRules = recommendationRules?.portfolio
  const tuningBasis = recommendationRules?.latest_tuning_basis

  function selectStrategyMode(mode: string) {
    setStrategyMode(mode)
    const profile = strategyProfiles[mode]
    if (profile && mode !== 'custom') {
      setMinEdge(profile.min_edge_pct)
      setMinProbability(profile.min_probability_pct)
      setMaxImpliedProbability(profile.max_implied_probability_pct ?? '')
      setMinAmericanOdds(profile.min_american_odds ?? '')
    }
  }

  const priceRuleText = minAmericanOdds === ''
    ? 'No American-odds floor.'
    : `American odds must be ${formatOdds(minAmericanOdds)} or better.`

  return (
    <>
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Pick Preferences</h2>
            <p>Choose preferred sportsbooks and the default filters for this account.</p>
          </div>
          <button className="primary-button" onClick={savePreferences} disabled={isSaving}>
            <Save size={16} />
            {isSaving ? 'Saving...' : 'Save preferences'}
          </button>
        </div>

        {message ? (
          <p className={messageTone === 'danger' ? 'action-message danger-message' : 'action-message'}>
            {message}
          </p>
        ) : null}

        <div className="filter-grid">
          <label className="filter-control">
            <span>Strategy mode</span>
            <select value={strategyMode} onChange={(event) => selectStrategyMode(event.target.value)}>
              {Object.entries(strategyProfiles).map(([mode, profile]) => (
                <option key={mode} value={mode}>
                  {profile.label}
                </option>
              ))}
            </select>
          </label>
          <label className="filter-control">
            <span>Minimum edge %</span>
            <input
              type="number"
              step="0.25"
              value={minEdge}
              disabled={strategyMode !== 'custom'}
              onChange={(event) => setMinEdge(Number(event.target.value))}
            />
          </label>
          <label className="filter-control">
            <span>Minimum blended probability %</span>
            <input
              type="number"
              step="1"
              value={minProbability}
              disabled={strategyMode !== 'custom'}
              onChange={(event) => setMinProbability(Number(event.target.value))}
            />
          </label>
          <label className="filter-control">
            <span>Max implied probability %</span>
            <input
              type="number"
              step="1"
              placeholder="Any"
              value={maxImpliedProbability}
              disabled={strategyMode !== 'custom'}
              onChange={(event) => setMaxImpliedProbability(event.target.value === '' ? '' : Number(event.target.value))}
            />
          </label>
          <label className="filter-control">
            <span>Worst acceptable odds</span>
            <input
              type="number"
              step="1"
              placeholder="Any"
              value={minAmericanOdds}
              disabled={strategyMode !== 'custom'}
              onChange={(event) => setMinAmericanOdds(event.target.value === '' ? '' : Number(event.target.value))}
            />
          </label>
          <label className="filter-control toggle-control">
            <span>
              <strong>Only show preferred books</strong>
              <small>Hide books outside your selected list.</small>
            </span>
            <input type="checkbox" checked={hideUnpreferred} onChange={(event) => setHideUnpreferred(event.target.checked)} />
            <i className="toggle-switch" aria-hidden="true" />
          </label>
        </div>
        {activeStrategyProfile ? (
          <p className="muted">
            {activeStrategyProfile.description} Current filters: edge {minEdge.toFixed(1)}%+, probability {minProbability.toFixed(0)}%+
            {maxImpliedProbability === '' ? ', any implied probability.' : `, implied ${Number(maxImpliedProbability).toFixed(0)}% or lower.`}
            {' '}{priceRuleText}
          </p>
        ) : null}

        <div className="book-chip-grid">
          {availableBooks.map((book) => (
            <button
              key={book}
              className={selectedBooks.includes(book) ? 'book-chip is-selected' : 'book-chip'}
              onClick={() => toggleBook(book)}
              type="button"
              aria-pressed={selectedBooks.includes(book)}
            >
              {book}
            </button>
          ))}
        </div>
      </section>

      <section className="panel rule-monitor-panel">
        <div className="panel-header">
          <div>
            <h2>Recommendation Rule Monitor</h2>
            <p>Current bucket, lineup, and portfolio rules used by the live board.</p>
          </div>
          <span className="status-badge ok"><ShieldCheck size={14} /> Current</span>
        </div>

        <div className="rule-monitor-grid">
          <div>
            <span>Active strategy</span>
            <strong>{activeStrategyProfile?.label ?? strategyMode}</strong>
            <p>{activeStrategyProfile?.description ?? 'Custom thresholds are active.'}</p>
          </div>
          <div>
            <span>Official gate</span>
            <strong>{minEdge.toFixed(2)}% edge · {minProbability.toFixed(0)}% model</strong>
            <p>
              {maxImpliedProbability === '' ? 'No implied-probability cap.' : `Market implied must be ${Number(maxImpliedProbability).toFixed(0)}% or lower.`}
              {' '}{priceRuleText}
            </p>
          </div>
          <div>
            <span>Lower lineup gate</span>
            <strong>
              7th: {recommendationRules?.lineup_slot_rules?.slot_7?.min_edge_pct.toFixed(1) ?? '3.0'}% edge +
              {' '}
              {recommendationRules?.lineup_slot_rules?.slot_7?.min_probability_pct.toFixed(0) ?? '60'}% model · 8-9:
              {' '}
              {recommendationRules?.lineup_slot_rules?.slots_8_9?.min_edge_pct.toFixed(1) ?? '4.0'}% +
              {' '}
              {recommendationRules?.lineup_slot_rules?.slots_8_9?.min_probability_pct.toFixed(0) ?? '60'}% model
            </strong>
            <p>Bottom-order hitters need stronger edge and model probability to qualify.</p>
          </div>
          <div>
            <span>Portfolio cap</span>
            <strong>
              {portfolioRules?.max_official_per_team_game ?? 3}/team-game · {portfolioRules?.max_official_per_game ?? 5}/game
            </strong>
            <p>
              Third same-team pick stakes at {Math.round((portfolioRules?.third_team_game_stake_multiplier ?? 0.75) * 100)}%;
              overflow moves to {portfolioRules?.overflow_tier ?? 'Watchlist'}.
            </p>
          </div>
        </div>

        {tuningBasis ? (
          <p className="rule-monitor-note">
            Latest tuning: {tuningBasis.balanced_profile ?? 'See threshold tuning report.'}
            {tuningBasis.note ? ` ${tuningBasis.note}` : ''}
          </p>
        ) : null}
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Login Access</h2>
            <p>{preferencesPayload?.password_management ?? 'Logins are controlled by Railway environment variables.'}</p>
          </div>
          <span className="status-badge warn"><ShieldCheck size={14} /> Railway env</span>
        </div>
      </section>
    </>
  )
}
