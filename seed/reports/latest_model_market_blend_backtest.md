# Model vs Market Blend Backtest

This report compares saved batter-hit model predictions, sportsbook implied probability, and simple model/market blends on settled prediction rows.

## Executive Read

- Best probability Brier score is **rolling_test_sportsbook_implied** at **0.2356**.
- Best historical ROI row is **blend_25_model_75_market** at edge >= **9%**, with **5** bets and **52.0%** ROI.
- Treat ROI rows as directional until the settled sample is much larger.

## Data Scanned

- Evaluated odds rows: **2386**
- Evaluation dates: **7**
- Date span: **2026-04-25 to 2026-05-01**
- Output CSV: `reports/model_market_blend_backtest.csv`

## Probability Accuracy

| model | rows | hit_rate_pct | avg_probability_pct | calibration_error_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- |
| rolling_test_sportsbook_implied | 1694 | 57.9 | 63.2 | -5.3 | 0.2356 | 0.6635 |
| sportsbook_implied | 2386 | 57.9 | 62.4 | -4.5 | 0.2365 | 0.6657 |
| fixed_blend_model_weight_0.00 | 2386 | 57.9 | 62.4 | -4.5 | 0.2365 | 0.6657 |
| rolling_test_best_prior_blend | 1694 | 57.9 | 60.7 | -2.8 | 0.2367 | 0.6658 |
| fixed_blend_model_weight_0.25 | 2386 | 57.9 | 59.4 | -1.5 | 0.2371 | 0.667 |
| fixed_blend_model_weight_0.50 | 2386 | 57.9 | 56.5 | 1.4 | 0.2434 | 0.6798 |
| fixed_blend_model_weight_0.75 | 2386 | 57.9 | 53.6 | 4.4 | 0.2554 | 0.7064 |
| saved_model_prediction | 2386 | 57.9 | 50.6 | 7.3 | 0.2729 | 0.7593 |
| fixed_blend_model_weight_1.00 | 2386 | 57.9 | 50.6 | 7.3 | 0.2729 | 0.7593 |
| rolling_test_saved_model_prediction | 1694 | 57.9 | 49.3 | 8.6 | 0.2746 | 0.7688 |

## Rolling Prior-Date Blend

| test_date | train_dates | rows | chosen_model_weight | model_brier | market_brier | rolling_blend_brier | model_log_loss | market_log_loss | rolling_blend_log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-04-28 | 3 | 643 | 0.0 | 0.2383 | 0.236 | 0.236 | 0.6684 | 0.6642 | 0.6642 |
| 2026-04-29 | 4 | 532 | 0.0 | 0.2414 | 0.2384 | 0.2384 | 0.6758 | 0.6699 | 0.6699 |
| 2026-04-30 | 5 | 68 | 0.0 | 0.2228 | 0.2378 | 0.2378 | 0.6346 | 0.6656 | 0.6656 |
| 2026-05-01 | 6 | 451 | 0.25 | 0.3732 | 0.2316 | 0.2355 | 1.0419 | 0.6546 | 0.6634 |

## Betting Thresholds

| strategy | edge_threshold_pct | rows | hit_rate_pct | avg_probability_pct | avg_implied_probability_pct | avg_edge_pct | unit_profit | roi_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blend_25_model_75_market | 9 | 5 | 40.0 | 38.0 | 27.3 | 10.7 | 2.6 | 52.0 |
| blend_25_model_75_market | 6 | 21 | 38.1 | 36.8 | 28.6 | 8.1 | 7.46 | 35.5 |
| blend_50_model_50_market | 12 | 21 | 38.1 | 44.9 | 28.6 | 16.2 | 7.46 | 35.5 |
| saved_model_prediction | 12 | 32 | 40.6 | 61.1 | 34.1 | 27.0 | 7.08 | 22.1 |
| blend_25_model_75_market | 3 | 32 | 40.6 | 40.8 | 34.1 | 6.7 | 7.08 | 22.1 |
| blend_50_model_50_market | 6 | 32 | 40.6 | 47.6 | 34.1 | 13.5 | 7.08 | 22.1 |
| blend_75_model_25_market | 9 | 32 | 40.6 | 54.3 | 34.1 | 20.2 | 7.08 | 22.1 |
| blend_75_model_25_market | 12 | 27 | 37.0 | 52.8 | 30.6 | 22.2 | 5.36 | 19.9 |
| blend_50_model_50_market | 9 | 26 | 34.6 | 44.2 | 29.2 | 15.0 | 4.91 | 18.9 |
| saved_model_prediction | 9 | 42 | 45.2 | 63.4 | 40.4 | 23.0 | 6.99 | 16.6 |
| blend_75_model_25_market | 6 | 50 | 46.0 | 58.7 | 43.2 | 15.5 | 5.31 | 10.6 |
| blend_75_model_25_market | 3 | 105 | 56.2 | 63.3 | 53.6 | 9.7 | 6.23 | 5.9 |
| saved_model_prediction | 3 | 121 | 55.4 | 66.4 | 54.7 | 11.7 | 3.1 | 2.6 |
| blend_50_model_50_market | 3 | 76 | 48.7 | 57.1 | 49.1 | 8.0 | 1.73 | 2.3 |
| saved_model_prediction | 6 | 75 | 48.0 | 65.0 | 48.9 | 16.1 | 1.2 | 1.6 |
| saved_model_prediction | 0 | 165 | 55.2 | 65.7 | 56.7 | 9.0 | -2.8 | -1.7 |
| blend_25_model_75_market | 0 | 165 | 55.2 | 59.0 | 56.7 | 2.2 | -2.8 | -1.7 |
| blend_50_model_50_market | 0 | 165 | 55.2 | 61.2 | 56.7 | 4.5 | -2.8 | -1.7 |
| blend_75_model_25_market | 0 | 165 | 55.2 | 63.5 | 56.7 | 6.7 | -2.8 | -1.7 |
| rolling_best_prior_blend | 0 | 259 | 58.7 | 63.2 | 63.2 | 0.0 | -21.66 | -8.4 |

## Next Actions

1. Keep collecting settled outcomes so rolling blend weights stabilize.
2. If model/market blends beat the pure model, use the blend probability for edge ranking.
3. If high-edge ROI remains weak, raise the recommendation threshold or add segment-specific shrinkage.
