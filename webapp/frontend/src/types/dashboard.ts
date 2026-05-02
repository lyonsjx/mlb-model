

export type PickRow = {
  batter_id?: string | number
  batter_name?: string
  team?: string
  opponent?: string
  sportsbook?: string
  american_odds?: number
  calibrated_hit_probability_pct?: number
  sportsbook_implied_probability_pct?: number
  model_edge_pct?: number
  suggested_units?: number
  suggested_stake_dollars?: number
  batting_order?: number | string
  opposing_starting_pitcher_name?: string
}

export type GameSummaryRow = {
  matchup: string
  recommended_picks: number
  edge_rows: number
  first_pitch_time_utc?: string | null
  max_edge_pct?: number | null
  avg_edge_pct?: number | null
}

export type BetSummary = {
  logged_bets: number
  pending_bets: number
  settled_bets: number
  pending_exposure: number
  settled_profit_loss: number
  settled_roi_pct: number
}

export type BetLogRow = {
  bet_date: string
  game_date: string
  batter_id: string | number | null
  batter_name: string
  team: string
  opponent: string
  sportsbook: string
  market: string
  line: number
  american_odds: number
  stake_units: number
  stake_dollars: number
  status: string
  result: string
  profit_loss_dollars: number
  notes: string
}

export type BankrollPayload = {
  settings: {
    starting_bankroll: number
    current_bankroll: number
    unit_pct: number
    standard_units: number
    strong_edge_units: number
    strong_edge_threshold_pct: number
    max_units_per_pick: number
  }
  metrics: {
    unit_size_dollars: number
    profit_loss_dollars: number
    roi_pct: number
  }
}

export type CalibrationSummary = {
  rows?: number
  actual_hit_rate_pct?: number
  avg_model_probability_pct?: number
  calibration_error_pct?: number
}

export type OverviewPayload = {
  recommended_picks_count: number
  max_edge_pct?: number | null
  avg_edge_pct?: number | null
  top_picks: PickRow[]
  games_summary: GameSummaryRow[]
  bet_summary: BetSummary
  bankroll: BankrollPayload
  calibration_summary?: CalibrationSummary | null
}

export type PipelineStatus = {
  healthy: boolean
  stdout: string
  stderr: string
  returncode: number
}

export type LineupCoverageSummary = {
  total_games: number
  games_with_both_lineups: number
  games_with_any_lineup: number
  posted_team_lineups: number
  total_team_lineups: number
  missing_team_lineups: number
  imported_batters: number
}

export type LineupCoverageRow = {
  game_date?: string
  game_pk?: number | string
  first_pitch_time_utc?: string | null
  game_status?: string
  away_team?: string
  home_team?: string
  away_lineup_posted?: boolean
  home_lineup_posted?: boolean
  any_lineup_posted?: boolean
  both_lineups_posted?: boolean
  posted_lineup_teams_count?: number
  away_batters_imported?: number
  home_batters_imported?: number
}

export type LineupCoveragePayload = {
  available: boolean
  summary: LineupCoverageSummary
  rows: LineupCoverageRow[]
}

export type FileStatusEntry = {
  exists: boolean
  path: string
  name: string
  modified_at: string | null
  size_bytes: number | null
}

export type FileStatusPayload = {
  files: Record<string, FileStatusEntry>
}

export type PageKey =
  | 'overview'
  | 'recommended-picks'
  | 'todays-games'
  | 'bankroll'
  | 'bet-tracking'
  | 'reports'
  | 'pipeline-status'
