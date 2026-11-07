

export type PickRow = {
  game_pk?: string | number | null
  batter_id?: string | number
  batter_name?: string
  team?: string
  opponent?: string
  game_date?: string
  sportsbook?: string
  market?: string
  line?: number
  american_odds?: number
  sportsbook_implied_probability_pct?: number
  prediction_model_variant?: string | null
  lineup_bucket_model_used?: string | null
  global_calibrated_hit_probability_pct?: number | null
  global_raw_hit_probability_pct?: number | null
  calibrated_hit_probability_pct?: number
  blended_hit_probability_pct?: number
  raw_hit_probability_pct?: number
  raw_model_edge_pct?: number
  model_edge_pct?: number
  segment_calibrated_probability_pct?: number | null
  segment_calibrated_edge_pct?: number | null
  segment_calibration_adjustment_pct?: number | null
  segment_calibration_scope?: string | null
  segment_calibration_sample_size?: number | null
  segment_actual_hit_rate_pct?: number | null
  lineup_bucket?: string | null
  probability_bucket?: string | null
  data_quality_bucket?: string | null
  data_quality_flag?: string
  event_matchup_matches_prediction?: boolean | string
  available_books_count?: number
  other_books?: string
  pick_key?: string
  workflow_status?: string
  lineup_impact_status?: string
  portfolio_team_game_pick_number?: number | null
  portfolio_game_pick_number?: number | null
  portfolio_warning?: string | null
  portfolio_stake_multiplier?: number | null
  portfolio_cap_reason?: string | null
  watchlist_reason?: string
  recommendation_tier?: 'Recommended' | 'Watchlist' | 'Radar' | string
  strategy_mode?: string
  suggested_units?: number
  suggested_stake_dollars?: number
  radar_status?: string
  radar_reason?: string
  price_target?: string
  target_american_odds?: number | null
  target_implied_probability_pct?: number | null
  best_book?: string
  best_odds?: number
  worst_book?: string
  worst_odds?: number
  book_implied_spread_pct?: number | null
  batting_order?: number | string
  opposing_starting_pitcher_name?: string
  batter_stand?: string
  matchup_batter_stand?: string
  opposing_starting_pitcher_throws?: string
  batter_season_batting_avg_before?: number | null
  batter_season_woba_before?: number | null
  batter_season_babip_before?: number | null
  batter_season_k_rate_before?: number | null
  batter_season_walk_rate_before?: number | null
  batter_last_7_games_hit_rate?: number | null
  batter_last_14_games_hit_rate?: number | null
  batter_last_7_games_k_rate?: number | null
  batter_last_7_games_walk_rate?: number | null
  batter_last_7_games_babip?: number | null
  batter_season_xba_before?: number | null
  batter_last_7_games_xba?: number | null
  batter_season_xslg_before?: number | null
  batter_last_7_games_xslg?: number | null
  batter_season_xwoba_before?: number | null
  batter_last_7_games_xwoba?: number | null
  batter_season_hard_hit_rate_before?: number | null
  batter_last_7_games_hard_hit_rate?: number | null
  batter_season_barrel_rate_before?: number | null
  batter_last_7_games_barrel_rate?: number | null
  batter_season_line_drive_rate_before?: number | null
  batter_last_7_games_line_drive_rate?: number | null
  batter_season_ground_ball_rate_before?: number | null
  batter_last_7_games_ground_ball_rate?: number | null
  batter_season_fly_ball_rate_before?: number | null
  batter_last_7_games_fly_ball_rate?: number | null
  batter_season_popup_rate_before?: number | null
  batter_last_7_games_popup_rate?: number | null
  batter_season_chase_rate_before?: number | null
  batter_last_7_games_chase_rate?: number | null
  batter_season_swing_rate_before?: number | null
  batter_last_7_games_swing_rate?: number | null
  batter_season_whiff_rate_before?: number | null
  batter_last_7_games_whiff_rate?: number | null
  batter_season_avg_exit_velocity_before?: number | null
  batter_last_7_games_avg_exit_velocity?: number | null
  batter_season_avg_launch_angle_before?: number | null
  batter_last_7_games_avg_launch_angle?: number | null
  opp_pitcher_season_k_rate_before?: number | null
  opp_pitcher_season_walk_rate_before?: number | null
  opp_pitcher_season_batting_avg_allowed_before?: number | null
  opp_pitcher_season_woba_allowed_before?: number | null
  opp_pitcher_season_xba_allowed_before?: number | null
  opp_pitcher_last_3_games_xba_allowed?: number | null
  opp_pitcher_season_xslg_allowed_before?: number | null
  opp_pitcher_last_3_games_xslg_allowed?: number | null
  opp_pitcher_season_xwoba_allowed_before?: number | null
  opp_pitcher_last_3_games_xwoba_allowed?: number | null
  opp_pitcher_season_hard_hit_rate_allowed_before?: number | null
  opp_pitcher_last_3_games_hard_hit_rate_allowed?: number | null
  opp_pitcher_season_barrel_rate_allowed_before?: number | null
  opp_pitcher_last_3_games_barrel_rate_allowed?: number | null
  opp_pitcher_season_line_drive_rate_allowed_before?: number | null
  opp_pitcher_last_3_games_line_drive_rate_allowed?: number | null
  opp_pitcher_season_ground_ball_rate_allowed_before?: number | null
  opp_pitcher_last_3_games_ground_ball_rate_allowed?: number | null
  opp_pitcher_season_fly_ball_rate_allowed_before?: number | null
  opp_pitcher_last_3_games_fly_ball_rate_allowed?: number | null
  opp_pitcher_season_popup_rate_allowed_before?: number | null
  opp_pitcher_last_3_games_popup_rate_allowed?: number | null
  opp_pitcher_season_chase_rate_allowed_before?: number | null
  opp_pitcher_last_3_games_chase_rate_allowed?: number | null
  opp_pitcher_season_swing_rate_allowed_before?: number | null
  opp_pitcher_last_3_games_swing_rate_allowed?: number | null
  opp_pitcher_season_whiff_rate_allowed_before?: number | null
  opp_pitcher_last_3_games_whiff_rate_allowed?: number | null
  opp_pitcher_season_avg_exit_velocity_allowed_before?: number | null
  opp_pitcher_last_3_games_avg_exit_velocity_allowed?: number | null
  opp_pitcher_season_avg_launch_angle_allowed_before?: number | null
  opp_pitcher_last_3_games_avg_launch_angle_allowed?: number | null
  batter_split_xba_before?: number | null
  batter_split_xslg_before?: number | null
  batter_split_xwoba_before?: number | null
  batter_split_hard_hit_rate_before?: number | null
  batter_split_barrel_rate_before?: number | null
  batter_split_line_drive_rate_before?: number | null
  batter_split_ground_ball_rate_before?: number | null
  batter_split_fly_ball_rate_before?: number | null
  batter_split_popup_rate_before?: number | null
  batter_split_avg_exit_velocity_before?: number | null
  batter_split_avg_launch_angle_before?: number | null
  pitcher_split_xba_allowed_before?: number | null
  pitcher_split_xslg_allowed_before?: number | null
  pitcher_split_xwoba_allowed_before?: number | null
  pitcher_split_hard_hit_rate_allowed_before?: number | null
  pitcher_split_barrel_rate_allowed_before?: number | null
  pitcher_split_line_drive_rate_allowed_before?: number | null
  pitcher_split_ground_ball_rate_allowed_before?: number | null
  pitcher_split_fly_ball_rate_allowed_before?: number | null
  pitcher_split_popup_rate_allowed_before?: number | null
  pitcher_split_avg_exit_velocity_allowed_before?: number | null
  pitcher_split_avg_launch_angle_allowed_before?: number | null
}

