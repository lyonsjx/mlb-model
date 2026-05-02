# Batter Hit Baseline and Feature Group Backtest

This report asks a deliberately blunt question: which simple baselines or feature groups actually improve future-date hit prediction?

## Executive Read

- Best rolling feature-table result by Brier score: **baseline_global_train_hit_rate** at **0.25**.
- Brier improvement versus global hit-rate baseline: **0.0000**.
- The full feature set is currently worse than the simple global hit-rate baseline on rolling validation.

## Data Scanned

- Feature rows after target/date cleanup: **381**
- Unique dates: **5**
- Rolling test dates: **2026-04-27, 2026-04-28, 2026-04-29**

## Rolling Feature-Table Backtest

| model_name | rows | folds | accuracy | brier_score | log_loss | hit_rate_pct | avg_probability_pct | calibration_error_pct | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline_global_train_hit_rate | 290 | 3 | 0.531 | 0.25 | 0.6931 | 59.3 | 52.1 | 7.2 |  |
| baseline_lineup_slot_smoothed | 290 | 3 | 0.4759 | 0.2513 | 0.6958 | 59.3 | 51.8 | 7.5 |  |
| model_batter_season | 290 | 3 | 0.4862 | 0.253 | 0.7031 | 59.3 | 50.4 | 9.0 | 7 configured feature(s) |
| model_lineup_context | 290 | 3 | 0.5241 | 0.2561 | 0.706 | 59.3 | 49.7 | 9.6 | 6 configured feature(s) |
| model_source_core_no_splits | 290 | 3 | 0.4793 | 0.26 | 0.7141 | 59.3 | 49.5 | 9.8 | 8 configured feature(s) |
| model_matchup_engineered | 290 | 3 | 0.5414 | 0.2602 | 0.7352 | 59.3 | 49.9 | 9.4 | 14 configured feature(s) |
| model_batter_recent | 290 | 3 | 0.5207 | 0.2604 | 0.715 | 59.3 | 49.2 | 10.1 | 9 configured feature(s) |
| model_source_core_all | 290 | 3 | 0.5 | 0.2622 | 0.7194 | 59.3 | 49.9 | 9.4 | 9 configured feature(s) |
| model_pitcher_season | 290 | 3 | 0.4966 | 0.2628 | 0.7209 | 59.3 | 48.3 | 11.0 | 4 configured feature(s) |
| model_pitcher_split | 290 | 3 | 0.5 | 0.2685 | 0.7359 | 59.3 | 47.8 | 11.5 | 10 configured feature(s) |
| model_all_numeric | 290 | 3 | 0.4517 | 0.3064 | 0.8714 | 59.3 | 46.2 | 13.1 | 42 configured feature(s) |

## Market Probability Benchmarks

These use evaluated prediction/odds rows rather than the feature table, so they are not a direct feature-group fold comparison.

| model_name | rows | folds | accuracy | brier_score | log_loss | hit_rate_pct | avg_probability_pct | calibration_error_pct | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sportsbook_implied_probability | 528 | 7 | 0.6117 | 0.2337 | 0.6601 | 57.8 | 60.0 | -2.2 | evaluated on historical odds-result rows |
| deployed_model_probability | 528 | 7 | 0.5455 | 0.2764 | 0.7706 | 57.8 | 50.4 | 7.3 | evaluated on historical odds-result rows |

## Feature Groups Tested

| feature_group | feature_count | sample_features |
| --- | --- | --- |
| lineup_context | 6 | batting_order, is_top_3_batter, is_top_5_batter, is_bottom_4_batter, platoon_advantage, same_hand_matchup |
| batter_season | 7 | batter_season_xwoba_before, batter_season_xwoba_10game_avg, batter_season_xwoba_3game_avg, batter_season_xwoba_3game_std, batter_season_xwoba_5game_avg, batter_season_xwoba_5game_std |
| batter_recent | 9 | batter_last_7_games_xwoba, batter_recent_vs_season_xwoba_gap, batter_recent_weighted_xwoba, batter_recent_xwoba_10game_avg, batter_recent_xwoba_3game_avg, batter_recent_xwoba_3game_std |
| pitcher_season | 4 | opp_pitcher_season_xwoba_allowed_before, pitcher_is_contact_friendly, pitcher_is_contact_suppressor, pitcher_xwoba_allowed_weighted |
| pitcher_split | 10 | pitcher_split_xwoba_allowed_before, matchup_batter_recent_vs_pitcher_split_xwoba_minus, matchup_batter_recent_vs_pitcher_split_xwoba_plus, matchup_batter_recent_vs_pitcher_split_xwoba_times, matchup_batter_season_vs_pitcher_split_xwoba_minus, matchup_batter_season_vs_pitcher_split_xwoba_plus |
| matchup_engineered | 14 | matchup_batter_recent_vs_pitcher_season_xwoba_minus, matchup_batter_recent_vs_pitcher_season_xwoba_plus, matchup_batter_recent_vs_pitcher_season_xwoba_times, matchup_batter_recent_vs_pitcher_split_xwoba_minus, matchup_batter_recent_vs_pitcher_split_xwoba_plus, matchup_batter_recent_vs_pitcher_split_xwoba_times |
| source_core_no_splits | 8 | batting_order, batter_season_xwoba_before, opp_pitcher_season_xwoba_allowed_before, is_bottom_4_batter, is_top_3_batter, is_top_5_batter |
| source_core_all | 9 | batting_order, batter_season_xwoba_before, opp_pitcher_season_xwoba_allowed_before, pitcher_split_xwoba_allowed_before, is_bottom_4_batter, is_top_3_batter |
| all_numeric | 42 | batting_order, batter_season_xwoba_before, batter_last_7_games_xwoba, opp_pitcher_season_xwoba_allowed_before, pitcher_split_xwoba_allowed_before, batter_recent_vs_season_xwoba_gap |

## Recommended Next Step

Use the best-performing small feature group as the next challenger model, then retrain with a larger historical window before changing production picks.
