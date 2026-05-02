# Model Quality Audit

This audit combines training metrics, saved prediction evaluations, recommendation outcomes, and tracked bet-log results.

## Executive Read

- Training holdout currently underperforms the baseline on Brier score and log loss. That is the loudest model-quality warning.
- Positive-edge rows are materially overconfident: actual hit rate is below predicted probability.
- Historical recommended picks are negative ROI so far. Keep this as a monitoring signal because the sample is still small.
- Largest daily calibration miss is 2026-05-01 at 35.5 percentage points.
- Some high-probability buckets are overconfident. This suggests the model needs stronger calibration or stricter high-edge gates.

## Data Scanned

- Evaluation result files: **7**
- Evaluated odds rows: **2386**
- Unique best-price batter rows: **528**
- Historical recommended pick rows matched to outcomes: **80**
- Summary CSV: `reports/model_quality_audit_summary.csv`

## Overall Quality

| section | rows | hit_rate_pct | avg_model_probability_pct | avg_implied_probability_pct | calibration_error_pct | avg_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_odds_rows | 2386 | 57.9 | 50.6 | 62.4 | 7.3 | -11.7 | -184.3 | -7.7 | 0.2729 | 0.7593 |
| unique_best_price_rows | 528 | 57.8 | 50.4 | 60.0 | 7.3 | -9.5 | -19.68 | -3.7 | 0.2764 | 0.7706 |
| positive_edge_3_pct_plus | 122 | 54.9 | 66.4 | 54.8 | -11.5 | 11.6 | 2.1 | 1.7 | 0.2427 | 0.6793 |
| complete_matchup | 450 | 55.3 | 50.3 | 59.8 | 5.0 | -9.5 | -36.7 | -8.2 | 0.2792 | 0.7793 |
| recommended_picks | 80 | 61.3 | 69.6 | 63.0 | -8.3 | 6.6 | -2.74 | -3.4 | 0.2386 | 0.671 |

## Calibration by Probability Bucket

| bucket | rows | hit_rate_pct | avg_model_probability_pct | calibration_error_pct | avg_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| <50% | 203 | 54.2 | 31.7 | 22.5 | -27.1 | -19.23 | -9.5 | 0.3341 | 0.9246 |
| 50-55% | 65 | 55.4 | 52.1 | 3.2 | -2.6 | 1.62 | 2.5 | 0.2472 | 0.6876 |
| 55-60% | 82 | 58.5 | 58.0 | 0.6 | -1.8 | -2.61 | -3.2 | 0.2407 | 0.6744 |
| 60-65% | 64 | 59.4 | 62.3 | -3.0 | 0.5 | 0.2 | 0.3 | 0.2416 | 0.6762 |
| 65-70% | 51 | 56.9 | 67.6 | -10.7 | 6.0 | -2.62 | -5.1 | 0.2606 | 0.7176 |
| 70-75% | 49 | 71.4 | 72.3 | -0.8 | 6.4 | 4.3 | 8.8 | 0.2067 | 0.6047 |
| 75-80% | 11 | 63.6 | 76.4 | -12.8 | 5.3 | -1.23 | -11.2 | 0.2456 | 0.6905 |
| 80-85% | 2 | 50.0 | 81.9 | -31.9 | 34.0 | -0.57 | -28.7 | 0.3528 | 0.9578 |
| 85-90% | 1 | 100.0 | 85.1 | 14.9 | 16.3 | 0.45 | 45.5 | 0.0222 | 0.1613 |
| 90%+ | 0 |  |  |  |  |  |  |  |  |

## Edge Bucket Performance

| bucket | rows | hit_rate_pct | avg_model_probability_pct | calibration_error_pct | avg_edge_pct | unit_profit | roi_pct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| <-20% | 119 | 62.2 | 22.5 | 39.7 | -39.3 | 0.96 | 0.8 |
| -20 to -10% | 68 | 60.3 | 46.5 | 13.8 | -14.5 | -0.67 | -1.0 |
| -10 to 0% | 176 | 56.2 | 56.6 | -0.3 | -4.8 | -17.17 | -9.8 |
| 0 to 3% | 43 | 55.8 | 63.8 | -8.0 | 1.6 | -4.91 | -11.4 |
| 3 to 6% | 46 | 65.2 | 68.5 | -3.3 | 4.3 | 0.38 | 0.8 |
| 6 to 9% | 33 | 54.5 | 67.1 | -12.6 | 7.3 | -4.26 | -12.9 |
| 9 to 12% | 11 | 54.5 | 70.8 | -16.3 | 10.3 | -1.09 | -9.9 |
| 12%+ | 32 | 40.6 | 61.1 | -20.4 | 27.0 | 7.08 | 22.1 |

