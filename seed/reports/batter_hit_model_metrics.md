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