export type PickRadarRow = {
  game_date?: string
  batter_id?: string | number | null
  batter_name?: string
  team?: string
  opponent?: string
  batting_order?: number | string
  opposing_starting_pitcher_name?: string
  radar_status?: string
  radar_reason?: string
  price_target?: string
  target_american_odds?: number | null
  target_implied_probability_pct?: number | null
  sportsbook?: string
  american_odds?: number
  sportsbook_implied_probability_pct?: number
  prediction_model_variant?: string | null
  lineup_bucket_model_used?: string | null
  global_calibrated_hit_probability_pct?: number | null
  global_raw_hit_probability_pct?: number | null
  calibrated_hit_probability_pct?: number
  blended_hit_probability_pct?: number
  raw_hit_probability_pct?: number
  raw_model_edge_pct?: number
  model_edge_pct?: number
  segment_calibrated_probability_pct?: number | null
  segment_calibrated_edge_pct?: number | null
  segment_calibration_adjustment_pct?: number | null
  segment_calibration_scope?: string | null
  segment_calibration_sample_size?: number | null
  segment_actual_hit_rate_pct?: number | null
  lineup_bucket?: string | null
  probability_bucket?: string | null
  data_quality_bucket?: string | null
  data_quality_flag?: string
  event_matchup_matches_prediction?: boolean | string
  available_books_count?: number
  best_book?: string
  best_odds?: number
  worst_book?: string
  worst_odds?: number
  book_implied_spread_pct?: number | null
}

