# Batter Hit Prediction Results — 2026-04-29

This report compares the saved over 0.5 hit prediction/odds report to actual batter hit results.

## Overall

- Evaluated odds rows: **532**
- Unmatched rows: **0**
- Unique evaluated batters: **114**

## Summary Metrics

| section | rows | hit_rate_pct | average_model_probability_pct | average_implied_probability_pct | average_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_odds_rows | 532 | 57.3 | 56.1 | 63.1 | -7.0 | -54.26 | -10.2 | 0.2414 | 0.6758 |
| unique_best_price_rows | 114 | 57.9 | 56.5 | 61.5 | -5.0 | -7.98 | -7.0 | 0.2421 | 0.6773 |
| unique_edge_3_pct_plus | 21 | 76.2 | 69.9 | 64.6 | 5.2 | 3.79 | 18.0 | 0.1856 | 0.5592 |
| unique_complete_matchup | 83 | 53.0 | 57.0 | 61.2 | -4.2 | -12.3 | -14.8 | 0.2454 | 0.6845 |
| edge_bucket_0_to_3_pct | 9 | 44.4 | 62.8 | 61.4 | 1.4 | -2.5 | -27.8 | 0.2793 | 0.7558 |
| edge_bucket_3_to_6_pct | 15 | 80.0 | 68.9 | 64.8 | 4.1 | 3.48 | 23.2 | 0.1622 | 0.5064 |
| edge_bucket_6_to_9_pct | 4 | 75.0 | 70.9 | 64.2 | 6.8 | 0.74 | 18.6 | 0.2056 | 0.6069 |
| edge_bucket_9_pct_plus | 2 | 50.0 | 75.2 | 64.6 | 10.6 | -0.43 | -21.4 | 0.3208 | 0.8593 |
| edge_bucket_negative_edge | 84 | 54.8 | 52.5 | 60.7 | -8.2 | -9.27 | -11.0 | 0.2522 | 0.6985 |
| probability_bucket_50_to_60_pct | 43 | 60.5 | 55.4 | 60.2 | -4.7 | 0.12 | 0.3 | 0.2354 | 0.6636 |
| probability_bucket_60_to_70_pct | 24 | 58.3 | 65.1 | 65.6 | -0.5 | -2.47 | -10.3 | 0.2489 | 0.6918 |
| probability_bucket_70_to_80_pct | 15 | 73.3 | 72.8 | 67.5 | 5.3 | 1.42 | 9.4 | 0.2005 | 0.5922 |
| probability_bucket_under_50_pct | 32 | 46.9 | 43.9 | 57.5 | -13.5 | -7.04 | -22.0 | 0.2655 | 0.7248 |

## Positive Edge Results

- Positive-edge odds rows, edge >= 3%: **56**
- Positive-edge unique batter rows, edge >= 3%: **21**
- Unique positive-edge hit rate: **76.2%**
- Unique positive-edge unit profit: **3.79 units**
- Unique positive-edge ROI: **18.0%**

## Top Evaluated Edges

| batter_name | team | opponent | sportsbook | american_odds | model_edge_pct | calibrated_hit_probability_pct | actual_hits | actual_hit | unit_profit | data_quality_flag |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Otto Lopez | MIA | LAD | betmgm | -175 | 10.8 | 74.4 | 1 | 1 | 0.5714285714285714 | complete_matchup |
| Manny Machado | SD | CHC | espnbet | -190 | 10.4 | 75.9 | 0 | 0 | -1.0 | complete_matchup |
| Josh Naylor | SEA | MIN | espnbet | -200 | 7.4 | 74.1 | 0 | 0 | -1.0 | complete_matchup |
| Nick Castellanos | SD | CHC | betmgm | -155 | 6.9 | 67.7 | 1 | 1 | 0.6451612903225806 | complete_matchup |
| Pete Crow-Armstrong | CHC | SD | betmgm | -175 | 6.4 | 70.0 | 1 | 1 | 0.5714285714285714 | missing_pitcher_history_and_split |
| Xavier Edwards | MIA | LAD | espnbet | -190 | 6.4 | 71.9 | 1 | 1 | 0.5263157894736842 | complete_matchup |
| Junior Caminero | TB | CLE | espnbet | -200 | 5.7 | 72.4 | 1 | 1 | 0.5 | complete_matchup |
| Brandon Nimmo | TEX | NYY | espnbet | -220 | 5.0 | 73.8 | 1 | 1 | 0.45454545454545453 | missing_pitcher_history_and_split |
| José Ramírez | CLE | TB | espnbet | -190 | 4.7 | 70.2 | 1 | 1 | 0.5263157894736842 | complete_matchup |
| Kyle Tucker | LAD | MIA | betmgm | -190 | 4.6 | 70.1 | 1 | 1 | 0.5263157894736842 | complete_matchup |
| Julio Rodríguez | SEA | MIN | fanduel | -240 | 4.6 | 75.2 | 1 | 1 | 0.4166666666666667 | complete_matchup |
| Steven Kwan | CLE | TB | espnbet | -190 | 4.4 | 69.9 | 1 | 1 | 0.5263157894736842 | complete_matchup |
| J.P. Crawford | SEA | MIN | draftkings | -171 | 4.4 | 67.5 | 2 | 1 | 0.5847953216374269 | complete_matchup |
| Fernando Tatis Jr. | SD | CHC | betmgm | -275 | 4.4 | 77.7 | 1 | 1 | 0.36363636363636365 | complete_matchup |
| Randy Arozarena | SEA | MIN | betmgm | -165 | 4.1 | 66.4 | 0 | 0 | -1.0 | complete_matchup |
| Yandy Díaz | TB | CLE | betmgm | -200 | 3.9 | 70.6 | 2 | 1 | 0.5 | complete_matchup |
| Connor Norby | MIA | LAD | betmgm | -120 | 3.4 | 57.9 | 0 | 0 | -1.0 | complete_matchup |
| Joc Pederson | TEX | NYY | bovada | -103 | 3.2 | 53.9 | 1 | 1 | 0.970873786407767 | missing_pitcher_history_and_split |
| Brooks Lee | MIN | SEA | betmgm | -155 | 3.2 | 64.0 | 2 | 1 | 0.6451612903225806 | complete_matchup |
| Jackson Merrill | SD | CHC | espnbet | -220 | 3.1 | 71.9 | 0 | 0 | -1.0 | complete_matchup |
