import { useEffect, useState } from 'react'
import { Activity, Play, RefreshCw } from 'lucide-react'
import Sidebar from './components/Sidebar'
import PageHeader from './components/PageHeader'
import DataFreshnessPanel from './components/DataFreshnessPanel'
import OverviewPage from './pages/OverviewPage'
import RecommendedPicksPage from './pages/RecommendedPicksPage'
import TodaysGamesPage from './pages/TodaysGamesPage'
import BetTrackingPage from './pages/BetTrackingPage'
import BankrollPage from './pages/BankrollPage'
import ReportsPage from './pages/ReportsPage'
import { API_BASE_URL } from './lib/api'
import type {
  BetLogRow,
  FileStatusPayload,
  LineupCoveragePayload,
  OverviewPayload,
  PageKey,
  PickRow,
  PipelineStatus,
} from './types/dashboard'
import './App.css'

function App() {
  const [overview, setOverview] = useState<OverviewPayload | null>(null)
  const [pipelineStatus, setPipelineStatus] = useState<PipelineStatus | null>(null)
  const [lineupCoverage, setLineupCoverage] = useState<LineupCoveragePayload | null>(null)
  const [fileStatus, setFileStatus] = useState<FileStatusPayload | null>(null)
  const [recommendedPicks, setRecommendedPicks] = useState<PickRow[]>([])
  const [betRows, setBetRows] = useState<BetLogRow[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [activePage, setActivePage] = useState<PageKey>('overview')
  const [isRunningPipeline, setIsRunningPipeline] = useState(false)
  const [runningPipelineEndpoint, setRunningPipelineEndpoint] = useState<string | null>(null)
  const [pipelineActionMessage, setPipelineActionMessage] = useState<string | null>(null)

  async function loadDashboard(options: { showFullScreen?: boolean } = {}) {
    const showFullScreen = options.showFullScreen ?? !overview
    if (showFullScreen) {
      setIsLoading(true)
    } else {
      setIsRefreshing(true)
    }
    setError(null)

    try {
      const [
        overviewResponse,
        statusResponse,
        recommendedPicksResponse,
        betLogResponse,
        lineupCoverageResponse,
        fileStatusResponse,
      ] = await Promise.all([
        fetch(`${API_BASE_URL}/api/overview`),
        fetch(`${API_BASE_URL}/api/pipeline/status`),
        fetch(`${API_BASE_URL}/api/recommended-picks`),
        fetch(`${API_BASE_URL}/api/bet-log`),
        fetch(`${API_BASE_URL}/api/lineup-coverage`),
        fetch(`${API_BASE_URL}/api/file-status`),
      ])

      if (!overviewResponse.ok) {
        throw new Error(`Overview API failed with ${overviewResponse.status}`)
      }

      if (!statusResponse.ok) {
        throw new Error(`Pipeline status API failed with ${statusResponse.status}`)
      }

      if (!recommendedPicksResponse.ok) {
        throw new Error(`Recommended picks API failed with ${recommendedPicksResponse.status}`)
      }

      if (!betLogResponse.ok) {
        throw new Error(`Bet log API failed with ${betLogResponse.status}`)
      }

      if (!lineupCoverageResponse.ok) {
        throw new Error(`Lineup coverage API failed with ${lineupCoverageResponse.status}`)
      }

      if (!fileStatusResponse.ok) {
        throw new Error(`File status API failed with ${fileStatusResponse.status}`)
      }

      setOverview(await overviewResponse.json())
      setPipelineStatus(await statusResponse.json())

      const recommendedPicksPayload = await recommendedPicksResponse.json()
      setRecommendedPicks(recommendedPicksPayload.rows ?? [])

      const betLogPayload = await betLogResponse.json()
      setBetRows(betLogPayload.rows ?? [])

      const lineupCoveragePayload = await lineupCoverageResponse.json()
      setLineupCoverage(lineupCoveragePayload)

      const fileStatusPayload = await fileStatusResponse.json()
      setFileStatus(fileStatusPayload)
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : 'Unknown error')
    } finally {
      if (showFullScreen) {
        setIsLoading(false)
      }
      setIsRefreshing(false)
    }
  }

  async function runPipelineCommand(endpoint: string, successMessage: string) {
    setIsRunningPipeline(true)
    setRunningPipelineEndpoint(endpoint)
    setPipelineActionMessage(null)

    try {
      const response = await fetch(`${API_BASE_URL}${endpoint}`, { method: 'POST' })

      if (!response.ok) {
        const errorPayload = await response.json().catch(() => null)
        throw new Error(errorPayload?.detail || `${successMessage} failed with ${response.status}`)
      }

      const payload = await response.json()
      setPipelineActionMessage(payload.output || successMessage)
      await loadDashboard()
    } catch (pipelineError) {
      setPipelineActionMessage(
        pipelineError instanceof Error ? pipelineError.message : 'Unknown pipeline error',
      )
    } finally {
      setIsRunningPipeline(false)
      setRunningPipelineEndpoint(null)
    }
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadDashboard({ showFullScreen: true })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  if (isLoading) {
    return (
      <main className="app-shell centered-state">
        <Activity className="spin-icon" size={38} />
        <h1>Loading MLB dashboard...</h1>
        <p>Reading reports, bankroll settings, and pipeline status.</p>
      </main>
    )
  }

  if (error || !overview) {
    return (
      <main className="app-shell centered-state">
        <h1>Dashboard could not load</h1>
        <p>{error}</p>
        <p className="muted">Make sure the FastAPI backend is running on port 8001.</p>
        <button className="primary-button" onClick={() => loadDashboard({ showFullScreen: true })}>
          Try again
        </button>
      </main>
    )
  }

  const pageTitleMap: Record<PageKey, { title: string; description: string; eyebrow: string }> = {
    overview: {
      eyebrow: 'MLB Model Command Center',
      title: 'Batter Hit Dashboard',
      description:
        'React dashboard powered by your local FastAPI backend, daily reports, bet log, and bankroll settings.',
    },
    'recommended-picks': {
      eyebrow: 'Picks',
      title: 'Recommended Picks',
      description: 'Review the strongest model edges with bankroll-aware suggested stakes.',
    },
    'todays-games': {
      eyebrow: 'Slate',
      title: "Today's Games",
      description:
        'Review lineup coverage first, then the games that currently have predictions and matched odds.',
    },
    bankroll: {
      eyebrow: 'Risk Management',
      title: 'Bankroll',
      description: 'Track current bankroll, unit size, and staking rules.',
    },
    'bet-tracking': {
      eyebrow: 'Tracking',
      title: 'Bet Tracking',
      description: 'Add, settle, and audit bets from recommended picks.',
    },
    reports: {
      eyebrow: 'Reports',
      title: 'Reports',
      description: 'View daily cards, calibration reports, evaluation history, and quality checks.',
    },
    'pipeline-status': {
      eyebrow: 'System Health',
      title: 'Pipeline Status',
      description: 'Run daily workflows and review current pipeline health.',
    },
  }

  const pageHeader = pageTitleMap[activePage]

  return (
    <div className="app-layout">
      <Sidebar activePage={activePage} onPageChange={setActivePage} />

      <main className="app-shell">
        <PageHeader
          eyebrow={pageHeader.eyebrow}
          title={pageHeader.title}
          description={pageHeader.description}
          onRefresh={() => loadDashboard({ showFullScreen: false })}
          isRefreshing={isRefreshing}
        />

        {activePage === 'overview' ? (
          <OverviewPage
            overview={overview}
            pipelineStatus={pipelineStatus}
            fileStatus={fileStatus}
          />
        ) : null}

        {activePage === 'recommended-picks' ? (
          <RecommendedPicksPage picks={recommendedPicks} />
        ) : null}

        {activePage === 'todays-games' ? (
          <TodaysGamesPage overview={overview} lineupCoverage={lineupCoverage} />
        ) : null}

        {activePage === 'bankroll' ? (
          <BankrollPage
            bankroll={overview.bankroll}
            betSummary={overview.bet_summary}
            onRefresh={loadDashboard}
          />
        ) : null}

        {activePage === 'bet-tracking' ? (
          <BetTrackingPage
            picks={recommendedPicks}
            betRows={betRows}
            betSummary={overview.bet_summary}
            onRefresh={loadDashboard}
          />
        ) : null}

        {activePage === 'reports' ? <ReportsPage /> : null}

        {activePage === 'pipeline-status' ? (
          <>
            <section className="panel">
              <div className="panel-header">
                <div>
                  <h2>Pipeline Controls</h2>
                  <p>Run the two daily workflows from the React app.</p>
                </div>

                <div className="button-row">
                  <button
                    className="secondary-button"
                    onClick={() =>
                      runPipelineCommand('/api/pipeline/run-daily-update', 'Daily results update complete.')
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
                      : 'Run results update'}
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

              {pipelineActionMessage ? (
                <pre className="pipeline-action-output">{pipelineActionMessage}</pre>
              ) : (
                <p className="muted">
                  Use results update in the morning to import and evaluate yesterday. Use generate
                  today&apos;s picks after lineups and odds are ready.
                </p>
              )}
            </section>

            {lineupCoverage?.summary ? (
              <section className="panel">
                <div className="panel-header">
                  <div>
                    <h2>Lineup Coverage Snapshot</h2>
                    <p>Official batting orders currently available to the model.</p>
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

            <DataFreshnessPanel fileStatus={fileStatus} />

            <section className="panel status-panel">
              <div className="panel-header">
                <div>
                  <h2>Pipeline Status</h2>
                  <p>Output from your existing status-check script.</p>
                </div>
                <span className={pipelineStatus?.healthy ? 'status-badge ok' : 'status-badge warn'}>
                  {pipelineStatus?.healthy ? 'Healthy' : 'Review'}
                </span>
              </div>
              <pre>{pipelineStatus?.stdout || 'No status output available.'}</pre>
            </section>
          </>
        ) : null}
      </main>
    </div>
  )
}

export default App
