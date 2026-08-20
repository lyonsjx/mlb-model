import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { Activity, Brain, Database, Download, Play, RefreshCw, UploadCloud } from 'lucide-react'
import Sidebar from './components/Sidebar'
import PageHeader from './components/PageHeader'
import DataFreshnessPanel from './components/DataFreshnessPanel'
import AlertsPanel from './components/AlertsPanel'
import AutomationStatusPanel from './components/AutomationStatusPanel'
import LineupWatchPanel from './components/LineupWatchPanel'
import LoginPage from './components/LoginPage'
import ToastStack from './components/ToastStack'
import { apiFetch, isAbortLikeError } from './lib/api'
import { formatDateTime } from './lib/formatters'
import { radarTargetToPickRow } from './lib/pickRows'
import type {
  AuthStatus,
  AlertsPayload,
  AutomationStatusPayload,
  BetSummary,
  BetLogRow,
  DeploymentPayload,
  FileStatusPayload,
  LeagueBenchmarksPayload,
  LineupCoveragePayload,
  LineupWatchPayload,
  OverviewPayload,
  PageKey,
  PerformancePayload,
  PickBoardExplainer,
  PickBoardScanStatus,
  PickRadarRow,
  PickRow,
  PipelineJob,
  PipelineStatus,
  PlayerOption,
  PreferencesPayload,
  RecommendedPicksPayload,
} from './types/dashboard'
import './App.css'

const OverviewPage = lazy(() => import('./pages/OverviewPage'))
const PerformancePage = lazy(() => import('./pages/PerformancePage'))
const RecommendedPicksPage = lazy(() => import('./pages/RecommendedPicksPage'))
const TodaysGamesPage = lazy(() => import('./pages/TodaysGamesPage'))
const BetTrackingPage = lazy(() => import('./pages/BetTrackingPage'))
const BankrollPage = lazy(() => import('./pages/BankrollPage'))
const ReportsPage = lazy(() => import('./pages/ReportsPage'))
const SettingsPage = lazy(() => import('./pages/SettingsPage'))

function wait(milliseconds: number) {
  return new Promise((resolve) => {
    window.setTimeout(resolve, milliseconds)
  })
}

function PageLoadingFallback() {
  return (
    <section className="panel page-loading-panel" aria-live="polite">
      <span className="chart-empty">Loading page...</span>
    </section>
  )
}

type LoadResult<T> = {
  data?: T
  error?: string
  transient?: boolean
}

async function loadJson<T>(path: string, label: string): Promise<LoadResult<T>> {
  try {
    const response = await apiFetch(path)
    if (!response.ok) {
      return { error: `${label} API failed with ${response.status}` }
    }

    return { data: (await response.json()) as T }
  } catch (error) {
    if (isAbortLikeError(error)) {
      return { error: `${label} refresh was interrupted.`, transient: true }
    }

    const detail = error instanceof Error ? error.message : 'Unknown error'
    return { error: `${label} API failed: ${detail}` }
  }
}

function summarizeLoadFailures(errors: string[]) {
  if (errors.length === 0) return null
  if (errors.length === 1) return errors[0]

  return `${errors.length} dashboard panels did not refresh. Latest: ${errors[0]}`
}

type BetLogPayload = {
  summary?: BetSummary
  rows?: BetLogRow[]
}

type DashboardRefreshOptions = {
  showFullScreen?: boolean
  preservePicksOnEmpty?: boolean
}

type PipelineJobsPayload = {
  jobs?: PipelineJob[]
}

type PlayerOptionsPayload = {
  rows?: PlayerOption[]
}

function pickRowIdentity(pick: PickRow) {
  return [
    pick.game_date ?? '',
    pick.batter_id ?? String(pick.batter_name ?? '').trim().toLowerCase(),
    String(pick.team ?? '').trim().toUpperCase(),
    String(pick.sportsbook ?? '').trim().toLowerCase(),
    String(pick.market ?? 'over_hits').trim().toLowerCase(),
    String(pick.line ?? 0.5),
    String(pick.american_odds ?? 0),
  ].join('|')
}

function dedupePickRows(rows: PickRow[]) {
  const rowsByKey = new Map<string, PickRow>()

  rows.forEach((row) => {
    const key = pickRowIdentity(row)
    const existingRow = rowsByKey.get(key)
    if (!existingRow) {
      rowsByKey.set(key, row)
      return
    }

    rowsByKey.set(key, {
      ...existingRow,
      radar_status: existingRow.radar_status ?? row.radar_status,
      radar_reason: existingRow.radar_reason ?? row.radar_reason,
      price_target: existingRow.price_target ?? row.price_target,
      target_american_odds: existingRow.target_american_odds ?? row.target_american_odds,
      target_implied_probability_pct: existingRow.target_implied_probability_pct ?? row.target_implied_probability_pct,
      best_book: existingRow.best_book ?? row.best_book,
      best_odds: existingRow.best_odds ?? row.best_odds,
      worst_book: existingRow.worst_book ?? row.worst_book,
      worst_odds: existingRow.worst_odds ?? row.worst_odds,
      book_implied_spread_pct: existingRow.book_implied_spread_pct ?? row.book_implied_spread_pct,
    })
  })

  return Array.from(rowsByKey.values())
}

function hasAnyPickPayload(payload: {
  rows?: PickRow[]
  watchlist_rows?: PickRow[]
  radar_bet_rows?: PickRow[]
  radar_rows?: PickRadarRow[]
}) {
  return Boolean(
    payload.rows?.length ||
      payload.watchlist_rows?.length ||
      payload.radar_bet_rows?.length ||
      payload.radar_rows?.length,
  )
}

