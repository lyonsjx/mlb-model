# Batter Hit Prediction Results — 2026-04-26

This report compares the saved over 0.5 hit prediction/odds report to actual batter hit results.

## Overall

- Evaluated odds rows: **292**
- Unmatched rows: **0**
- Unique evaluated batters: **60**

## Summary Metrics

| section | rows | hit_rate_pct | average_model_probability_pct | average_implied_probability_pct | average_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_odds_rows | 292 | 56.2 | 50.2 | 63.2 | -13.0 | -31.87 | -10.9 | 0.2959 | 0.7929 |
| unique_best_price_rows | 60 | 53.3 | 52.6 | 61.9 | -9.3 | -7.86 | -13.1 | 0.3063 | 0.816 |
| unique_edge_3_pct_plus | 9 | 22.2 | 69.2 | 62.8 | 6.4 | -5.73 | -63.7 | 0.4028 | 1.0269 |
| unique_complete_matchup | 53 | 50.9 | 55.8 | 62.1 | -6.3 | -8.98 | -16.9 | 0.2987 | 0.7991 |
| edge_bucket_0_to_3_pct | 4 | 50.0 | 63.7 | 61.6 | 2.1 | -0.31 | -7.9 | 0.3497 | 0.9139 |
| edge_bucket_3_to_6_pct | 3 | 0.0 | 74.4 | 70.4 | 4.0 | -3.0 | -100.0 | 0.5541 | 1.367 |
| edge_bucket_6_to_9_pct | 5 | 40.0 | 67.7 | 60.9 | 6.7 | -1.73 | -34.7 | 0.3181 | 0.8399 |
| edge_bucket_9_pct_plus | 1 | 0.0 | 61.0 | 49.3 | 11.7 | -1.0 | -100.0 | 0.3721 | 0.9416 |
| edge_bucket_negative_edge | 47 | 59.6 | 48.5 | 61.8 | -13.3 | -1.81 | -3.9 | 0.2842 | 0.7673 |
| probability_bucket_50_to_60_pct | 15 | 66.7 | 54.2 | 61.4 | -7.2 | 1.64 | 11.0 | 0.2534 | 0.7002 |
| probability_bucket_60_to_70_pct | 18 | 44.4 | 63.1 | 63.2 | -0.1 | -5.34 | -29.6 | 0.2799 | 0.7549 |
| probability_bucket_70_to_80_pct | 6 | 16.7 | 73.9 | 70.4 | 3.5 | -4.64 | -77.3 | 0.4715 | 1.1846 |
| probability_bucket_under_50_pct | 21 | 61.9 | 36.4 | 58.8 | -22.4 | 0.47 | 2.2 | 0.3196 | 0.8459 |

## Positive Edge Results

- Positive-edge odds rows, edge >= 3%: **27**
- Positive-edge unique batter rows, edge >= 3%: **9**
- Unique positive-edge hit rate: **22.2%**
- Unique positive-edge unit profit: **-5.73 units**
- Unique positive-edge ROI: **-63.7%**

## Top Evaluated Edges

| batter_name | team | opponent | sportsbook | american_odds | model_edge_pct | calibrated_hit_probability_pct | actual_hits | actual_hit | unit_profit | data_quality_flag |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Brenton Doyle | COL | NYM | draftkings | 103 | 11.7 | 61.0 | 0 | 0 | -1.0 | complete_matchup |
| Ezequiel Tovar | COL | NYM | fanduel | -120 | 7.4 | 61.9 | 0 | 0 | -1.0 | complete_matchup |
| Heliot Ramos | SF | MIA | betmgm | -190 | 6.7 | 72.2 | 0 | 0 | -1.0 | complete_matchup |
| Marcus Semien | NYM | COL | fanduel | -165 | 6.7 | 69.0 | 0 | 0 | -1.0 | complete_matchup |
| Kyle Tucker | LAD | CHC | bovada | -156 | 6.6 | 67.5 | 1 | 1 | 0.6410256410256411 | complete_matchup |
| Rafael Devers | SF | MIA | betmgm | -160 | 6.2 | 67.7 | 1 | 1 | 0.625 | complete_matchup |
| Otto Lopez | MIA | SF | betmgm | -235 | 4.6 | 74.7 | 0 | 0 | -1.0 | complete_matchup |
| Luis Arraez | SF | MIA | draftkings | -277 | 3.7 | 77.2 | 0 | 0 | -1.0 | complete_matchup |
| Juan Soto | NYM | COL | fanduel | -210 | 3.6 | 71.3 | 0 | 0 | -1.0 | complete_matchup |
| Xavier Edwards | MIA | SF | draftkings | -265 | 2.9 | 75.5 | 0 | 0 | -1.0 | complete_matchup |
| Josh Lowe | LAA | KC | draftkings | -148 | 2.4 | 62.1 | 3 | 1 | 0.6756756756756757 | complete_matchup |
| Ian Happ | CHC | LAD | espnbet | -180 | 2.2 | 66.5 | 0 | 0 | -1.0 | complete_matchup |
| Graham Pauley | MIA | SF | draftkings | 101 | 0.9 | 50.7 | 1 | 1 | 1.01 | complete_matchup |
| Jung Hoo Lee | SF | MIA | betmgm | -275 | -0.7 | 72.6 | 4 | 1 | 0.36363636363636365 | complete_matchup |
| Mickey Moniak | COL | NYM | draftkings | -156 | -0.8 | 60.1 | 1 | 1 | 0.6410256410256411 | complete_matchup |
| Nolan Schanuel | LAA | KC | espnbet | -200 | -1.4 | 65.3 | 1 | 1 | 0.5 | complete_matchup |
| Mark Vientos | NYM | COL | fanduel | -165 | -1.6 | 60.7 | 1 | 1 | 0.6060606060606061 | complete_matchup |
| Connor Norby | MIA | SF | betmgm | -160 | -1.7 | 59.8 | 0 | 0 | -1.0 | complete_matchup |
| Jakob Marsee | MIA | SF | espnbet | -180 | -3.1 | 61.2 | 0 | 0 | -1.0 | complete_matchup |
| Matt Chapman | SF | MIA | espnbet | -190 | -3.2 | 62.3 | 0 | 0 | -1.0 | complete_matchup |