export type LeagueBenchmarkValues = {
  battingAverage: number
  woba: number
  xwoba: number
  xba: number
  xslg: number
  avgEv: number
  hardHitRate: number
  barrelRate: number
  hitGameRate: number
  launchAngle: number
}

export type LeagueBenchmarksPayload = {
  as_of_date: string
  season_year: number
  source: string
  degraded: boolean
  values: LeagueBenchmarkValues
  labels?: Partial<Record<keyof LeagueBenchmarkValues, string>>
}

export type RecommendationRulesPayload = {
  strategy_profiles?: Record<string, {
    label: string
    description: string
    min_edge_pct: number
    min_probability_pct: number
    max_implied_probability_pct?: number | null
    min_american_odds?: number | null
  }>
  lineup_slot_rules?: Record<string, {
    min_edge_pct: number
    min_probability_pct: number
  }>
  watchlist?: {
    edge_relaxation_pct: number
    min_edge_floor_pct: number
    stake_multiplier?: number
  }
  radar?: {
    addable_status?: string
    stake_multiplier?: number
    description?: string
  }
  price?: {
    min_american_odds?: number | null
    description?: string
  }
  portfolio?: {
    max_official_per_team_game: number
    max_official_per_game: number
    third_team_game_stake_multiplier: number
    overflow_tier: string
  }
  latest_tuning_basis?: {
    report?: string
    balanced_profile?: string
    selective_profile?: string
    note?: string
  }
}

export type RecommendedPicksPayload = {
  rows?: PickRow[]
  watchlist_rows?: PickRow[]
  radar_bet_rows?: PickRow[]
  radar_rows?: PickRadarRow[]
  board_explainer?: PickBoardExplainer
  scan_status?: PickBoardScanStatus
  strategy?: Record<string, string | number | null>
  recommendation_rules?: RecommendationRulesPayload
  league_benchmarks?: LeagueBenchmarksPayload
  evidence_metadata?: Record<string, Record<string, string>>
  error?: string
  degraded?: boolean
}

export type PickBoardBlocker = {
  reason: string
  count: number
}

export type PickBoardDiagnostic = {
  status: 'pass' | 'warn' | 'fail' | string
  label: string
  detail: string
  action?: string
  count?: number
}

export type PickBoardScanStatus = {
  enabled?: boolean
  running?: boolean
  interval_seconds?: number
  last_scan_at_utc?: string | null
  next_scan_at_utc?: string | null
  seconds_until_next_scan?: number | null
  last_error?: string | null
}

export type PickBoardExplainer = {
  status?: 'ready' | 'waiting' | 'blocked' | 'filtered' | 'error' | string
  headline?: string
  detail?: string
  display_detail?: string
  rows_evaluated?: number
  recommended_count?: number
  watchlist_count?: number
  radar_bet_count?: number
  price_target_count?: number
  strategy_mode?: string
  blockers?: PickBoardBlocker[]
  top_edge_rows?: GameTopEdgeRow[]
  diagnostics?: PickBoardDiagnostic[]
}