function currentDashboardDate() {
  const parts = new Intl.DateTimeFormat('en-CA', {
    day: '2-digit',
    month: '2-digit',
    timeZone: 'America/Toronto',
    year: 'numeric',
  }).formatToParts(new Date())

  const byType = Object.fromEntries(parts.map((part) => [part.type, part.value]))
  return `${byType.year}-${byType.month}-${byType.day}`
}

function hasCoverageRowsForDate(payload: LineupCoveragePayload | null, gameDate: string) {
  return Boolean(
    payload?.rows?.some((row) => !row.game_date || String(row.game_date) === gameDate),
  )
}

function lineupCoverageCompleteness(payload: LineupCoveragePayload | null) {
  if (!payload?.rows?.length) return 0

  return payload.rows.reduce((score, row) => {
    const awayPosted = row.away_lineup_posted ? 1 : 0
    const homePosted = row.home_lineup_posted ? 1 : 0
    const awayBatters = Number(row.away_batters_imported ?? 0)
    const homeBatters = Number(row.home_batters_imported ?? 0)
    return score + awayPosted + homePosted + awayBatters + homeBatters
  }, 0)
}

function pipelineStatusLabel(status: PipelineJob['status']) {
  if (status === 'running') return 'Running'
  if (status === 'complete') return 'Complete'
  return 'Failed'
}

function pipelineStatusClass(status: PipelineJob['status']) {
  if (status === 'complete') return 'status-badge ok'
  if (status === 'failed') return 'status-badge danger'
  return 'status-badge warn'
}

function technicalLog(job: PipelineJob) {
  return [job.stderr, job.stdout].filter(Boolean).join('\n').trim()
}

function summarizeJobOutput(job: PipelineJob) {
  const output = technicalLog(job)
  if (!output) {
    if (job.status === 'running') return 'The job is running in the background.'
    if (job.status === 'complete') return 'The job finished without reported errors.'
    return 'The job failed before returning a detailed log.'
  }

  const usefulLines = output
    .split('\n')
    .map((line) => line.trim())
    .filter((line) => line && !/^=+$/.test(line) && !line.includes('████') && !line.startsWith('0%|'))

  if (job.status === 'failed') {
    return usefulLines.slice(0, 3).join(' ')
  }

  return usefulLines.slice(-3).join(' ')
}

function parsePipelineHealth(stdout?: string) {
  const lines = (stdout ?? '').split('\n')
  const checkedAt = lines.find((line) => line.startsWith('Checked at:'))?.replace('Checked at:', '').trim()
  const pass = lines.find((line) => line.startsWith('PASS:'))?.replace('PASS:', '').trim()
  const warn = lines.find((line) => line.startsWith('WARN:'))?.replace('WARN:', '').trim()
  const status = lines.find((line) => line.startsWith('Status:'))?.replace('Status:', '').trim()

  return {
    checkedAt,
    pass,
    warn,
    status,
  }
}

function shortIdentifier(value?: string | null, length = 12) {
  if (!value) return 'Unknown'
  return value.length > length ? value.slice(0, length) : value
}

function deploymentStatus(deployment: DeploymentPayload | null) {
  if (!deployment) return { label: 'Loading', className: 'status-badge warn' }
  if (deployment.environment === 'railway' && deployment.git_commit_sha && deployment.deployment_id) {
    return { label: 'Live', className: 'status-badge ok' }
  }
  if (deployment.environment === 'local') return { label: 'Local', className: 'status-badge' }
  return { label: 'Review', className: 'status-badge warn' }
}

function focusedElementIsEditable() {
  const activeElement = document.activeElement
  if (!activeElement) return false

  return ['INPUT', 'SELECT', 'TEXTAREA'].includes(activeElement.tagName)
}

