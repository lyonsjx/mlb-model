# Batter Hit Calibration Report

This report checks whether the model's predicted hit probabilities line up with actual hit rates.

## Files Scanned

- Evaluation files found: **7**
- Evaluated odds rows loaded: **2386**
- Unique best-price rows: **528**
- Output CSV: `/Users/jameslyons/projects/mlb-model/reports/batter_hit_calibration_history.csv`

## How to Read This

- `actual_hit_rate_pct` is what happened.
- `avg_model_probability_pct` is what the model predicted on average.
- `calibration_error_pct = actual - predicted`. Positive means the model was underconfident. Negative means it was overconfident.
- Brier score and log loss are lower when probability estimates are better.

## Overall Summary

| section | rows | actual_hit_rate_pct | avg_model_probability_pct | calibration_error_pct | avg_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_odds_rows | 2386 | 57.9 | 50.6 | 7.3 | -11.7 | -184.3 | -7.7 | 0.2729 | 0.7593 |
| unique_best_price_rows | 528 | 57.8 | 50.4 | 7.3 | -9.5 | -19.68 | -3.7 | 0.2764 | 0.7706 |
| unique_edge_3_pct_plus | 122 | 54.9 | 66.4 | -11.5 | 11.6 | 2.1 | 1.7 | 0.2427 | 0.6793 |
| unique_complete_matchup | 450 | 55.3 | 50.3 | 5.0 | -9.5 | -36.7 | -8.2 | 0.2792 | 0.7793 |

## Calibration by Model Probability Bucket

| probability_bucket | rows | actual_hit_rate_pct | avg_model_probability_pct | calibration_error_pct | avg_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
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

## Daily Calibration History

| evaluation_date | rows | actual_hit_rate_pct | avg_model_probability_pct | calibration_error_pct | avg_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-04-25 | 31 | 29.0 | 56.8 | -27.8 | 25.9 | 0.86 | 2.8 | 0.2773 | 0.7548 |
| 2026-04-26 | 60 | 53.3 | 52.6 | 0.7 | -9.3 | -7.86 | -13.1 | 0.3063 | 0.816 |
| 2026-04-27 | 62 | 64.5 | 56.9 | 7.7 | -4.8 | 3.29 | 5.3 | 0.2423 | 0.68 |
| 2026-04-28 | 114 | 57.9 | 59.2 | -1.3 | -2.4 | -8.85 | -7.8 | 0.2349 | 0.6616 |
| 2026-04-29 | 114 | 57.9 | 56.5 | 1.4 | -5.0 | -7.98 | -7.0 | 0.2421 | 0.6773 |
| 2026-04-30 | 30 | 66.7 | 65.2 | 1.5 | 3.0 | 2.11 | 7.0 | 0.1928 | 0.5726 |
| 2026-05-01 | 117 | 61.5 | 26.0 | 35.5 | -36.0 | -1.24 | -1.1 | 0.3742 | 1.0474 |
