

import { useEffect, useState } from 'react'
import { BarChart3, CircleDollarSign, RefreshCw, Save, TrendingUp, WalletCards } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import { API_BASE_URL } from '../lib/api'
import { formatCurrency, formatPercent } from '../lib/formatters'
import type { BankrollPayload, BetSummary } from '../types/dashboard'

export default function BankrollPage({
  bankroll,
  betSummary,
  onRefresh,
}: {
  bankroll: BankrollPayload
  betSummary: BetSummary
  onRefresh: () => Promise<void>
}) {
  const [settings, setSettings] = useState({ ...bankroll.settings })
  const [isSaving, setIsSaving] = useState(false)
  const [actionMessage, setActionMessage] = useState<string | null>(null)

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSettings({ ...bankroll.settings })
  }, [bankroll])

  const unitSize = settings.current_bankroll * (settings.unit_pct / 100)
  const profitLoss = settings.current_bankroll - settings.starting_bankroll
  const roiPct = settings.starting_bankroll ? (profitLoss / settings.starting_bankroll) * 100 : 0

  function updateSetting(key: keyof BankrollPayload['settings'], value: number) {
    setSettings((currentSettings) => ({
      ...currentSettings,
      [key]: value,
    }))
  }

  async function saveSettings() {
    setIsSaving(true)
    setActionMessage(null)

    try {
      const response = await fetch(`${API_BASE_URL}/api/bankroll`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(settings),
      })

      if (!response.ok) {
        throw new Error(`Save bankroll settings failed with ${response.status}`)
      }

      setActionMessage('Bankroll settings saved.')
      await onRefresh()
    } catch (error) {
      setActionMessage(error instanceof Error ? error.message : 'Unknown bankroll save error')
    } finally {
      setIsSaving(false)
    }
  }

  async function syncFromSettledBets() {
    setIsSaving(true)
    setActionMessage(null)

    try {
      const response = await fetch(`${API_BASE_URL}/api/bankroll/sync-from-bets`, { method: 'POST' })

      if (!response.ok) {
        throw new Error(`Bankroll sync failed with ${response.status}`)
      }

      const payload = await response.json()
      setSettings(payload.settings)
      setActionMessage('Current bankroll synced from settled bets.')
      await onRefresh()
    } catch (error) {
      setActionMessage(error instanceof Error ? error.message : 'Unknown bankroll sync error')
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <>
      <section className="metric-grid">
        <MetricCard label="Current Bankroll" value={formatCurrency(settings.current_bankroll)} icon={<WalletCards size={22} />} tone="green" />
        <MetricCard label="Unit Size" value={formatCurrency(unitSize)} icon={<CircleDollarSign size={22} />} tone="neutral" />
        <MetricCard label="Net P/L" value={formatCurrency(profitLoss)} icon={<TrendingUp size={22} />} tone={profitLoss >= 0 ? 'green' : 'red'} />
        <MetricCard label="ROI" value={formatPercent(roiPct)} icon={<BarChart3 size={22} />} tone={roiPct >= 0 ? 'green' : 'red'} />
      </section>

      <section className="content-grid two-column-main">
        <div className="panel">
          <div className="panel-header">
            <div>
              <h2>Bankroll Settings</h2>
              <p>Edit the staking settings used by recommended-pick stake sizing.</p>
            </div>
            <div className="button-row">
              <button className="secondary-button" onClick={syncFromSettledBets} disabled={isSaving}>
                <RefreshCw className={isSaving ? 'spin-icon-small' : undefined} size={16} />
                {isSaving ? 'Working...' : 'Sync from settled bets'}
              </button>
              <button className="primary-button" onClick={saveSettings} disabled={isSaving}>
                <Save size={16} />
                {isSaving ? 'Saving...' : 'Save settings'}
              </button>
            </div>
          </div>

          {actionMessage ? <p className="action-message">{actionMessage}</p> : null}

          <div className="filter-grid">
            <label className="filter-control">
              <span>Starting bankroll</span>
              <input
                type="number"
                step="50"
                value={settings.starting_bankroll}
                onChange={(event) => updateSetting('starting_bankroll', Number(event.target.value))}
              />
            </label>

            <label className="filter-control">
              <span>Current bankroll</span>
              <input
                type="number"
                step="50"
                value={settings.current_bankroll}
                onChange={(event) => updateSetting('current_bankroll', Number(event.target.value))}
              />
            </label>

            <label className="filter-control">
              <span>Unit % of bankroll</span>
              <input
                type="number"
                step="0.25"
                value={settings.unit_pct}
                onChange={(event) => updateSetting('unit_pct', Number(event.target.value))}
              />
            </label>

            <label className="filter-control">
              <span>Standard pick units</span>
              <input
                type="number"
                step="0.25"
                value={settings.standard_units}
                onChange={(event) => updateSetting('standard_units', Number(event.target.value))}
              />
            </label>

            <label className="filter-control">
              <span>Strong edge units</span>
              <input
                type="number"
                step="0.25"
                value={settings.strong_edge_units}
                onChange={(event) => updateSetting('strong_edge_units', Number(event.target.value))}
              />
            </label>

            <label className="filter-control">
              <span>Strong edge threshold %</span>
              <input
                type="number"
                step="0.5"
                value={settings.strong_edge_threshold_pct}
                onChange={(event) => updateSetting('strong_edge_threshold_pct', Number(event.target.value))}
              />
            </label>

            <label className="filter-control">
              <span>Max units per pick</span>
              <input
                type="number"
                step="0.25"
                value={settings.max_units_per_pick}
                onChange={(event) => updateSetting('max_units_per_pick', Number(event.target.value))}
              />
            </label>
          </div>
        </div>

        <aside className="panel side-panel">
          <h2>Bet Log Impact</h2>
          <div className="stacked-stat">
            <span>Logged bets</span>
            <strong>{betSummary.logged_bets}</strong>
          </div>
          <div className="stacked-stat">
            <span>Pending exposure</span>
            <strong>{formatCurrency(betSummary.pending_exposure)}</strong>
          </div>
          <div className="stacked-stat">
            <span>Settled bets</span>
            <strong>{betSummary.settled_bets}</strong>
          </div>
          <div className="stacked-stat">
            <span>Settled P/L</span>
            <strong>{formatCurrency(betSummary.settled_profit_loss)}</strong>
          </div>
          <div className="stacked-stat">
            <span>Settled ROI</span>
            <strong>{formatPercent(betSummary.settled_roi_pct)}</strong>
          </div>
        </aside>
      </section>
    </>
  )
}