function App() {
  const [overview, setOverview] = useState<OverviewPayload | null>(null)
  const [pipelineStatus, setPipelineStatus] = useState<PipelineStatus | null>(null)
  const [lineupCoverage, setLineupCoverage] = useState<LineupCoveragePayload | null>(null)
  const [lineupWatch, setLineupWatch] = useState<LineupWatchPayload | null>(null)
  const [automationStatus, setAutomationStatus] = useState<AutomationStatusPayload | null>(null)
  const [alertsPayload, setAlertsPayload] = useState<AlertsPayload | null>(null)
  const [deployment, setDeployment] = useState<DeploymentPayload | null>(null)
  const [pipelineJobs, setPipelineJobs] = useState<PipelineJob[]>([])
  const [fileStatus, setFileStatus] = useState<FileStatusPayload | null>(null)
  const [performance, setPerformance] = useState<PerformancePayload | null>(null)
  const [preferences, setPreferences] = useState<PreferencesPayload | null>(null)
  const [recommendedPicks, setRecommendedPicks] = useState<PickRow[]>([])
  const [watchlistPicks, setWatchlistPicks] = useState<PickRow[]>([])
  const [radarBetPicks, setRadarBetPicks] = useState<PickRow[]>([])
  const [pickRadarRows, setPickRadarRows] = useState<PickRadarRow[]>([])
  const [pickBoardExplainer, setPickBoardExplainer] = useState<PickBoardExplainer | null>(null)
  const [pickBoardScanStatus, setPickBoardScanStatus] = useState<PickBoardScanStatus | null>(null)
  const [leagueBenchmarks, setLeagueBenchmarks] = useState<LeagueBenchmarksPayload | null>(null)
  const [playerOptions, setPlayerOptions] = useState<PlayerOption[]>([])
  const [betRows, setBetRows] = useState<BetLogRow[]>([])
  const [authStatus, setAuthStatus] = useState<AuthStatus | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [refreshError, setRefreshError] = useState<string | null>(null)
  const [activePage, setActivePage] = useState<PageKey>('overview')
  const [isRunningPipeline, setIsRunningPipeline] = useState(false)
  const [runningPipelineEndpoint, setRunningPipelineEndpoint] = useState<string | null>(null)
  const [activePipelineJob, setActivePipelineJob] = useState<PipelineJob | null>(null)
  const [pipelineActionNotice, setPipelineActionNotice] = useState<string | null>(null)
  const radarTargetPicks = useMemo(() => pickRadarRows.map(radarTargetToPickRow), [pickRadarRows])
  const betTrackingPicks = useMemo(
    () => dedupePickRows([...recommendedPicks, ...watchlistPicks, ...radarBetPicks, ...radarTargetPicks]),
    [recommendedPicks, watchlistPicks, radarBetPicks, radarTargetPicks],
  )
  const [pipelineActionError, setPipelineActionError] = useState<string | null>(null)
  const refreshGuardRef = useRef({
    isLoading: true,
    isRefreshing: false,
    isRunningPipeline: false,
    activePage: 'overview' as PageKey,
  })
  const dashboardLoadInFlightRef = useRef(false)
  const recommendedLoadInFlightRef = useRef(false)
  const performanceLoadInFlightRef = useRef(false)
  const playerOptionsLoadInFlightRef = useRef(false)

  function applyBetLogPayload(payload: BetLogPayload) {
    if (payload.rows) {
      setBetRows(payload.rows)
    }

    if (payload.summary) {
      setOverview((currentOverview) => (
        currentOverview ? { ...currentOverview, bet_summary: payload.summary as BetSummary } : currentOverview
      ))
      setPerformance((currentPerformance) => (
        currentPerformance ? { ...currentPerformance, summary: payload.summary as BetSummary } : currentPerformance
      ))
    }
  }

  async function loadAuthStatus() {
    const response = await apiFetch('/api/auth/status')
    if (!response.ok) {
      throw new Error(`Auth status API failed with ${response.status}`)
    }
    const payload = await response.json()
    setAuthStatus(payload)
    return payload as AuthStatus
  }

  async function loadRecommendedPicks(options: { preservePicksOnEmpty?: boolean } = {}) {
    if (recommendedLoadInFlightRef.current) return
    recommendedLoadInFlightRef.current = true

    try {
      const response = await apiFetch('/api/recommended-picks')
      if (!response.ok) {
        throw new Error(`Recommended picks API failed with ${response.status}`)
      }

      const payload = (await response.json()) as RecommendedPicksPayload
      setLeagueBenchmarks(payload.league_benchmarks ?? null)
      setPickBoardExplainer(payload.board_explainer ?? null)
      setPickBoardScanStatus(payload.scan_status ?? null)

      const preserveCurrentPicks =
        options.preservePicksOnEmpty && !hasAnyPickPayload(payload)
      if (!preserveCurrentPicks) {
        setRecommendedPicks(payload.rows ?? [])
        setWatchlistPicks(payload.watchlist_rows ?? [])
        setRadarBetPicks(payload.radar_bet_rows ?? [])
        setPickRadarRows(payload.radar_rows ?? [])
      }
    } catch (loadError) {
      if (isAbortLikeError(loadError)) {
        console.debug('Recommended picks refresh was interrupted.')
        return
      }

      const message = loadError instanceof Error ? loadError.message : 'Unknown recommended picks error'
      console.error(message)
      setPickBoardExplainer({
        status: 'error',
        headline: 'Pick board could not load',
        detail: message,
        diagnostics: [
          {
            status: 'fail',
            label: 'Pick board',
            detail: message,
            action: 'Try refreshing the board again in a moment.',
          },
        ],
      })
      setPickBoardScanStatus(null)
    } finally {
      recommendedLoadInFlightRef.current = false
    }
  }

  async function loadPerformancePayload(showToast = true) {
    if (performanceLoadInFlightRef.current) return
    performanceLoadInFlightRef.current = true

    try {
      const result = await loadJson<PerformancePayload>('/api/performance', 'Performance')
      if (result.data) {
        setPerformance(result.data)
      } else if (showToast && result.error && !result.transient) {
        setRefreshError(result.error)
      }
    } finally {
      performanceLoadInFlightRef.current = false
    }
  }

  async function loadPlayerOptions(showToast = true) {
    if (playerOptionsLoadInFlightRef.current) return
    playerOptionsLoadInFlightRef.current = true

    try {
      const result = await loadJson<PlayerOptionsPayload>('/api/player-options', 'Player options')
      if (result.data) {
        setPlayerOptions(result.data.rows ?? [])
      } else if (showToast && result.error && !result.transient) {
        setRefreshError(result.error)
      }
    } finally {
      playerOptionsLoadInFlightRef.current = false
    }
  }

  async function loadDashboard(options: DashboardRefreshOptions = {}) {
    if (dashboardLoadInFlightRef.current) return
    dashboardLoadInFlightRef.current = true

    const hasExistingOverview = Boolean(overview)
    const showFullScreen = (options.showFullScreen ?? !hasExistingOverview) && !hasExistingOverview
    const preservePicksOnEmpty = options.preservePicksOnEmpty ?? false
    const activePageForLoad = refreshGuardRef.current.activePage
    const shouldLoadBetLog = showFullScreen || ['bankroll', 'bet-tracking'].includes(activePageForLoad)
    const shouldLoadPerformance = ['performance', 'bankroll'].includes(activePageForLoad)
    const shouldLoadPlayerOptions = activePageForLoad === 'bet-tracking'
    let shellHasLoaded = hasExistingOverview

    if (showFullScreen) {
      setIsLoading(true)
    } else {
      setIsRefreshing(true)
    }
    if (showFullScreen) {
      setError(null)
    }
    setRefreshError(null)

    try {
      const authPayload = await loadAuthStatus()
      if (authPayload.auth_required && !authPayload.authenticated) {
        setOverview(null)
        return
      }

      let overviewResult: LoadResult<OverviewPayload>
      let statusResult: LoadResult<PipelineStatus>
      let betLogResult: LoadResult<BetLogPayload>
      let lineupCoverageResult: LoadResult<LineupCoveragePayload>
      let lineupWatchResult: LoadResult<LineupWatchPayload>
      let alertsResult: LoadResult<AlertsPayload>
      let automationStatusResult: LoadResult<AutomationStatusPayload>
      let deploymentResult: LoadResult<DeploymentPayload>
      let pipelineJobsResult: LoadResult<PipelineJobsPayload>
      let fileStatusResult: LoadResult<FileStatusPayload>
      let preferencesResult: LoadResult<PreferencesPayload>
      let performanceResult: LoadResult<PerformancePayload>
      let playerOptionsResult: LoadResult<PlayerOptionsPayload>

      const secondaryPayloadPromises = () => [
        loadJson<PipelineStatus>('/api/pipeline/status', 'Pipeline status'),
        shouldLoadBetLog
          ? loadJson<BetLogPayload>('/api/bet-log', 'Bet log')
          : Promise.resolve({} as LoadResult<BetLogPayload>),
        loadJson<LineupCoveragePayload>('/api/lineup-coverage', 'Lineup coverage'),
        loadJson<LineupWatchPayload>('/api/lineup-watch', 'Lineup watch'),
        loadJson<AlertsPayload>('/api/alerts', 'Alerts'),
        loadJson<AutomationStatusPayload>('/api/automation/status', 'Automation status'),
        loadJson<DeploymentPayload>('/api/deployment', 'Deployment'),
        loadJson<PipelineJobsPayload>('/api/pipeline/jobs', 'Pipeline jobs'),
        loadJson<FileStatusPayload>('/api/file-status', 'File status'),
        loadJson<PreferencesPayload>('/api/preferences', 'Preferences'),
        shouldLoadPerformance
          ? loadJson<PerformancePayload>('/api/performance', 'Performance')
          : Promise.resolve({} as LoadResult<PerformancePayload>),
        shouldLoadPlayerOptions
          ? loadJson<PlayerOptionsPayload>('/api/player-options', 'Player options')
          : Promise.resolve({} as LoadResult<PlayerOptionsPayload>),
      ] as const

      if (showFullScreen) {
        overviewResult = await loadJson<OverviewPayload>('/api/overview', 'Overview')
        if (overviewResult.data) {
          setOverview(overviewResult.data)
          setError(null)
          setIsLoading(false)
          setIsRefreshing(true)
          shellHasLoaded = true
          void loadRecommendedPicks({ preservePicksOnEmpty })
        } else {
          throw new Error(overviewResult.error ?? 'Overview API failed')
        }

        [
          statusResult,
          betLogResult,
          lineupCoverageResult,
          lineupWatchResult,
          alertsResult,
          automationStatusResult,
          deploymentResult,
          pipelineJobsResult,
          fileStatusResult,
          preferencesResult,
          performanceResult,
          playerOptionsResult,
        ] = await Promise.all(secondaryPayloadPromises())
      } else {
        [
          overviewResult,
          statusResult,
          betLogResult,
          lineupCoverageResult,
          lineupWatchResult,
          alertsResult,
          automationStatusResult,
          deploymentResult,
          pipelineJobsResult,
          fileStatusResult,
          preferencesResult,
          performanceResult,
          playerOptionsResult,
        ] = await Promise.all([
          loadJson<OverviewPayload>('/api/overview', 'Overview'),
          ...secondaryPayloadPromises(),
        ])
      }

      const panelFailure = <T,>(result: LoadResult<T>) => (
        result.error && !result.transient ? result.error : null
      )
      const loadFailures = [
        panelFailure(statusResult),
        shouldLoadBetLog ? panelFailure(betLogResult) : null,
        panelFailure(lineupCoverageResult),
        panelFailure(lineupWatchResult),
        panelFailure(alertsResult),
        panelFailure(automationStatusResult),
        panelFailure(deploymentResult),
        panelFailure(pipelineJobsResult),
        panelFailure(fileStatusResult),
        panelFailure(preferencesResult),
        shouldLoadPerformance ? panelFailure(performanceResult) : null,
        shouldLoadPlayerOptions ? panelFailure(playerOptionsResult) : null,
      ].filter((failure): failure is string => Boolean(failure))

      if (overviewResult.data) {
        setOverview(overviewResult.data)
      } else if (!hasExistingOverview) {
        throw new Error(overviewResult.error ?? 'Overview API failed')
      } else if (overviewResult.error && !overviewResult.transient) {
        loadFailures.unshift(overviewResult.error)
      }

      if (statusResult.data) {
        setPipelineStatus(statusResult.data)
      }

      if (betLogResult.data) {
        applyBetLogPayload(betLogResult.data)
      }

      if (lineupCoverageResult.data) {
        const lineupCoveragePayload = lineupCoverageResult.data
        const currentCoverageScore = lineupCoverageCompleteness(lineupCoverage)
        const incomingCoverageScore = lineupCoverageCompleteness(lineupCoveragePayload)
        const preserveCurrentCoverage =
          Boolean(lineupCoverage?.rows?.length) &&
          hasCoverageRowsForDate(lineupCoverage, currentDashboardDate()) &&
          (
            !lineupCoveragePayload.rows?.length ||
            incomingCoverageScore < currentCoverageScore
          )
        if (!preserveCurrentCoverage) {
          setLineupCoverage(lineupCoveragePayload)
        }
      }

      if (lineupWatchResult.data) setLineupWatch(lineupWatchResult.data)
      if (alertsResult.data) setAlertsPayload(alertsResult.data)
      if (automationStatusResult.data) setAutomationStatus(automationStatusResult.data)
      if (deploymentResult.data) setDeployment(deploymentResult.data)
      if (pipelineJobsResult.data) setPipelineJobs(pipelineJobsResult.data.jobs ?? [])
      if (fileStatusResult.data) setFileStatus(fileStatusResult.data)
      if (preferencesResult.data) setPreferences(preferencesResult.data)
      if (performanceResult.data) setPerformance(performanceResult.data)
      if (playerOptionsResult.data) setPlayerOptions(playerOptionsResult.data.rows ?? [])

      setRefreshError(summarizeLoadFailures(loadFailures))

      if (!showFullScreen) {
        void loadRecommendedPicks({ preservePicksOnEmpty })
      }
    } catch (loadError) {
      const message = loadError instanceof Error ? loadError.message : 'Unknown error'
      if (showFullScreen && !shellHasLoaded) {
        setError(message)
      } else if (isAbortLikeError(loadError)) {
        console.debug('Background dashboard refresh was interrupted.')
      } else {
        console.error(message)
        setRefreshError(message)
      }
    } finally {
      if (showFullScreen) {
        setIsLoading(false)
      }
      setIsRefreshing(false)
      dashboardLoadInFlightRef.current = false
    }
  }

  async function runPipelineCommand(endpoint: string, successMessage: string) {
    setIsRunningPipeline(true)
    setRunningPipelineEndpoint(endpoint)
    setActivePipelineJob(null)
    setPipelineActionNotice(null)
    setPipelineActionError(null)

    try {
      const response = await apiFetch(endpoint, { method: 'POST' })

      if (!response.ok) {
        const errorPayload = await response.json().catch(() => null)
        throw new Error(errorPayload?.detail || `${successMessage} failed with ${response.status}`)
      }

      const payload = await response.json()
      if (payload.job?.job_id) {
        setActivePipelineJob(payload.job)
        await pollPipelineJob(payload.job.job_id)
      } else {
        setPipelineActionNotice(payload.output || successMessage)
        await loadDashboard({ showFullScreen: false })
      }
    } catch (pipelineError) {
      setPipelineActionError(
        pipelineError instanceof Error ? pipelineError.message : 'Unknown pipeline error',
      )
    } finally {
      setIsRunningPipeline(false)
      setRunningPipelineEndpoint(null)
    }
  }

  async function pollPipelineJob(jobId: string) {
    for (let attempt = 0; attempt < 900; attempt += 1) {
      await wait(2000)
      const response = await apiFetch(`/api/pipeline/jobs/${jobId}`)

      if (!response.ok) {
        throw new Error(`Pipeline job status failed with ${response.status}`)
      }

      const job = (await response.json()) as PipelineJob
      setActivePipelineJob(job)
      setPipelineJobs((currentJobs) => {
        const otherJobs = currentJobs.filter((currentJob) => currentJob.job_id !== job.job_id)
        return [job, ...otherJobs].slice(0, 10)
      })

      if (job.status !== 'running') {
        await loadDashboard({ showFullScreen: false })
        if (job.status === 'failed') {
          throw new Error(job.stderr || job.stdout || 'Pipeline job failed.')
        }
        return
      }
    }

    throw new Error('Pipeline job polling timed out.')
  }

  async function logout() {
    await apiFetch('/api/auth/logout', { method: 'POST' })
    setAuthStatus({ auth_required: true, authenticated: false, username: null })
    setOverview(null)
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadDashboard({ showFullScreen: true })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    const authReady = !authStatus?.auth_required || authStatus.authenticated
    if (!authReady || !overview) return

    if (['performance', 'bankroll'].includes(activePage)) {
      void loadPerformancePayload()
    }

    if (activePage === 'bet-tracking') {
      void loadPlayerOptions()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activePage, authStatus?.auth_required, authStatus?.authenticated, Boolean(overview)])

  useEffect(() => {
    refreshGuardRef.current = {
      isLoading,
      isRefreshing,
      isRunningPipeline,
      activePage,
    }
  }, [activePage, isLoading, isRefreshing, isRunningPipeline])

  useEffect(() => {
    const authReady = !authStatus?.auth_required || authStatus.authenticated
    if (!authReady || !overview) return undefined

    const refreshQuietly = () => {
      const guard = refreshGuardRef.current
      if (guard.isLoading || guard.isRefreshing || guard.isRunningPipeline) return
      if (focusedElementIsEditable()) return
      if (['performance', 'bet-tracking', 'bankroll', 'settings'].includes(guard.activePage)) return
      void loadDashboard({ showFullScreen: false, preservePicksOnEmpty: true })
    }

    const refreshWhenVisible = () => {
      if (document.visibilityState === 'visible') {
        refreshQuietly()
      }
    }

    const intervalId = window.setInterval(refreshQuietly, 90_000)
    window.addEventListener('focus', refreshQuietly)
    document.addEventListener('visibilitychange', refreshWhenVisible)

    return () => {
      window.clearInterval(intervalId)
      window.removeEventListener('focus', refreshQuietly)
      document.removeEventListener('visibilitychange', refreshWhenVisible)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authStatus?.auth_required, authStatus?.authenticated, Boolean(overview)])

  if (isLoading) {
    return (
      <main className="app-shell centered-state">
        <Activity className="spin-icon" size={38} />
        <h1>Loading MLB Picks...</h1>
        <p>Loading picks, bet tracking, bankroll, and automation status.</p>
      </main>
    )
  }

  if (authStatus?.auth_required && !authStatus.authenticated) {
    return <LoginPage onAuthenticated={() => loadDashboard({ showFullScreen: true })} />
  }

  if (error || !overview) {
    return (
      <main className="app-shell centered-state">
        <h1>MLB Picks could not load</h1>
        <p>{error}</p>
        <p className="muted">Check that the app service is running, then try again.</p>
        <button className="primary-button" onClick={() => loadDashboard({ showFullScreen: true })}>
          Try again
        </button>
      </main>
    )
  }

  const pageTitleMap: Record<PageKey, { title: string; description: string }> = {
    overview: {
      title: 'Overview',
      description: "Today's schedule, data readiness, and bankroll snapshot.",
    },
    'recommended-picks': {
      title: 'Recommended Picks',
      description: 'Review the best current edges, suggested stakes, watchlist candidates, and price targets.',
    },
    performance: {
      title: 'Performance',
      description: 'Track profit, ROI, settlement quality, and how your prices moved after logging bets.',
    },
    'todays-games': {
      title: "Today's Games",
      description: 'See which lineups are posted, which games have odds, and whether picks are ready.',
    },
    bankroll: {
      title: 'Bankroll',
      description: 'Track current bankroll, unit size, and staking rules.',
    },
    'bet-tracking': {
      title: 'Bet Tracking',
      description: 'Add, settle, and audit bets from recommended picks.',
    },
    settings: {
      title: 'Settings',
      description: 'Manage sportsbook preferences, default pick filters, and account settings.',
    },
    reports: {
      title: 'Reports',
      description: 'Read the latest model, betting, calibration, and data-quality reports.',
    },
    'pipeline-status': {
      title: 'Pipeline Status',
      description: 'Run maintenance actions and check whether lineup automation is working.',
    },
  }

  const pageHeader = pageTitleMap[activePage]
  const pipelineHealth = parsePipelineHealth(pipelineStatus?.stdout)
  const activeJobLog = activePipelineJob ? technicalLog(activePipelineJob) : ''
  const pipelineStatusLog = [pipelineStatus?.stderr, pipelineStatus?.stdout].filter(Boolean).join('\n').trim()
  const hostedStatus = deploymentStatus(deployment)

  return (
    <div className="app-layout">
      <Sidebar activePage={activePage} onPageChange={setActivePage} />

      <main className="app-shell">
        <PageHeader
          title={pageHeader.title}
          description={pageHeader.description}
          onLogout={authStatus?.auth_required ? logout : undefined}
        />

        <ToastStack
          toast={refreshError ? { message: refreshError, tone: 'danger' } : null}
          onDismiss={() => setRefreshError(null)}
        />

        <Suspense fallback={<PageLoadingFallback />}>
          {activePage === 'overview' ? (
            <OverviewPage
              overview={overview}
              fileStatus={fileStatus}
              automationStatus={automationStatus}
              lineupCoverage={lineupCoverage}
              betRows={betRows}
              opportunityPicks={betTrackingPicks}
              leagueBenchmarks={leagueBenchmarks}
            />
          ) : null}

          {activePage === 'recommended-picks' ? (
            <RecommendedPicksPage
              picks={recommendedPicks}
              watchlistPicks={watchlistPicks}
              radarBetPicks={radarBetPicks}
              pickRadarRows={pickRadarRows}
              boardExplainer={pickBoardExplainer}
              scanStatus={pickBoardScanStatus}
              preferences={preferences?.preferences}
              recommendationRules={preferences?.recommendation_rules}
              leagueBenchmarks={leagueBenchmarks}
              onNavigate={setActivePage}
              onRefresh={() => loadDashboard({ showFullScreen: false })}
            />
          ) : null}

          {activePage === 'performance' ? (
            <PerformancePage performance={performance} />
          ) : null}

          {activePage === 'todays-games' ? (
            <TodaysGamesPage
              overview={overview}
              lineupCoverage={lineupCoverage}
              lineupWatch={lineupWatch}
              automationStatus={automationStatus}
            />
          ) : null}

          {activePage === 'bankroll' ? (
            <BankrollPage
              bankroll={overview.bankroll}
              betSummary={overview.bet_summary}
              betRows={betRows}
              performance={performance}
              onRefresh={loadDashboard}
            />
          ) : null}

          {activePage === 'bet-tracking' ? (
            <BetTrackingPage
              picks={betTrackingPicks}
              playerOptions={playerOptions}
              betRows={betRows}
              betSummary={overview.bet_summary}
              leagueBenchmarks={leagueBenchmarks}
              recommendationRules={preferences?.recommendation_rules}
              onRefresh={loadDashboard}
              onBetLogSaved={applyBetLogPayload}
            />
          ) : null}

          {activePage === 'reports' ? <ReportsPage /> : null}

          {activePage === 'settings' ? (
            <SettingsPage preferencesPayload={preferences} onRefresh={() => loadDashboard({ showFullScreen: false })} />
          ) : null}
        </Suspense>

        {activePage === 'pipeline-status' ? (
          <>
            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2>Pipeline Controls</h2>
                  <p>Run results updates, lineup checks, backups, and pick generation when needed.</p>
                </div>

                <div className="button-row">
                  <button
                    className="secondary-button"
                    onClick={() =>
                      runPipelineCommand('/api/pipeline/run-daily-update', 'Results update complete.')
                    }
                    disabled={isRunningPipeline}
                  >
                    <RefreshCw
                      className={
                        runningPipelineEndpoint === '/api/pipeline/run-daily-update'
                          ? 'spin-icon-small'
                          : undefined
                      }
                      size={16}
                    />
                    {runningPipelineEndpoint === '/api/pipeline/run-daily-update'
                      ? 'Running results update...'
                      : 'Update results'}
                  </button>

                  <button
                    className="secondary-button"
                    onClick={() =>
                      runPipelineCommand('/api/pipeline/run-weekly-model-retrain', 'Weekly model retrain complete.')
                    }
                    disabled={isRunningPipeline}
                  >
                    <Brain
                      className={
                        runningPipelineEndpoint === '/api/pipeline/run-weekly-model-retrain'
                          ? 'spin-icon-small'
                          : undefined
                      }
                      size={16}
                    />
                    {runningPipelineEndpoint === '/api/pipeline/run-weekly-model-retrain'
                      ? 'Retraining model...'
                      : 'Weekly retrain'}
                  </button>

                  <button
                    className="secondary-button"
                    onClick={() =>
                      runPipelineCommand(
                        `/api/pipeline/check-lineups?target_date=${new Date().toISOString().slice(0, 10)}`,
                        'Lineup check complete.',
                      )
                    }
                    disabled={isRunningPipeline}
                  >
                    <RefreshCw
                      className={
                        runningPipelineEndpoint?.startsWith('/api/pipeline/check-lineups')
                          ? 'spin-icon-small'
                          : undefined
                      }
                      size={16}
                    />
                    {runningPipelineEndpoint?.startsWith('/api/pipeline/check-lineups')
                      ? 'Checking lineups...'
                      : 'Check lineups'}
                  </button>

                  <button
                    className="secondary-button"
                    onClick={() =>
                      runPipelineCommand('/api/pipeline/run-migrations', 'Database maintenance complete.')
                    }
                    disabled={isRunningPipeline}
                  >
                    <Database
                      className={
                        runningPipelineEndpoint === '/api/pipeline/run-migrations'
                          ? 'spin-icon-small'
                          : undefined
                      }
                      size={16}
                    />
                    {runningPipelineEndpoint === '/api/pipeline/run-migrations'
                      ? 'Running maintenance...'
                      : 'Run maintenance'}
                  </button>

                  <button
                    className="secondary-button"
                    onClick={() =>
                      runPipelineCommand('/api/pipeline/create-backup', 'Backup created.')
                    }
                    disabled={isRunningPipeline}
                  >
                    <Download size={16} />
                    {runningPipelineEndpoint === '/api/pipeline/create-backup'
                      ? 'Creating backup...'
                      : 'Create backup'}
                  </button>

                  <button
                    className="secondary-button"
                    onClick={() =>
                      runPipelineCommand('/api/pipeline/sync-reports', 'Reports synced to app storage.')
                    }
                    disabled={isRunningPipeline}
                  >
                    <UploadCloud
                      className={
                        runningPipelineEndpoint === '/api/pipeline/sync-reports'
                          ? 'spin-icon-small'
                          : undefined
                      }
                      size={16}
                    />
                    {runningPipelineEndpoint === '/api/pipeline/sync-reports'
                      ? 'Syncing reports...'
                      : 'Sync reports'}
                  </button>

                  <button
                    className="secondary-button"
                    onClick={() =>
                      runPipelineCommand(
                        `/api/pipeline/check-lineups?target_date=${new Date().toISOString().slice(0, 10)}&force=true`,
                        'Lineup refresh complete.',
                      )
                    }
                    disabled={isRunningPipeline}
                  >
                    <Play size={16} />
                    {runningPipelineEndpoint?.includes('force=true')
                      ? 'Forcing refresh...'
                      : 'Refresh lineups'}
                  </button>

                  <button
                    className="primary-button"
                    onClick={() =>
                      runPipelineCommand(
                        `/api/pipeline/generate-picks?target_date=${new Date().toISOString().slice(0, 10)}`,
                        "Today's picks generated.",
                      )
                    }
                    disabled={isRunningPipeline}
                  >
                    <Play size={16} />
                    {runningPipelineEndpoint?.startsWith('/api/pipeline/generate-picks')
                      ? 'Generating picks...'
                      : "Generate today's picks"}
                  </button>
                </div>
              </div>

              {activePipelineJob ? (
                <div className="pipeline-run-card">
                  <div className="pipeline-run-card-header">
                    <div>
                      <p className="label-text">Running Now</p>
                      <h3>{activePipelineJob.name}</h3>
                    </div>
                    <span className={pipelineStatusClass(activePipelineJob.status)}>
                      {pipelineStatusLabel(activePipelineJob.status)}
                    </span>
                  </div>

                  <p className="pipeline-run-summary">{summarizeJobOutput(activePipelineJob)}</p>

                  <div className="pipeline-run-metadata">
                    <span>Job {activePipelineJob.job_id}</span>
                    <span>Started {formatDateTime(activePipelineJob.started_at_utc)}</span>
                    <span>Finished {formatDateTime(activePipelineJob.finished_at_utc)}</span>
                    <span>Exit {activePipelineJob.returncode ?? 'Pending'}</span>
                  </div>

                  {activeJobLog ? (
                    <details className="technical-log-details">
                      <summary>Technical log</summary>
                      <pre>{activeJobLog}</pre>
                    </details>
                  ) : null}
                </div>
              ) : pipelineActionError ? (
                <div className="pipeline-run-card error">
                  <div className="pipeline-run-card-header">
                    <div>
                      <p className="label-text">Action Failed</p>
                      <h3>Action could not complete</h3>
                    </div>
                    <span className="status-badge danger">Failed</span>
                  </div>
                  <p className="pipeline-run-summary">{pipelineActionError}</p>
                </div>
              ) : pipelineActionNotice ? (
                <div className="pipeline-run-card">
                  <div className="pipeline-run-card-header">
                    <div>
                      <p className="label-text">Action Complete</p>
                      <h3>{pipelineActionNotice}</h3>
                    </div>
                    <span className="status-badge ok">Complete</span>
                  </div>
                </div>
              ) : (
                <p className="muted">
                  Update results after yesterday&apos;s games are final. Generate today&apos;s picks after lineups and odds are ready.
                </p>
              )}
            </section>

            {lineupCoverage?.summary ? (
              <section className="panel">
                <div className="panel-header">
                  <div>
                    <h2>Lineup Coverage Snapshot</h2>
                    <p>Official batting orders currently available for today&apos;s slate.</p>
                  </div>
                </div>

                <div className="mini-metric-row">
                  <span>{lineupCoverage.summary.total_games} scheduled games</span>
                  <span>{lineupCoverage.summary.games_with_both_lineups} games with both lineups</span>
                  <span>
                    {lineupCoverage.summary.posted_team_lineups}/
                    {lineupCoverage.summary.total_team_lineups} team lineups posted
                  </span>
                  <span>{lineupCoverage.summary.imported_batters} batters imported</span>
                </div>
              </section>
            ) : null}

            <section className="content-grid two-column-main">
              <AlertsPanel alertsPayload={alertsPayload} onRefresh={() => loadDashboard({ showFullScreen: false })} />
              <AutomationStatusPanel automationStatus={automationStatus} />
            </section>

            <LineupWatchPanel lineupWatch={lineupWatch} />

            <DataFreshnessPanel fileStatus={fileStatus} />

            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2>Recent Pipeline Jobs</h2>
                  <p>Recent actions started from this page.</p>
                </div>
              </div>
              {pipelineJobs.length ? (
                <div className="table-card compact-table-card">
                  <table>
                    <thead>
                      <tr>
                        <th>Job</th>
                        <th>Status</th>
                        <th>Started</th>
                        <th>Finished</th>
                        <th>Exit</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pipelineJobs.map((job) => (
                        <tr key={job.job_id}>
                          <td data-label="Job">{job.name}</td>
                          <td data-label="Status">
                            <span
                              className={
                                job.status === 'complete'
                                  ? 'status-badge ok'
                                  : job.status === 'failed'
                                    ? 'status-badge danger'
                                    : 'status-badge warn'
                              }
                            >
                              {job.status}
                            </span>
                          </td>
                          <td data-label="Started">{job.started_at_utc ?? 'Not started'}</td>
                          <td data-label="Finished">{job.finished_at_utc ?? 'Still running'}</td>
                          <td data-label="Exit">{job.returncode ?? 'Pending'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="muted">No actions have run since this service started.</p>
              )}
            </section>

            <section className="panel deployment-status-panel">
              <div className="panel-header">
                <div>
                  <h2>Hosted Service</h2>
                  <p>Live Railway version, build path, and runtime guardrails.</p>
                </div>
                <span className={hostedStatus.className}>{hostedStatus.label}</span>
              </div>

              <div className="deployment-status-grid">
                <div>
                  <span>Live commit</span>
                  <strong>{shortIdentifier(deployment?.git_commit_sha)}</strong>
                  <small>{deployment?.git_branch ? `Branch ${deployment.git_branch}` : 'Branch unknown'}</small>
                </div>
                <div>
                  <span>Deployment</span>
                  <strong>{shortIdentifier(deployment?.deployment_id, 8)}</strong>
                  <small>{deployment?.environment_name ?? deployment?.environment ?? 'Environment unknown'}</small>
                </div>
                <div>
                  <span>Build path</span>
                  <strong>{deployment?.configured_builder ?? 'Dockerfile'}</strong>
                  <small>Healthcheck {deployment?.healthcheck_path ?? '/api/health'}</small>
                </div>
                <div>
                  <span>Service</span>
                  <strong>{deployment?.service_name ?? 'local'}</strong>
                  <small>{deployment?.public_domain ?? 'No public domain reported'}</small>
                </div>
                <div>
                  <span>Runtime</span>
                  <strong>{deployment?.environment ?? 'local'}</strong>
                  <small>Port {deployment?.port ?? 'local'}</small>
                </div>
                <div>
                  <span>Access</span>
                  <strong>{deployment?.auth_enabled ? 'Auth enabled' : 'Auth off'}</strong>
                  <small>{deployment?.service_id ? `Service ${shortIdentifier(deployment.service_id, 8)}` : 'Local service'}</small>
                </div>
              </div>
            </section>

            <section className="panel status-panel">
              <div className="panel-header">
                <div>
                  <h2>Pipeline Status</h2>
                  <p>Current health summary from the daily automation checks.</p>
                </div>
                <span className={pipelineStatus?.healthy ? 'status-badge ok' : 'status-badge warn'}>
                  {pipelineStatus?.healthy ? 'Healthy' : 'Review'}
                </span>
              </div>
              <div className="pipeline-health-card">
                <div className="pipeline-health-grid">
                  <div>
                    <span className="label-text">Status</span>
                    <strong>{pipelineHealth.status ?? (pipelineStatus?.healthy ? 'healthy' : 'review')}</strong>
                  </div>
                  <div>
                    <span className="label-text">Passed Checks</span>
                    <strong>{pipelineHealth.pass ?? 'Not checked'}</strong>
                  </div>
                  <div>
                    <span className="label-text">Warnings</span>
                    <strong>{pipelineHealth.warn ?? 'Not checked'}</strong>
                  </div>
                  <div>
                    <span className="label-text">Checked</span>
                    <strong>{pipelineHealth.checkedAt ?? 'Not checked'}</strong>
                  </div>
                </div>

                {pipelineStatusLog ? (
                  <details className="technical-log-details">
                    <summary>Technical status output</summary>
                    <pre>{pipelineStatusLog}</pre>
                  </details>
                ) : null}
              </div>
            </section>
          </>
        ) : null}
      </main>
    </div>
  )
}

export default App
