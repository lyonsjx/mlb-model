# Batter Hit Prediction Results — 2026-04-28

This report compares the saved over 0.5 hit prediction/odds report to actual batter hit results.

## Overall

- Evaluated odds rows: **643**
- Unmatched rows: **0**
- Unique evaluated batters: **114**

## Summary Metrics

| section | rows | hit_rate_pct | average_model_probability_pct | average_implied_probability_pct | average_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_odds_rows | 643 | 56.5 | 58.6 | 63.0 | -4.4 | -77.32 | -12.0 | 0.2383 | 0.6684 |
| unique_best_price_rows | 114 | 57.9 | 59.2 | 61.6 | -2.4 | -8.85 | -7.8 | 0.2349 | 0.6616 |
| unique_edge_3_pct_plus | 28 | 60.7 | 69.4 | 62.1 | 7.3 | -1.3 | -4.7 | 0.2267 | 0.6432 |
| unique_complete_matchup | 113 | 57.5 | 59.2 | 61.6 | -2.4 | -9.54 | -8.4 | 0.2353 | 0.6625 |
| edge_bucket_0_to_3_pct | 17 | 58.8 | 67.1 | 65.5 | 1.6 | -2.14 | -12.6 | 0.2289 | 0.6488 |
| edge_bucket_3_to_6_pct | 11 | 72.7 | 67.1 | 62.4 | 4.6 | 1.57 | 14.3 | 0.1817 | 0.5507 |
| edge_bucket_6_to_9_pct | 10 | 50.0 | 70.1 | 62.8 | 7.3 | -2.47 | -24.7 | 0.2567 | 0.7053 |
| edge_bucket_9_pct_plus | 7 | 57.1 | 71.9 | 60.5 | 11.4 | -0.41 | -5.8 | 0.2545 | 0.7 |
| edge_bucket_negative_edge | 69 | 56.5 | 53.1 | 60.5 | -7.4 | -5.41 | -7.8 | 0.2397 | 0.6721 |
| probability_bucket_50_to_60_pct | 42 | 54.8 | 55.6 | 59.9 | -4.4 | -4.15 | -9.9 | 0.2432 | 0.6793 |
| probability_bucket_60_to_70_pct | 29 | 48.3 | 64.8 | 63.2 | 1.7 | -7.36 | -25.4 | 0.2804 | 0.7578 |
| probability_bucket_70_to_80_pct | 22 | 81.8 | 73.0 | 67.4 | 5.6 | 4.85 | 22.1 | 0.162 | 0.5092 |
| probability_bucket_80_pct_plus | 1 | 100.0 | 81.8 | 70.1 | 11.7 | 0.43 | 42.6 | 0.0331 | 0.2009 |
| probability_bucket_under_50_pct | 20 | 50.0 | 42.4 | 56.2 | -13.9 | -2.61 | -13.1 | 0.2416 | 0.6753 |

## Positive Edge Results

- Positive-edge odds rows, edge >= 3%: **122**
- Positive-edge unique batter rows, edge >= 3%: **28**
- Unique positive-edge hit rate: **60.7%**
- Unique positive-edge unit profit: **-1.30 units**
- Unique positive-edge ROI: **-4.7%**

## Top Evaluated Edges

| batter_name | team | opponent | sportsbook | american_odds | model_edge_pct | calibrated_hit_probability_pct | actual_hits | actual_hit | unit_profit | data_quality_flag |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Trevor Story | BOS | TOR | betmgm | -150 | 13.8 | 73.8 | 1 | 1 | 0.6666666666666666 | complete_matchup |
| Heliot Ramos | SF | PHI | betmgm | -155 | 13.3 | 74.1 | 1 | 1 | 0.6451612903225806 | complete_matchup |
| Willy Adames | SF | PHI | betmgm | -125 | 12.4 | 68.0 | 0 | 0 | -1.0 | complete_matchup |
| Elly De La Cruz | CIN | COL | betmgm | -235 | 11.7 | 81.8 | 3 | 1 | 0.425531914893617 | complete_matchup |
| Jarren Duran | BOS | TOR | betmgm | -175 | 10.1 | 73.7 | 0 | 0 | -1.0 | complete_matchup |
| Mike Yastrzemski | ATL | DET | draftkings | -117 | 9.5 | 63.4 | 2 | 1 | 0.8547008547008547 | complete_matchup |
| Kyle Schwarber | PHI | SF | bovada | -149 | 9.0 | 68.8 | 0 | 0 | -1.0 | complete_matchup |
| Caleb Durbin | BOS | TOR | betmgm | -115 | 8.8 | 62.3 | 0 | 0 | -1.0 | complete_matchup |
| Alec Bohm | PHI | SF | espnbet | -190 | 8.5 | 74.0 | 2 | 1 | 0.5263157894736842 | complete_matchup |
| Michael Harris II | ATL | DET | betmgm | -235 | 7.7 | 77.8 | 1 | 1 | 0.425531914893617 | complete_matchup |
| Carlos Narváez | BOS | TOR | betmgm | -120 | 7.6 | 62.1 | 0 | 0 | -1.0 | complete_matchup |
| Yainer Diaz | HOU | BAL | espnbet | -200 | 7.3 | 74.0 | 2 | 1 | 0.5 | complete_matchup |
| Ke'Bryan Hayes | CIN | COL | fanduel | -180 | 7.1 | 71.4 | 1 | 1 | 0.5555555555555556 | complete_matchup |
| Marcus Semien | NYM | WSH | espnbet | -165 | 6.9 | 69.2 | 0 | 0 | -1.0 | complete_matchup |
| Junior Caminero | TB | CLE | betmgm | -225 | 6.7 | 75.9 | 0 | 0 | -1.0 | complete_matchup |
| Pete Alonso | BAL | HOU | espnbet | -190 | 6.0 | 71.5 | 1 | 1 | 0.5263157894736842 | complete_matchup |
| Rafael Devers | SF | PHI | betmgm | -130 | 6.0 | 62.5 | 0 | 0 | -1.0 | complete_matchup |
| José Ramírez | CLE | TB | bovada | -217 | 5.6 | 74.1 | 0 | 0 | -1.0 | complete_matchup |
| Yandy Díaz | TB | CLE | espnbet | -220 | 5.5 | 74.3 | 1 | 1 | 0.45454545454545453 | complete_matchup |
| Steven Kwan | CLE | TB | draftkings | -217 | 5.5 | 74.0 | 1 | 1 | 0.4608294930875576 | complete_matchup |