export type GameTopEdgeRow = {
  batter_id?: string | number | null
  batter_name?: string | null
  team?: string | null
  opponent?: string | null
  sportsbook?: string | null
  american_odds?: number | null
  calibrated_hit_probability_pct?: number | null
  blended_hit_probability_pct?: number | null
  sportsbook_implied_probability_pct?: number | null
  raw_model_edge_pct?: number | null
  model_edge_pct?: number | null
  data_quality_flag?: string | null
  block_reason?: string | null
}

export type GameSummaryRow = {
  matchup: string
  readiness_status?: string
  readiness_detail?: string
  recommended_picks: number
  recommendation_candidate_rows?: number
  watchlist_rows?: number
  recommendation_block_reason?: string | null
  top_edge_rows?: GameTopEdgeRow[]
  edge_rows: number
  prediction_rows?: number
  odds_matched_rows?: number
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
  game_pk?: string | number | null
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
  strategy_mode?: string
  prediction_model_variant?: string | null
  lineup_bucket_model_used?: string | null
  global_calibrated_hit_probability_pct?: number | null
  global_raw_hit_probability_pct?: number | null
  calibrated_hit_probability_pct?: number | null
  blended_hit_probability_pct?: number | null
  raw_hit_probability_pct?: number | null
  sportsbook_implied_probability_pct?: number | null
  model_edge_pct?: number | null
  raw_model_edge_pct?: number | null
  data_quality_flag?: string | null
  batting_order?: string | number | null
  opposing_starting_pitcher_name?: string | null
  batter_stand?: string | null
  matchup_batter_stand?: string | null
  opposing_starting_pitcher_throws?: string | null
  notes: string
}

export type BatterGameStoryPlateAppearance = {
  index: number
  game_pk?: string
  inning?: string | number | null
  inning_half?: string | null
  inning_label: string
  at_bat_number?: string | number | null
  pitch_number?: string | number | null
  event: string
  result: string
  abbreviation: string
  description?: string
  is_hit: boolean
  is_at_bat: boolean
  total_bases: number
  launch_speed?: number | null
  launch_angle?: number | null
  hit_distance?: number | null
  batted_ball_type?: string | null
  hc_x?: number | null
  hc_y?: number | null
}

export type BatterGameStorySprayPoint = {
  index: number
  result: string
  is_hit: boolean
  hc_x: number
  hc_y: number
  launch_speed?: number | null
  launch_angle?: number | null
}

export type BatterGameStoryBetReview = {
  price?: {
    status?: string | null
    tone?: 'good' | 'neutral' | 'bad' | string | null
    summary?: string | null
    opening_american_odds?: number | null
    latest_american_odds?: number | null
    opening_implied_probability_pct?: number | null
    latest_implied_probability_pct?: number | null
    clv_implied_probability_pct?: number | null
    market?: string | null
    line?: string | number | null
  } | null
  outcome?: {
    status?: string | null
    tone?: 'good' | 'neutral' | 'bad' | string | null
    summary?: string | null
    result?: string | null
    plate_appearances?: number | null
    at_bats?: number | null
    hits?: number | null
    batted_balls?: number | null
    hard_hit_balls?: number | null
    avg_exit_velocity?: number | null
    avg_launch_angle?: number | null
    hard_hit_rate_pct?: number | null
  } | null
  model?: {
    status?: string | null
    tone?: 'good' | 'neutral' | 'bad' | string | null
    summary?: string | null
    probability_pct?: number | null
    market_implied_probability_pct?: number | null
    edge_pct?: number | null
    segment_adjustment_pct?: number | null
    segment_scope?: string | null
    lineup_bucket?: string | null
    probability_bucket?: string | null
    data_quality_flag?: string | null
    prediction_model_variant?: string | null
  } | null
  checks?: {
    label: string
    value?: string | number | boolean | null
    status?: 'pass' | 'warn' | 'fail' | string
    detail?: string | null
  }[]
} | null

