# Batter Hit Prediction Results — 2026-04-30

This report compares the saved over 0.5 hit prediction/odds report to actual batter hit results.

## Overall

- Evaluated odds rows: **68**
- Unmatched rows: **0**
- Unique evaluated batters: **30**

## Summary Metrics

| section | rows | hit_rate_pct | average_model_probability_pct | average_implied_probability_pct | average_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_odds_rows | 68 | 54.4 | 63.0 | 63.3 | -0.4 | -10.68 | -15.7 | 0.2228 | 0.6346 |
| unique_best_price_rows | 30 | 66.7 | 65.2 | 62.2 | 3.0 | 2.11 | 7.0 | 0.1928 | 0.5726 |
| unique_edge_3_pct_plus | 17 | 76.5 | 68.2 | 61.5 | 6.7 | 4.55 | 26.8 | 0.1807 | 0.5477 |
| unique_complete_matchup | 28 | 71.4 | 65.7 | 62.5 | 3.1 | 4.11 | 14.7 | 0.1817 | 0.5498 |
| edge_bucket_0_to_3_pct | 5 | 60.0 | 64.4 | 63.0 | 1.5 | -0.48 | -9.5 | 0.202 | 0.5891 |
| edge_bucket_3_to_6_pct | 9 | 66.7 | 69.1 | 64.7 | 4.4 | 0.01 | 0.1 | 0.196 | 0.5761 |
| edge_bucket_6_to_9_pct | 5 | 80.0 | 67.8 | 60.5 | 7.3 | 1.74 | 34.9 | 0.1916 | 0.5765 |
| edge_bucket_9_pct_plus | 3 | 100.0 | 66.3 | 53.5 | 12.8 | 2.8 | 93.2 | 0.1167 | 0.4146 |
| edge_bucket_negative_edge | 8 | 50.0 | 59.4 | 63.3 | -3.9 | -1.97 | -24.6 | 0.2128 | 0.615 |
| probability_bucket_50_to_60_pct | 7 | 28.6 | 57.8 | 57.2 | 0.6 | -2.92 | -41.8 | 0.2843 | 0.7623 |
| probability_bucket_60_to_70_pct | 13 | 84.6 | 65.2 | 61.5 | 3.7 | 4.73 | 36.4 | 0.1559 | 0.4978 |
| probability_bucket_70_to_80_pct | 9 | 77.8 | 72.8 | 67.7 | 5.2 | 1.3 | 14.4 | 0.1705 | 0.5233 |
| probability_bucket_under_50_pct | 1 | 0.0 | 48.3 | 57.1 | -8.8 | -1.0 | -100.0 | 0.2333 | 0.6597 |

## Positive Edge Results

- Positive-edge odds rows, edge >= 3%: **17**
- Positive-edge unique batter rows, edge >= 3%: **17**
- Unique positive-edge hit rate: **76.5%**
- Unique positive-edge unit profit: **4.55 units**
- Unique positive-edge ROI: **26.8%**

## Top Evaluated Edges

| batter_name | team | opponent | sportsbook | american_odds | model_edge_pct | calibrated_hit_probability_pct | actual_hits | actual_hit | unit_profit | data_quality_flag |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Jeremiah Jackson | BAL | HOU | BetOnline.ag | 145 | 18.2 | 59.0 | 2 | 1 | 1.45 | complete_matchup |
| Heliot Ramos | SF | PHI | betmgm | -165 | 10.2 | 72.5 | 1 | 1 | 0.6060606060606061 | complete_matchup |
| Willy Adames | SF | PHI | betmgm | -135 | 10.0 | 67.4 | 1 | 1 | 0.7407407407407407 | complete_matchup |
| Rafael Devers | SF | PHI | betmgm | -135 | 8.3 | 65.7 | 1 | 1 | 0.7407407407407407 | complete_matchup |
| Kyle Schwarber | PHI | SF | betmgm | -150 | 7.7 | 67.7 | 4 | 1 | 0.6666666666666666 | complete_matchup |
| Adolis García | PHI | SF | draftkings | -161 | 7.2 | 68.9 | 1 | 1 | 0.6211180124223602 | complete_matchup |
| Marcus Semien | NYM | WSH | betmgm | -185 | 6.9 | 71.8 | 0 | 0 | -1.0 | complete_matchup |
| CJ Abrams | WSH | NYM | espnbet | -140 | 6.5 | 64.8 | 2 | 1 | 0.7142857142857143 | complete_matchup |
| Trea Turner | PHI | SF | espnbet | -250 | 5.8 | 77.2 | 2 | 1 | 0.4 | complete_matchup |
| TJ Friedl | CIN | COL | betmgm | -190 | 4.9 | 70.4 | 1 | 1 | 0.5263157894736842 | complete_matchup |
| Nick Gonzales | PIT | STL | espnbet | -200 | 4.8 | 71.5 | 0 | 0 | -1.0 | complete_matchup |
| Juan Soto | NYM | WSH | espnbet | -240 | 4.4 | 75.0 | 2 | 1 | 0.4166666666666667 | complete_matchup |
| Yainer Diaz | HOU | BAL | espnbet | -200 | 4.3 | 71.0 | 1 | 1 | 0.5 | complete_matchup |
| Brandon Lowe | PIT | STL | espnbet | -200 | 4.3 | 71.0 | 2 | 1 | 0.5 | complete_matchup |
| Royce Lewis | MIN | TOR | BetMGM | -130 | 3.8 | 60.3 | 0 | 0 | -1.0 | complete_matchup |
| Brooks Lee | MIN | TOR | BetRivers | -139 | 3.7 | 61.9 | 0 | 0 | -1.0 | complete_matchup |
| Spencer Torkelson | DET | ATL | fanduel | -150 | 3.2 | 63.2 | 2 | 1 | 0.6666666666666666 | complete_matchup |
| Ryan Jeffers | MIN | TOR | BetMGM | -160 | 2.5 | 64.0 | 1 | 1 | 0.625 | complete_matchup |
| Kazuma Okamoto | TOR | MIN | BetMGM | -135 | 1.9 | 59.3 | 0 | 0 | -1.0 | missing_batter_history |
| Yohendrick Pinango | TOR | MIN | BetMGM | -135 | 1.3 | 58.7 | 0 | 0 | -1.0 | missing_batter_history |
