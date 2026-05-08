import { useEffect, useMemo, useState, type CSSProperties } from 'react'
import { Activity, BarChart3, CircleDollarSign, Gauge, RefreshCw, Save, TrendingDown, TrendingUp, WalletCards } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import { apiFetch } from '../lib/api'
import { formatCurrency, formatPercent } from '../lib/formatters'
import type { BankrollPayload, BetLogRow, BetSummary, PerformanceGroupRow, PerformancePayload } from '../types/dashboard'

type BankrollPoint = {
  date: string
  shortDate: string
  dailyProfit: number
  cumulativeProfit: number
  bankroll: number
  drawdown: number
  drawdownPct: number
  wins: number
  losses: number
  settledBets: number
}

type ExposureRow = {
  group: string
  exposure: number
  openBets: number
  avgStake: number
  pct: number
}

type StrategyRiskRow = ExposureRow & {
  avgUnits: number
  historyRoiPct?: number | null
}

type StakeBucket = {
  key: string
  label: string
  detail: string
  count: number
  stake: number
  pct: number
}

function asNumber(value?: number | string | null) {
  const numeric = Number(value ?? 0)
  return Number.isFinite(numeric) ? numeric : 0
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

function formatUnits(value?: number | null) {
  const numeric = asNumber(value)
  return `${numeric.toFixed(numeric >= 10 ? 1 : 2)}u`
}

function formatCompactCurrency(value?: number | null) {
  const numeric = asNumber(value)
  const absValue = Math.abs(numeric)
  if (absValue >= 1000) return `$${(numeric / 1000).toFixed(1)}k`
  return formatCurrency(numeric)
}

function groupLabel(value?: string | null) {
  if (!value) return 'Untracked'
  return value
    .split(/[_\s-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ')
}

function normalizeGroup(value?: string | null) {
  return String(value || 'untracked').trim().toLowerCase()
}

function shortDate(value?: string | null) {
  if (!value) return 'Unknown'
  const parts = value.split('-')
  if (parts.length === 3) return `${parts[1]}/${parts[2]}`
  return value
}

function betDate(bet: BetLogRow) {
  return bet.game_date || bet.bet_date || 'Unknown'
}

function isSettledBet(bet: BetLogRow) {
  return String(bet.status || '').toLowerCase() === 'settled'
}

function isOpenBet(bet: BetLogRow) {
  return !isSettledBet(bet)
}

function toneForValue(value: number) {
  if (value > 0) return 'good'
  if (value < 0) return 'bad'
  return 'neutral'
}

function toneForRisk(value: number, warning: number, danger: number) {
  if (value >= danger) return 'danger'
  if (value >= warning) return 'warn'
  return 'ok'
}

function buildBankrollSeries(startingBankroll: number, rows: PerformanceGroupRow[], bets: BetLogRow[]) {
  const resultsByDate = new Map<string, { wins: number; losses: number; settledBets: number; profit: number }>()

  bets.forEach((bet) => {
    if (!isSettledBet(bet)) return
    const date = betDate(bet)
    const existing = resultsByDate.get(date) ?? { wins: 0, losses: 0, settledBets: 0, profit: 0 }
    existing.settledBets += 1
    existing.profit += asNumber(bet.profit_loss_dollars)
    if (String(bet.result || '').toLowerCase() === 'win') existing.wins += 1
    if (String(bet.result || '').toLowerCase() === 'loss') existing.losses += 1
    resultsByDate.set(date, existing)
  })

  const performanceByDate = new Map(
    rows
      .filter((row) => asNumber(row.settled_bets) > 0)
      .map((row) => [String(row.group ?? ''), row]),
  )
  const dates = Array.from(new Set([...performanceByDate.keys(), ...resultsByDate.keys()])).filter(Boolean)

  const dailyRows = dates
    .map((date) => {
      const row = performanceByDate.get(date)
      const matched = resultsByDate.get(date)
      const wins = matched?.wins ?? asNumber(row?.wins)
      const settledBets = matched?.settledBets ?? asNumber(row?.settled_bets)
      return {
        date,
        dailyProfit: matched?.profit ?? asNumber(row?.profit_loss_dollars),
        wins,
        losses: matched?.losses ?? Math.max(0, settledBets - wins),
        settledBets,
      }
    })
    .filter((row) => row.settledBets > 0)

  const fallbackRows = Array.from(resultsByDate.entries()).map(([date, result]) => ({
    date,
    dailyProfit: result.profit,
    wins: result.wins,
    losses: result.losses,
    settledBets: result.settledBets,
  }))

  let cumulativeProfit = 0
  let peak = startingBankroll

  return (dailyRows.length ? dailyRows : fallbackRows)
    .sort((a, b) => a.date.localeCompare(b.date))
    .map((row) => {
      cumulativeProfit += row.dailyProfit
      const bankroll = startingBankroll + cumulativeProfit
      peak = Math.max(peak, bankroll)
      const drawdown = Math.max(0, peak - bankroll)
      return {
        ...row,
        shortDate: shortDate(row.date),
        cumulativeProfit,
        bankroll,
        drawdown,
        drawdownPct: peak ? (drawdown / peak) * 100 : 0,
      }
    })
}

function buildExposureRows(openBets: BetLogRow[], totalExposure: number, groupKey: (bet: BetLogRow) => string | undefined): ExposureRow[] {
  const exposureByGroup = new Map<string, { exposure: number; openBets: number }>()

  openBets.forEach((bet) => {
    const group = groupLabel(groupKey(bet))
    const existing = exposureByGroup.get(group) ?? { exposure: 0, openBets: 0 }
    existing.exposure += asNumber(bet.stake_dollars)
    existing.openBets += 1
    exposureByGroup.set(group, existing)
  })

  return Array.from(exposureByGroup.entries())
    .map(([group, row]) => ({
      group,
      exposure: row.exposure,
      openBets: row.openBets,
      avgStake: row.openBets ? row.exposure / row.openBets : 0,
      pct: totalExposure ? (row.exposure / totalExposure) * 100 : 0,
    }))
    .sort((a, b) => b.exposure - a.exposure)
}

function buildStrategyRiskRows(openBets: BetLogRow[], totalExposure: number, historyRows: PerformanceGroupRow[]): StrategyRiskRow[] {
  const exposureByStrategy = new Map<string, { exposure: number; openBets: number; units: number; source: string | null }>()
  const historyByStrategy = new Map(historyRows.map((row) => [normalizeGroup(row.group), row]))

  openBets.forEach((bet) => {
    const normalized = normalizeGroup(bet.strategy_mode)
    const existing = exposureByStrategy.get(normalized) ?? { exposure: 0, openBets: 0, units: 0, source: bet.strategy_mode ?? null }
    existing.exposure += asNumber(bet.stake_dollars)
    existing.openBets += 1
    existing.units += asNumber(bet.stake_units)
    exposureByStrategy.set(normalized, existing)
  })

  return Array.from(exposureByStrategy.entries())
    .map(([normalized, row]) => ({
      group: groupLabel(row.source),
      exposure: row.exposure,
      openBets: row.openBets,
      avgStake: row.openBets ? row.exposure / row.openBets : 0,
      avgUnits: row.openBets ? row.units / row.openBets : 0,
      pct: totalExposure ? (row.exposure / totalExposure) * 100 : 0,
      historyRoiPct: historyByStrategy.get(normalized)?.roi_pct,
    }))
    .sort((a, b) => b.exposure - a.exposure)
}

function buildStakeBuckets(bets: BetLogRow[]) {
  const buckets: StakeBucket[] = [
    { key: 'light', label: 'Light', detail: 'Under 0.75u', count: 0, stake: 0, pct: 0 },
    { key: 'standard', label: 'Standard', detail: '0.75u to 1.10u', count: 0, stake: 0, pct: 0 },
    { key: 'strong', label: 'Strong', detail: '1.10u to 1.60u', count: 0, stake: 0, pct: 0 },
    { key: 'max', label: 'Max pressure', detail: 'Over 1.60u', count: 0, stake: 0, pct: 0 },
  ]

  bets.forEach((bet) => {
    const units = asNumber(bet.stake_units)
    const bucket = units < 0.75 ? buckets[0] : units <= 1.1 ? buckets[1] : units <= 1.6 ? buckets[2] : buckets[3]
    bucket.count += 1
    bucket.stake += asNumber(bet.stake_dollars)
  })

  const total = bets.length || 1
  return buckets.map((bucket) => ({ ...bucket, pct: (bucket.count / total) * 100 }))
}

function BankrollCurveChart({ rows, startingBankroll }: { rows: BankrollPoint[]; startingBankroll: number }) {
  const [activePoint, setActivePoint] = useState<(BankrollPoint & { x: number; y: number }) | null>(null)
  if (!rows.length) return <span className="chart-empty">Settle bets to build a bankroll curve</span>
  const width = 1000
  const height = 252
  const padX = 22
  const padTop = 22
  const padBottom = 42
  const low = Math.min(startingBankroll, ...rows.map((row) => row.bankroll))
  const high = Math.max(startingBankroll, ...rows.map((row) => row.bankroll))
  const padding = Math.max(16, (high - low) * 0.18)
  const minY = low - padding
  const maxY = high + padding
  const plotWidth = width - padX * 2
  const plotHeight = height - padTop - padBottom
  const yFor = (value: number) => padTop + ((maxY - value) / (maxY - minY || 1)) * plotHeight
  const xFor = (index: number) => padX + (rows.length === 1 ? plotWidth : (index / (rows.length - 1)) * plotWidth)
  const points = rows.map((row, index) => ({ ...row, x: xFor(index), y: yFor(row.bankroll) }))
  const linePoints = points.map((point) => `${point.x},${point.y}`).join(' ')
  const areaPath = `M ${points[0].x} ${height - padBottom} L ${points.map((point) => `${point.x} ${point.y}`).join(' L ')} L ${points.at(-1)?.x ?? padX} ${height - padBottom} Z`
  const baselineY = yFor(startingBankroll)
  const gridTicks = [0, 0.33, 0.66, 1].map((tick) => maxY - (maxY - minY) * tick)
  const lastPoint = points.at(-1)
  const tooltipClassName = activePoint
    ? [
        'bankroll-chart-tooltip',
        'bankroll-curve-tooltip',
        activePoint.x < 140 ? 'is-left' : '',
        activePoint.x > width - 140 ? 'is-right' : '',
        activePoint.y < 95 ? 'is-below' : '',
      ].filter(Boolean).join(' ')
    : ''
  const tooltipStyle = activePoint
    ? ({
        '--tooltip-left': `${(activePoint.x / width) * 100}%`,
        '--tooltip-top': `${(activePoint.y / height) * 100}%`,
      } as CSSProperties)
    : undefined

  return (
    <div className="bankroll-chart-shell is-large" onMouseLeave={() => setActivePoint(null)}>
      <svg className="bankroll-curve-svg" role="img" viewBox={`0 0 ${width} ${height}`}>
        <title>Bankroll curve from {rows[0].date} to {rows.at(-1)?.date}</title>
        <defs>
          <linearGradient id="bankrollCurveArea" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#175cd3" stopOpacity="0.11" />
            <stop offset="62%" stopColor="#175cd3" stopOpacity="0.045" />
            <stop offset="100%" stopColor="#175cd3" stopOpacity="0" />
          </linearGradient>
        </defs>
        {gridTicks.map((tick) => {
          const tickY = yFor(tick)
          return (
            <g key={tick}>
              <line className="bankroll-curve-gridline" x1={padX} x2={width - padX} y1={tickY} y2={tickY} />
              <text className="bankroll-curve-axis-label" x={padX + 2} y={tickY - 7}>{formatCompactCurrency(tick)}</text>
            </g>
          )
        })}
        <line className="bankroll-curve-baseline" x1={padX} x2={width - padX} y1={baselineY} y2={baselineY} />
        <text className="bankroll-curve-baseline-label" x={width - padX - 4} y={baselineY - 8} textAnchor="end">Start {formatCompactCurrency(startingBankroll)}</text>
        <path className="bankroll-curve-area" d={areaPath} />
        <polyline className="bankroll-curve-line" points={linePoints} />
        {points.map((point) => (
          <g key={point.date}>
            <circle
              aria-label={`${point.date}: ${formatCurrency(point.bankroll)} bankroll`}
              className="bankroll-curve-hit-target"
              cx={point.x}
              cy={point.y}
              onBlur={() => setActivePoint(null)}
              onFocus={() => setActivePoint(point)}
              onMouseEnter={() => setActivePoint(point)}
              onPointerDown={() => setActivePoint(point)}
              onPointerEnter={() => setActivePoint(point)}
              r="15"
              tabIndex={0}
            />
            <circle className={activePoint?.date === point.date ? 'bankroll-curve-dot is-active' : 'bankroll-curve-dot'} cx={point.x} cy={point.y} r="4.5" />
            <text className="bankroll-curve-label" x={point.x} y={height - 13} textAnchor="middle">{point.shortDate}</text>
          </g>
        ))}
        {lastPoint ? (
          <g>
            <circle className="bankroll-curve-current-ring" cx={lastPoint.x} cy={lastPoint.y} r="9" />
            <text className="bankroll-curve-current-label" x={lastPoint.x - 10} y={lastPoint.y - 16} textAnchor="end">
              {formatCompactCurrency(lastPoint.bankroll)}
            </text>
          </g>
        ) : null}
      </svg>
      {activePoint ? (
        <div className={tooltipClassName} role="status" style={tooltipStyle}>
          <span>{activePoint.date}</span>
          <div><small>Account Value</small><strong>{formatCurrency(activePoint.bankroll)}</strong></div>
          <div><small>Daily Cash Flow</small><strong className={`is-${toneForValue(activePoint.dailyProfit)}`}>{formatCurrency(activePoint.dailyProfit)}</strong></div>
          <div><small>Drawdown</small><strong>{formatCurrency(activePoint.drawdown)} ({formatPercent(activePoint.drawdownPct)})</strong></div>
          <div><small>Settled</small><strong>{activePoint.wins}-{activePoint.losses} ({activePoint.settledBets})</strong></div>
        </div>
      ) : null}
    </div>
  )
}

function DailyCashFlowChart({ rows }: { rows: BankrollPoint[] }) {
  if (!rows.length) return <span className="chart-empty">No settled cash flow yet</span>
  const maxAbs = Math.max(1, ...rows.map((row) => Math.abs(row.dailyProfit)))

  return (
    <div className="bankroll-cashflow-chart">
      {rows.map((row) => {
        const isPositive = row.dailyProfit >= 0
        const barWidth = clamp((Math.abs(row.dailyProfit) / maxAbs) * 47, 3, 47)
        return (
          <div className={isPositive ? 'bankroll-cashflow-row is-positive' : 'bankroll-cashflow-row is-negative'} key={row.date}>
            <span className="bankroll-cashflow-date">{row.shortDate}</span>
            <div className="bankroll-cashflow-track" title={`${row.date}: ${formatCurrency(row.dailyProfit)}`}>
              <span className="bankroll-cashflow-zero" />
              <span className="bankroll-cashflow-bar" style={{ width: `${barWidth}%` }} />
            </div>
            <strong>{formatCurrency(row.dailyProfit)}</strong>
          </div>
        )
      })}
    </div>
  )
}

function ExposureByBookChart({ rows }: { rows: ExposureRow[] }) {
  const chartRows = rows.slice(0, 7)
  if (!chartRows.length) return <span className="chart-empty">No open exposure right now</span>
  const maxExposure = Math.max(1, ...chartRows.map((row) => row.exposure))

  return (
    <div className="bankroll-exposure-list">
      {chartRows.map((row) => (
        <div className={row.pct >= 35 ? 'bankroll-exposure-row is-concentrated' : 'bankroll-exposure-row'} key={row.group}>
          <div className="bankroll-exposure-label">
            <strong>{row.group}</strong>
            <span>{row.openBets} open</span>
          </div>
          <div className="bankroll-exposure-track" title={`${row.group}: ${formatCurrency(row.exposure)} (${formatPercent(row.pct)})`}>
            <span style={{ width: `${clamp((row.exposure / maxExposure) * 100, 4, 100)}%` }} />
          </div>
          <div className="bankroll-exposure-value">
            <strong>{formatCurrency(row.exposure)}</strong>
            <span>{formatPercent(row.pct)}</span>
          </div>
        </div>
      ))}
    </div>
  )
}

function RiskMeter({ value, tone }: { value: number; tone: 'ok' | 'warn' | 'danger' }) {
  return (
    <div className="bankroll-meter-track" aria-hidden="true">
      <span className={`bankroll-meter-fill is-${tone}`} style={{ width: `${clamp(value, 0, 100)}%` }} />
    </div>
  )
}

export default function BankrollPage({
  bankroll,
  betSummary,
  betRows,
  performance,
  onRefresh,
}: {
  bankroll: BankrollPayload
  betSummary: BetSummary
  betRows: BetLogRow[]
  performance: PerformancePayload | null
  onRefresh: () => Promise<void>
}) {
  const [settings, setSettings] = useState({ ...bankroll.settings })
  const [isSaving, setIsSaving] = useState(false)
  const [activeAction, setActiveAction] = useState<string | null>(null)
  const [actionMessage, setActionMessage] = useState<string | null>(null)
  const [messageTone, setMessageTone] = useState<'info' | 'danger'>('info')

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSettings({ ...bankroll.settings })
  }, [bankroll])

  const betDetails = useMemo<BetLogRow[]>(
    () => (performance?.bet_details?.length ? performance.bet_details : betRows),
    [betRows, performance?.bet_details],
  )
  const openBets = useMemo(() => betDetails.filter(isOpenBet), [betDetails])
  const settledBets = useMemo(() => betDetails.filter(isSettledBet), [betDetails])
  const unitSize = settings.current_bankroll * (settings.unit_pct / 100)
  const profitLoss = settings.current_bankroll - settings.starting_bankroll
  const roiPct = settings.starting_bankroll ? (profitLoss / settings.starting_bankroll) * 100 : 0
  const bankrollSeries = useMemo(
    () => buildBankrollSeries(settings.starting_bankroll, performance?.by_day ?? [], betDetails),
    [betDetails, performance?.by_day, settings.starting_bankroll],
  )
  const calculatedExposure = openBets.reduce((total, bet) => total + asNumber(bet.stake_dollars), 0)
  const pendingExposure = Math.max(asNumber(betSummary.pending_exposure), calculatedExposure)
  const openBetsCount = Math.max(asNumber(betSummary.pending_bets), openBets.length)
  const availableCash = settings.current_bankroll - pendingExposure
  const exposurePct = settings.current_bankroll ? (pendingExposure / settings.current_bankroll) * 100 : 0
  const exposureUnits = unitSize ? pendingExposure / unitSize : 0
  const avgOpenStake = openBets.length ? pendingExposure / openBets.length : 0
  const maxOpenStake = openBets.reduce((maxStake, bet) => Math.max(maxStake, asNumber(bet.stake_dollars)), 0)
  const peakBankroll = Math.max(
    settings.starting_bankroll,
    settings.current_bankroll,
    ...bankrollSeries.map((point) => point.bankroll),
  )
  const currentDrawdown = Math.max(0, peakBankroll - settings.current_bankroll)
  const maxDrawdown = Math.max(currentDrawdown, ...bankrollSeries.map((point) => point.drawdown), 0)
  const maxDrawdownPct = peakBankroll ? (maxDrawdown / peakBankroll) * 100 : 0
  const latestPoint = bankrollSeries.at(-1)
  const bestDay = bankrollSeries.length ? Math.max(0, ...bankrollSeries.map((point) => point.dailyProfit)) : 0
  const worstDay = bankrollSeries.length ? Math.min(0, ...bankrollSeries.map((point) => point.dailyProfit)) : 0
  const bookExposureRows = useMemo(
    () => buildExposureRows(openBets, pendingExposure, (bet) => bet.sportsbook),
    [openBets, pendingExposure],
  )
  const strategyRiskRows = useMemo(
    () => buildStrategyRiskRows(openBets, pendingExposure, performance?.by_strategy ?? []),
    [openBets, pendingExposure, performance?.by_strategy],
  )
  const stakeBuckets = useMemo(() => buildStakeBuckets(betDetails), [betDetails])
  const exposureTone = toneForRisk(exposurePct, 25, 45)
  const drawdownTone = toneForRisk(maxDrawdownPct, 8, 15)
  const reservePct = clamp(100 - exposurePct, 0, 100)
  const settledRecord = {
    wins: settledBets.filter((bet) => String(bet.result || '').toLowerCase() === 'win').length,
    losses: settledBets.filter((bet) => String(bet.result || '').toLowerCase() === 'loss').length,
  }

  function updateSetting(key: keyof BankrollPayload['settings'], value: number) {
    setSettings((currentSettings) => ({
      ...currentSettings,
      [key]: value,
    }))
  }

  function validateSettings() {
    if (settings.starting_bankroll <= 0) return 'Starting bankroll must be greater than $0.'
    if (settings.current_bankroll < 0) return 'Current bankroll cannot be negative.'
    if (settings.unit_pct <= 0 || settings.unit_pct > 10) return 'Unit size must be between 0.01% and 10%.'
    if (settings.standard_units <= 0) return 'Standard pick units must be greater than 0.'
    if (settings.strong_edge_units < settings.standard_units) {
      return 'Strong edge units should be at least as large as standard pick units.'
    }
    if (settings.strong_edge_threshold_pct < 0) return 'Strong edge threshold cannot be negative.'
    if (settings.max_units_per_pick < settings.standard_units) {
      return 'Max units per pick must be at least the standard pick size.'
    }
    return null
  }

  async function saveSettings() {
    setIsSaving(true)
    setActiveAction('save')
    setActionMessage(null)
    setMessageTone('info')

    try {
      const validationMessage = validateSettings()
      if (validationMessage) {
        setMessageTone('danger')
        setActionMessage(validationMessage)
        return
      }

      const response = await apiFetch('/api/bankroll', {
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
      setMessageTone('danger')
      setActionMessage(error instanceof Error ? error.message : 'Unknown bankroll save error')
    } finally {
      setIsSaving(false)
      setActiveAction(null)
    }
  }

  async function syncFromSettledBets() {
    setIsSaving(true)
    setActiveAction('sync')
    setActionMessage(null)
    setMessageTone('info')

    try {
      const response = await apiFetch('/api/bankroll/sync-from-bets', { method: 'POST' })

      if (!response.ok) {
        throw new Error(`Bankroll sync failed with ${response.status}`)
      }

      const payload = await response.json()
      setSettings(payload.settings)
      setActionMessage('Current bankroll updated from settled bets.')
      await onRefresh()
    } catch (error) {
      setMessageTone('danger')
      setActionMessage(error instanceof Error ? error.message : 'Unknown bankroll sync error')
    } finally {
      setIsSaving(false)
      setActiveAction(null)
    }
  }

  return (
    <div className="bankroll-page">
      <section className="metric-grid bankroll-metric-grid">
        <MetricCard label="Current Bankroll" value={formatCurrency(settings.current_bankroll)} icon={<WalletCards size={22} />} tone="green" />
        <MetricCard label="Unit Size" value={formatCurrency(unitSize)} icon={<CircleDollarSign size={22} />} tone="neutral" />
        <MetricCard label="Net P/L" value={formatCurrency(profitLoss)} icon={<TrendingUp size={22} />} tone={profitLoss >= 0 ? 'green' : 'red'} />
        <MetricCard label="ROI" value={formatPercent(roiPct)} icon={<BarChart3 size={22} />} tone={roiPct >= 0 ? 'green' : 'red'} />
        <MetricCard label="Peak Bankroll" value={formatCurrency(peakBankroll)} icon={<Activity size={22} />} tone="green" />
        <MetricCard
          label="Max Drawdown"
          value={`${formatCurrency(maxDrawdown)} (${formatPercent(maxDrawdownPct)})`}
          icon={<TrendingDown size={22} />}
          tone={drawdownTone === 'danger' ? 'red' : drawdownTone === 'warn' ? 'amber' : 'neutral'}
        />
      </section>

      <section className="bankroll-command-grid">
        <section className="panel bankroll-curve-panel">
          <div className="panel-header">
            <div>
              <h2>Bankroll Curve</h2>
              <p>Actual account value after settled bets, with the starting bankroll marked as the baseline.</p>
            </div>
            <span className={profitLoss >= 0 ? 'status-badge ok' : 'status-badge danger'}>
              {formatCurrency(latestPoint?.bankroll ?? settings.current_bankroll)}
            </span>
          </div>
          <BankrollCurveChart rows={bankrollSeries} startingBankroll={settings.starting_bankroll} />
        </section>

        <aside className="panel bankroll-risk-panel">
          <div className="panel-header">
            <div>
              <h2>Risk Snapshot</h2>
              <p>How much of the account is working right now.</p>
            </div>
            <Gauge size={20} />
          </div>

          <div className="bankroll-stack-meter">
            <div className="bankroll-stack-label">
              <span>Reserve</span>
              <strong>{formatCurrency(availableCash)}</strong>
            </div>
            <div className="bankroll-stack-bar" aria-hidden="true">
              <span className="bankroll-stack-fill is-reserve" style={{ width: `${reservePct}%` }} />
              <span className={`bankroll-stack-fill is-exposure is-${exposureTone}`} style={{ width: `${clamp(exposurePct, 0, 100)}%` }} />
            </div>
            <div className="bankroll-stack-label">
              <span>Open exposure</span>
              <strong>{formatCurrency(pendingExposure)}</strong>
            </div>
          </div>

          <div className="bankroll-risk-grid">
            <div className="bankroll-risk-tile">
              <span>Exposure</span>
              <strong className={`is-${exposureTone}`}>{formatPercent(exposurePct)}</strong>
              <RiskMeter value={exposurePct} tone={exposureTone} />
            </div>
            <div className="bankroll-risk-tile">
              <span>At Risk</span>
              <strong>{formatUnits(exposureUnits)}</strong>
              <small>{openBetsCount} open bets</small>
            </div>
            <div className="bankroll-risk-tile">
              <span>Max Open Stake</span>
              <strong>{formatCurrency(maxOpenStake)}</strong>
              <small>{formatUnits(unitSize ? maxOpenStake / unitSize : 0)}</small>
            </div>
            <div className="bankroll-risk-tile">
              <span>Avg Open Stake</span>
              <strong>{formatCurrency(avgOpenStake)}</strong>
              <small>{formatUnits(unitSize ? avgOpenStake / unitSize : 0)}</small>
            </div>
          </div>

          <div className="bankroll-stake-ladder">
            <div>
              <span>Standard</span>
              <strong>{formatCurrency(unitSize * settings.standard_units)}</strong>
              <small>{formatUnits(settings.standard_units)}</small>
            </div>
            <div>
              <span>Strong Edge</span>
              <strong>{formatCurrency(unitSize * settings.strong_edge_units)}</strong>
              <small>{formatUnits(settings.strong_edge_units)}</small>
            </div>
            <div>
              <span>Max Pick</span>
              <strong>{formatCurrency(unitSize * settings.max_units_per_pick)}</strong>
              <small>{formatUnits(settings.max_units_per_pick)}</small>
            </div>
          </div>
        </aside>
      </section>

      <section className="bankroll-analytics-grid">
        <section className="panel bankroll-chart-panel">
          <div className="panel-header">
            <div>
              <h2>Daily Cash Flow</h2>
              <p>Settled money in and out by slate.</p>
            </div>
            <span className={toneForValue(worstDay) === 'bad' ? 'status-badge danger' : 'status-badge'}>
              Worst {formatCurrency(worstDay)}
            </span>
          </div>
          <DailyCashFlowChart rows={bankrollSeries} />
        </section>

        <section className="panel bankroll-chart-panel">
          <div className="panel-header">
            <div>
              <h2>Open Exposure by Book</h2>
              <p>Where pending stake is concentrated before results settle.</p>
            </div>
            <span className="status-badge">{formatCurrency(pendingExposure)} open</span>
          </div>
          <ExposureByBookChart rows={bookExposureRows} />
        </section>
      </section>

      <section className="bankroll-lower-grid">
        <section className="panel bankroll-allocation-panel">
          <div className="panel-header">
            <div>
              <h2>Open Risk by Strategy</h2>
              <p>Allocation view for today's pending bets, with historical ROI as a sanity check.</p>
            </div>
          </div>

          {strategyRiskRows.length ? (
            <div className="table-card bankroll-strategy-table">
              <table>
                <thead>
                  <tr>
                    <th>Strategy</th>
                    <th>Open</th>
                    <th>Exposure</th>
                    <th>Share</th>
                    <th>Avg Stake</th>
                    <th>Avg Units</th>
                    <th>History ROI</th>
                  </tr>
                </thead>
                <tbody>
                  {strategyRiskRows.map((row) => (
                    <tr key={row.group}>
                      <td><strong>{row.group}</strong></td>
                      <td>{row.openBets}</td>
                      <td>{formatCurrency(row.exposure)}</td>
                      <td>{formatPercent(row.pct)}</td>
                      <td>{formatCurrency(row.avgStake)}</td>
                      <td>{formatUnits(row.avgUnits)}</td>
                      <td className={`table-number is-${toneForValue(asNumber(row.historyRoiPct))}`}>{formatPercent(row.historyRoiPct)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <span className="chart-empty">No open strategy exposure right now</span>
          )}
        </section>

        <aside className="panel bankroll-ledger-panel">
          <div className="panel-header">
            <div>
              <h2>Bankroll Reality Check</h2>
              <p>Account health without hiding the rough edges.</p>
            </div>
          </div>
          <div className="bankroll-ledger-grid">
            <div>
              <span>Record</span>
              <strong>{settledRecord.wins}-{settledRecord.losses}</strong>
            </div>
            <div>
              <span>Settled Bets</span>
              <strong>{betSummary.settled_bets}</strong>
            </div>
            <div>
              <span>Best Day</span>
              <strong className="is-good">{formatCurrency(bestDay)}</strong>
            </div>
            <div>
              <span>Worst Day</span>
              <strong className="is-bad">{formatCurrency(worstDay)}</strong>
            </div>
            <div>
              <span>Current Drawdown</span>
              <strong>{formatCurrency(currentDrawdown)}</strong>
            </div>
            <div>
              <span>Cash Reserve</span>
              <strong>{formatCurrency(availableCash)}</strong>
            </div>
            <div>
              <span>Settled P/L</span>
              <strong className={`is-${toneForValue(betSummary.settled_profit_loss)}`}>{formatCurrency(betSummary.settled_profit_loss)}</strong>
            </div>
            <div>
              <span>Settled ROI</span>
              <strong>{formatPercent(betSummary.settled_roi_pct)}</strong>
            </div>
          </div>

          <div className="bankroll-bucket-list">
            <h3>Stake Mix</h3>
            {stakeBuckets.map((bucket) => (
              <div className="bankroll-bucket-row" key={bucket.key}>
                <div>
                  <strong>{bucket.label}</strong>
                  <span>{bucket.detail}</span>
                </div>
                <div className="bankroll-bucket-meter" aria-hidden="true">
                  <span className={`is-${bucket.key}`} style={{ width: `${bucket.pct}%` }} />
                </div>
                <small>{bucket.count} bets / {formatCurrency(bucket.stake)}</small>
              </div>
            ))}
          </div>
        </aside>
      </section>

      <section className="panel bankroll-settings-panel">
        <div className="panel-header">
          <div>
            <h2>Bankroll Settings</h2>
            <p>Set the account and unit rules used for suggested stakes.</p>
          </div>
          <div className="button-row">
            <button className="secondary-button" onClick={syncFromSettledBets} disabled={isSaving}>
              <RefreshCw className={isSaving ? 'spin-icon-small' : undefined} size={16} />
              {activeAction === 'sync' ? 'Updating...' : 'Update from settled bets'}
            </button>
            <button className="primary-button" onClick={saveSettings} disabled={isSaving}>
              <Save size={16} />
              {activeAction === 'save' ? 'Saving...' : 'Save settings'}
            </button>
          </div>
        </div>

        {actionMessage ? (
          <p className={messageTone === 'danger' ? 'action-message danger-message' : 'action-message'}>
            {actionMessage}
          </p>
        ) : null}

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
              step="0.25"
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
      </section>
    </div>
  )
}