export type BatterGameStoryPayload = {
  available: boolean
  status: string
  headline: string
  summary: string
  detail?: string
  plate_appearances: BatterGameStoryPlateAppearance[]
  spray_points: BatterGameStorySprayPoint[]
  totals: {
    plate_appearances: number
    at_bats: number
    hits: number
    total_bases: number
  }
  game_pk?: string
  ambiguous_game?: boolean
  candidate_game_pks?: string[]
  model_context?: Partial<PerformanceBetDetail> | null
  bet_review?: BatterGameStoryBetReview
  ballpark?: {
    game_pk?: string
    home_team?: string | null
    away_team?: string | null
    venue_name?: string | null
    dimensions?: {
      left_line_ft?: number | string | null
      left_center_ft?: number | string | null
      center_ft?: number | string | null
      right_center_ft?: number | string | null
      right_line_ft?: number | string | null
    }
  } | null
}

export type PlayerOption = {
  batter_id?: string | number | null
  batter_name: string
  team?: string | null
  opponent?: string | null
  game_date?: string | null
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

export type PipelineJob = {
  job_id: string
  name: string
  status: 'running' | 'complete' | 'failed'
  script_path: string
  args: string[]
  metadata: Record<string, unknown>
  returncode?: number | null
  stdout?: string
  stderr?: string
  started_at_utc?: string | null
  finished_at_utc?: string | null
}

export type DashboardAlert = {
  alert_id: string
  dedupe_key: string
  alert_type: string
  severity: 'low' | 'medium' | 'high'
  title: string
  body: string
  details: Record<string, unknown>
  source_job_id?: string | null
  is_read: boolean
  created_at_utc?: string | null
  updated_at_utc?: string | null
}

export type AlertsPayload = {
  summary: {
    total_count: number
    unread_count: number
    unread_high_count: number
  }
  alerts: DashboardAlert[]
}

export type AuthStatus = {
  auth_required: boolean
  authenticated: boolean
  username?: string | null
}

export type DeploymentPayload = {
  environment: string
  project_id?: string | null
  service_id?: string | null
  service_name?: string | null
  environment_name?: string | null
  deployment_id?: string | null
  git_commit_sha?: string | null
  git_branch?: string | null
  public_domain?: string | null
  configured_builder?: string | null
  healthcheck_path?: string | null
  port?: string | null
  auth_enabled: boolean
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
  venue_name?: string | null
  weather_condition?: string | null
  temperature_f?: number | string | null
  wind_text?: string | null
  wind_speed_mph?: number | string | null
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

export type LineupWatchSummary = {
  games_monitored: number
  games_ready: number
  games_open: number
  high_priority_games: number
  next_check_minutes?: number | null
}

export type LineupWatchRow = {
  game_date?: string
  game_pk?: number | string
  away_team?: string
  home_team?: string
  first_pitch_time_utc?: string | null
  minutes_to_first_pitch?: number | null
  watch_window_start_utc?: string | null
  expected_posting_start_utc?: string | null
  expected_posting_end_utc?: string | null
  away_lineup_posted?: boolean
  home_lineup_posted?: boolean
  both_lineups_posted?: boolean
  watch_status?: string
  priority?: string
  recommended_action?: string
}

export type LineupWatchPayload = {
  available: boolean
  now_utc?: string | null
  summary: LineupWatchSummary
  rows: LineupWatchRow[]
}

export type AutomationStatusPayload = {
  available: boolean
  summary: {
    checks_logged: number
    runs_logged: number
    skips_logged: number
    last_checked_at_utc?: string | null
    last_run_at_utc?: string | null
    last_decision?: string | null
    last_reason?: string | null
    last_trigger_type?: string | null
    last_workflow_status?: string | null
    last_workflow_completed_at_utc?: string | null
    last_edge_rows?: number | null
    last_recommended_picks?: number | null
    workflow_success_runs?: number
    workflow_failed_runs?: number
    enabled?: boolean
    running?: boolean
    interval_seconds?: number | null
    last_started_at_utc?: string | null
    last_skipped_at_utc?: string | null
    last_error?: string | null
    model_retrain_enabled?: boolean
    model_retrain_running?: boolean
    model_retrain_interval_seconds?: number | null
    model_retrain_timezone?: string | null
    model_retrain_scheduled_time?: string | null
    model_retrain_last_started_at_utc?: string | null
    model_retrain_last_skipped_at_utc?: string | null
    model_retrain_last_run_week?: string | null
    model_retrain_last_error?: string | null
  }
  recent_checks: Record<string, string | number | null>[]
  health?: {
    status: 'healthy' | 'warning' | 'danger' | string
    headline: string
    message: string
    warnings: Array<{
      severity: 'low' | 'medium' | 'high' | string
      title: string
      body: string
    }>
    last_checked_age_minutes?: number | null
    open_active_games?: number
    active_watch_games?: number
  }
  timeline?: Array<{
    key: string
    label: string
    status: 'complete' | 'waiting' | 'review' | 'failed' | string
    timestamp?: string | null
    detail?: string | null
    count?: number | string | null
  }>
}

export type FileStatusEntry = {
  exists: boolean
  path: string
  name: string
  modified_at: string | null
  size_bytes: number | null
}

export type DashboardAuditIssue = {
  label: string
  status: string
  issue: string
}

export type DashboardAuditSummary = {
  label: string
  status: 'pass' | 'warn' | 'fail' | 'missing' | string
  status_label: string
  row_count: number
  pass_count: number
  warn_count: number
  fail_count: number
  issue_count: number
  summary: string
  top_issues: DashboardAuditIssue[]
}

export type FileStatusPayload = {
  files: Record<string, FileStatusEntry>
  audits?: Record<string, DashboardAuditSummary>
  database_freshness?: {
    available: boolean
    expected_completed_results_date?: string | null
    status?: 'fresh' | 'stale' | 'unknown' | string
    headline?: string | null
    detail?: string | null
    raw_statcast_latest_date?: string | null
    game_batter_results_latest_date?: string | null
  }
}

export type DashboardPreferences = {
  preferred_sportsbooks: string[]
  hide_unpreferred_books: boolean
  strategy_mode: string
  min_edge_pct: number
  min_probability_pct: number
  max_implied_probability_pct?: number | null
  min_american_odds?: number | null
}

export type PreferencesPayload = {
  preferences: DashboardPreferences
  available_sportsbooks: string[]
  strategy_profiles?: RecommendationRulesPayload['strategy_profiles']
  recommendation_rules?: RecommendationRulesPayload
  password_management: string
}

export type PerformanceGroupRow = {
  group?: string | null
  bets: number
  settled_bets: number
  wins: number
  win_rate_pct?: number | null
  stake_dollars: number
  profit_loss_dollars: number
  roi_pct?: number | null
}

export type ClvSummary = {
  tracked_bets: number
  matched_bets: number
  positive_clv_bets: number
  positive_clv_rate_pct?: number | null
  avg_clv_implied_probability_pct?: number | null
}

export type ClvGroupRow = {
  group?: string | null
  bets: number
  matched_bets: number
  positive_clv_bets: number
  positive_clv_rate_pct?: number | null
  avg_clv_implied_probability_pct?: number | null
}

export type PerformanceBetDetail = BetLogRow & {
  row_index: number
  actual_hits?: number | null
  actual_hit?: number | null
  model_edge_pct?: number | null
  raw_model_edge_pct?: number | null
  calibrated_hit_probability_pct?: number | null
  blended_hit_probability_pct?: number | null
  sportsbook_implied_probability_pct?: number | null
  data_quality_flag?: string | null
  opening_implied_probability_pct?: number | null
  latest_american_odds?: number | null
  latest_implied_probability_pct?: number | null
  clv_implied_probability_pct?: number | null
  clv_status?: string | null
  clv_matched?: boolean | null
  batting_order?: number | string | null
  opposing_starting_pitcher_name?: string | null
}

export type PerformancePayload = {
  summary: BetSummary
  by_day: PerformanceGroupRow[]
  by_book: PerformanceGroupRow[]
  by_team: PerformanceGroupRow[]
  by_strategy: PerformanceGroupRow[]
  clv_summary: ClvSummary
  clv_by_strategy: ClvGroupRow[]
  evaluation_history: Record<string, string | number | null>[]
  bet_details: PerformanceBetDetail[]
}

export type PageKey =
  | 'overview'
  | 'performance'
  | 'recommended-picks'
  | 'todays-games'
  | 'bankroll'
  | 'bet-tracking'
  | 'settings'
  | 'reports'
  | 'pipeline-status'
