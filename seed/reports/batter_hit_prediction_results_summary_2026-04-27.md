# Batter Hit Prediction Results — 2026-04-27

This report compares the saved over 0.5 hit prediction/odds report to actual batter hit results.

## Overall

- Evaluated odds rows: **345**
- Unmatched rows: **6**
- Unique evaluated batters: **62**

## Summary Metrics

| section | rows | hit_rate_pct | average_model_probability_pct | average_implied_probability_pct | average_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_odds_rows | 345 | 64.1 | 56.5 | 62.5 | -6.1 | 10.03 | 2.9 | 0.2437 | 0.6829 |
| unique_best_price_rows | 62 | 64.5 | 56.9 | 61.7 | -4.8 | 3.29 | 5.3 | 0.2423 | 0.68 |
| unique_edge_3_pct_plus | 17 | 58.8 | 69.2 | 61.7 | 7.5 | -1.06 | -6.2 | 0.2399 | 0.6685 |
| unique_complete_matchup | 46 | 60.9 | 56.0 | 61.6 | -5.5 | 0.06 | 0.1 | 0.254 | 0.7066 |
| edge_bucket_0_to_3_pct | 6 | 83.3 | 61.0 | 59.6 | 1.4 | 2.52 | 42.1 | 0.1996 | 0.5913 |
| edge_bucket_3_to_6_pct | 7 | 57.1 | 67.0 | 62.5 | 4.5 | -0.68 | -9.7 | 0.2502 | 0.6955 |
| edge_bucket_6_to_9_pct | 6 | 66.7 | 68.8 | 61.0 | 7.7 | 0.45 | 7.5 | 0.2012 | 0.5841 |
| edge_bucket_9_pct_plus | 4 | 50.0 | 73.6 | 61.5 | 12.2 | -0.83 | -20.8 | 0.28 | 0.7481 |
| edge_bucket_negative_edge | 39 | 64.1 | 50.8 | 62.0 | -11.2 | 1.82 | 4.7 | 0.25 | 0.6987 |
| probability_bucket_50_to_60_pct | 18 | 72.2 | 56.4 | 61.3 | -4.9 | 3.66 | 20.3 | 0.2251 | 0.6429 |
| probability_bucket_60_to_70_pct | 20 | 65.0 | 65.0 | 63.2 | 1.7 | 0.41 | 2.0 | 0.2443 | 0.6851 |
| probability_bucket_70_to_80_pct | 6 | 66.7 | 73.5 | 67.3 | 6.2 | -0.02 | -0.4 | 0.2163 | 0.6204 |
| probability_bucket_80_pct_plus | 1 | 100.0 | 85.1 | 68.8 | 16.3 | 0.45 | 45.5 | 0.0222 | 0.1613 |
| probability_bucket_under_50_pct | 17 | 52.9 | 40.2 | 57.9 | -17.7 | -1.22 | -7.2 | 0.2805 | 0.7649 |

## Positive Edge Results

- Positive-edge odds rows, edge >= 3%: **75**
- Positive-edge unique batter rows, edge >= 3%: **17**
- Unique positive-edge hit rate: **58.8%**
- Unique positive-edge unit profit: **-1.06 units**
- Unique positive-edge ROI: **-6.2%**

## Top Evaluated Edges

| batter_name | team | opponent | sportsbook | american_odds | model_edge_pct | calibrated_hit_probability_pct | actual_hits | actual_hit | unit_profit | data_quality_flag |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Vaughn Grissom | LAA | CWS | espnbet | -220 | 16.3 | 85.1 | 2.0 | 1.0 | 0.45454545454545453 | missing_pitcher_history_and_split |
| Trevor Story | BOS | TOR | betmgm | -130 | 13.0 | 69.5 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Ceddanne Rafaela | BOS | TOR | betmgm | -140 | 10.0 | 68.3 | 1.0 | 1.0 | 0.7142857142857143 | complete_matchup |
| Jarren Duran | BOS | TOR | espnbet | -165 | 9.4 | 71.7 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Randy Arozarena | SEA | MIN | espnbet | -190 | 8.5 | 74.0 | 2.0 | 1.0 | 0.5263157894736842 | missing_pitcher_history_and_split |
| Taylor Walls | TB | CLE | betmgm | -110 | 8.4 | 60.8 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Josh Bell | MIN | SEA | betmgm | -190 | 8.2 | 73.7 | 1.0 | 1.0 | 0.5263157894736842 | complete_matchup |
| Carlos Narváez | BOS | TOR | bovada | 100 | 7.2 | 57.2 | 1.0 | 1.0 | 1.0 | complete_matchup |
| J.P. Crawford | SEA | MIN | betmgm | -160 | 7.1 | 68.6 | 0.0 | 0.0 | -1.0 | missing_pitcher_history_and_split |
| Junior Caminero | TB | CLE | betmgm | -250 | 6.9 | 78.3 | 1.0 | 1.0 | 0.4 | complete_matchup |
| Cal Raleigh | SEA | MIN | betmgm | -190 | 5.7 | 71.2 | 1.0 | 1.0 | 0.5263157894736842 | missing_pitcher_history_and_split |
| Brooks Lee | MIN | SEA | espnbet | -180 | 5.6 | 69.9 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Matt Wallner | MIN | SEA | draftkings | -118 | 5.6 | 59.7 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Kody Clemens | MIN | SEA | betmgm | -150 | 4.3 | 64.3 | 2.0 | 1.0 | 0.6666666666666666 | complete_matchup |
| Brandon Lowe | PIT | STL | betmgm | -190 | 3.9 | 69.4 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Trevor Larnach | MIN | SEA | espnbet | -180 | 3.5 | 67.8 | 2.0 | 1.0 | 0.5555555555555556 | complete_matchup |
| Nolan Schanuel | LAA | CWS | betmgm | -175 | 3.1 | 66.7 | 2.0 | 1.0 | 0.5714285714285714 | missing_pitcher_history_and_split |
| Willson Contreras | BOS | TOR | fanduel | -135 | 2.5 | 59.9 | 1.0 | 1.0 | 0.7407407407407407 | complete_matchup |
| Caleb Durbin | BOS | TOR | betmgm | -125 | 2.2 | 57.8 | 1.0 | 1.0 | 0.8 | complete_matchup |
| Roman Anthony | BOS | TOR | betmgm | -140 | 1.7 | 60.0 | 1.0 | 1.0 | 0.7142857142857143 | complete_matchup |

## Unmatched Rows

These prediction/odds rows did not find a matching batter result row. Check names, teams, or whether the player appeared in the game.

| batter_name | team | opponent | sportsbook | american_odds | model_edge_pct | data_quality_flag |
| --- | --- | --- | --- | --- | --- | --- |
| Oneil Cruz | PIT | STL | espnbet | -190 | -1.2 | complete_matchup |
| Oneil Cruz | PIT | STL | bovada | -204 | -2.8 | complete_matchup |
| Oneil Cruz | PIT | STL | caesars | -205 | -2.9 | complete_matchup |
| Oneil Cruz | PIT | STL | draftkings | -209 | -3.3 | complete_matchup |
| Oneil Cruz | PIT | STL | fanduel | -210 | -3.4 | complete_matchup |
| Oneil Cruz | PIT | STL | betmgm | -210 | -3.4 | complete_matchup |