## Implied Probability Bucket Performance

| bucket | rows | hit_rate_pct | avg_implied_probability_pct | avg_model_probability_pct | unit_profit | roi_pct |
| --- | --- | --- | --- | --- | --- | --- |
| <45% | 31 | 29.0 | 30.5 | 56.0 | 1.15 | 3.7 |
| 45-50% | 11 | 27.3 | 48.0 | 48.6 | -4.76 | -43.3 |
| 50-55% | 54 | 37.0 | 52.7 | 39.4 | -15.7 | -29.1 |
| 55-60% | 103 | 56.3 | 57.4 | 45.8 | -1.97 | -1.9 |
| 60-65% | 175 | 62.9 | 62.3 | 49.9 | 1.64 | 0.9 |
| 65-70% | 111 | 67.6 | 66.9 | 55.1 | 1.11 | 1.0 |
| 70%+ | 43 | 69.8 | 71.9 | 61.8 | -1.16 | -2.7 |

## Data Quality Flags

| section | rows | hit_rate_pct | avg_model_probability_pct | calibration_error_pct | unit_profit | roi_pct |
| --- | --- | --- | --- | --- | --- | --- |
| complete_matchup | 450 | 55.3 | 50.3 | 5.0 | -36.7 | -8.2 |
| missing_pitcher_history_and_split | 51 | 74.5 | 57.7 | 16.9 | 14.61 | 28.6 |
| missing_pitcher_split | 21 | 71.4 | 34.5 | 37.0 | 3.32 | 15.8 |
| missing_batter_history | 6 | 50.0 | 57.0 | -7.0 | -0.92 | -15.3 |

## Sportsbook Outcomes

| section | rows | hit_rate_pct | avg_edge_pct | unit_profit | roi_pct |
| --- | --- | --- | --- | --- | --- |
| betmgm | 231 | 61.0 | -13.1 | -4.46 | -1.9 |
| espnbet | 116 | 66.4 | -6.2 | 5.79 | 5.0 |
| draftkings | 77 | 44.2 | 0.1 | -6.69 | -8.7 |
| betonline.ag | 31 | 64.5 | -25.6 | 2.32 | 7.5 |
| fanduel | 24 | 54.2 | -2.2 | -3.35 | -13.9 |
| bovada | 22 | 45.5 | -3.7 | -4.93 | -22.4 |
| betrivers | 21 | 38.1 | -12.5 | -6.28 | -29.9 |

## Daily Out-of-Sample Trend

| section | rows | hit_rate_pct | avg_model_probability_pct | calibration_error_pct | avg_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-04-25 | 31 | 29.0 | 56.8 | -27.8 | 25.9 | 0.86 | 2.8 | 0.2773 | 0.7548 |
| 2026-04-26 | 60 | 53.3 | 52.6 | 0.7 | -9.3 | -7.86 | -13.1 | 0.3063 | 0.816 |
| 2026-04-27 | 62 | 64.5 | 56.9 | 7.7 | -4.8 | 3.29 | 5.3 | 0.2423 | 0.68 |
| 2026-04-28 | 114 | 57.9 | 59.2 | -1.3 | -2.4 | -8.85 | -7.8 | 0.2349 | 0.6616 |
| 2026-04-29 | 114 | 57.9 | 56.5 | 1.4 | -5.0 | -7.98 | -7.0 | 0.2421 | 0.6773 |
| 2026-04-30 | 30 | 66.7 | 65.2 | 1.5 | 3.0 | 2.11 | 7.0 | 0.1928 | 0.5726 |
| 2026-05-01 | 117 | 61.5 | 26.0 | 35.5 | -36.0 | -1.24 | -1.1 | 0.3742 | 1.0474 |

## Logged Bet Performance

| logged_bets | settled_bets | pending_bets | settled_stake_dollars | pending_stake_dollars | settled_profit_loss_dollars | settled_roi_pct |
| --- | --- | --- | --- | --- | --- | --- |
| 38.0 | 35.0 | 3.0 | 425.0 | 42.61 | 65.34 | 15.4 |

## Top Model Coefficients

| feature | coefficient | abs_coefficient |
| --- | --- | --- |
| pitcher_xwoba_allowed_weighted | 0.8164052090789837 | 0.8164052090789837 |
| matchup_batter_recent_vs_pitcher_season_xwoba_times | -0.6670572867712989 | 0.6670572867712989 |
| matchup_batter_season_vs_pitcher_season_xwoba_times | -0.5930509243495053 | 0.5930509243495053 |
| is_top_3_batter | -0.5454957170255929 | 0.5454957170255929 |
| matchup_batter_recent_vs_pitcher_season_xwoba_minus | -0.5300382862975297 | 0.5300382862975297 |
| matchup_batter_recent_vs_pitcher_split_xwoba_times | 0.5153994171696187 | 0.5153994171696187 |
| opp_pitcher_season_xwoba_allowed_before | 0.5021030036260906 | 0.5021030036260906 |
| matchup_batter_season_vs_pitcher_season_xwoba_minus | 0.4947772192733034 | 0.4947772192733034 |
| matchup_batter_recent_vs_pitcher_season_xwoba_plus | -0.4828349358413175 | 0.4828349358413175 |
| matchup_batter_recent_vs_pitcher_split_xwoba_plus | 0.4799332885078958 | 0.4799332885078958 |
| matchup_batter_recent_vs_pitcher_split_xwoba_minus | 0.471604208845109 | 0.471604208845109 |
| pitcher_split_xwoba_allowed_before | -0.4598656864610375 | 0.4598656864610375 |
| batting_order | -0.3876119622169123 | 0.3876119622169123 |
| batter_recent_xwoba_trend_3_vs_10 | -0.3537613846900616 | 0.3537613846900616 |
| batter_season_xwoba_trend_3_vs_10 | 0.3537613846900614 | 0.3537613846900614 |

## Training Report Snapshot

The current training report is copied below for context.

# Batter Hit Model Training Report

Input file: `/Users/jameslyons/projects/mlb-model/reports/batter_hit_feature_table_latest.csv`

## Dataset

- Rows used: 381
- Feature count: 42
- Training rows: 285
- Testing rows: 96
- Training dates: 2026-04-25 to 2026-04-29
- Testing dates: 2026-04-29 to 2026-04-29

## Metrics

| Metric | Baseline | Model | Improvement |
|---|---:|---:|---:|
| Accuracy | 0.5729 | 0.4479 | -0.1250 |
| Brier score | 0.2449 | 0.2723 | -0.0275 |
| Log loss | 0.6829 | 0.7541 | -0.0712 |

## Top 20 Features by Absolute Coefficient

| Feature | Coefficient | Abs coefficient |
|---|---:|---:|
| pitcher_xwoba_allowed_weighted | 0.816405 | 0.816405 |
| matchup_batter_recent_vs_pitcher_season_xwoba_times | -0.667057 | 0.667057 |
| matchup_batter_season_vs_pitcher_season_xwoba_times | -0.593051 | 0.593051 |
| is_top_3_batter | -0.545496 | 0.545496 |
| matchup_batter_recent_vs_pitcher_season_xwoba_minus | -0.530038 | 0.530038 |
| matchup_batter_recent_vs_pitcher_split_xwoba_times | 0.515399 | 0.515399 |
| opp_pitcher_season_xwoba_allowed_before | 0.502103 | 0.502103 |
| matchup_batter_season_vs_pitcher_season_xwoba_minus | 0.494777 | 0.494777 |
| matchup_batter_recent_vs_pitcher_season_xwoba_plus | -0.482835 | 0.482835 |
| matchup_batter_recent_vs_pitcher_split_xwoba_plus | 0.479933 | 0.479933 |
| matchup_batter_recent_vs_pitcher_split_xwoba_minus | 0.471604 | 0.471604 |
| pitcher_split_xwoba_allowed_before | -0.459866 | 0.459866 |
| batting_order | -0.387612 | 0.387612 |
| batter_recent_xwoba_trend_3_vs_10 | -0.353761 | 0.353761 |
| batter_season_xwoba_trend_3_vs_10 | 0.353761 | 0.353761 |
| matchup_batter_season_vs_pitcher_split_xwoba_minus | 0.319034 | 0.319034 |
| matchup_batter_season_vs_pitcher_split_xwoba_times | 0.270823 | 0.270823 |
| pitcher_xwoba_allowed_split_minus_season | -0.244203 | 0.244203 |
| matchup_batter_season_vs_pitcher_split_xwoba_plus | -0.163593 | 0.163593 |
| batter_recent_vs_season_xwoba_gap | 0.139125 | 0.139125 |

## Recommended Next Model Work

1. Expand the training set before making model architecture decisions. The current holdout is too small and too date-concentrated.
2. Recalibrate probabilities with more out-of-sample days, then compare raw vs calibrated reliability curves.
3. Add a candidate gate that penalizes overconfident 65%+ predictions until those buckets stabilize.
4. Start tracking closing-line value so bet quality is not judged only by noisy hit/no-hit results.
5. Compare this model against simple baselines: season hit rate, lineup-slot baseline, and sportsbook implied probability.
