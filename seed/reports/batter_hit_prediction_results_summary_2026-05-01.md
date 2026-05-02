# Batter Hit Prediction Results — 2026-05-01

This report compares the saved over 0.5 hit prediction/odds report to actual batter hit results.

## Overall

- Evaluated odds rows: **451**
- Unmatched rows: **0**
- Unique evaluated batters: **117**

## Summary Metrics

| section | rows | hit_rate_pct | average_model_probability_pct | average_implied_probability_pct | average_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_odds_rows | 451 | 61.2 | 26.0 | 63.6 | -37.6 | -18.11 | -4.0 | 0.3732 | 1.0419 |
| unique_best_price_rows | 117 | 61.5 | 26.0 | 62.0 | -36.0 | -1.24 | -1.1 | 0.3742 | 1.0474 |
| unique_edge_3_pct_plus | 1 | 0.0 | 67.8 | 64.8 | 3.0 | -1.0 | -100.0 | 0.4597 | 1.1332 |
| unique_complete_matchup | 100 | 59.0 | 23.4 | 61.6 | -38.2 | -4.9 | -4.9 | 0.387 | 1.0875 |
| edge_bucket_3_to_6_pct | 1 | 0.0 | 67.8 | 64.8 | 3.0 | -1.0 | -100.0 | 0.4597 | 1.1332 |
| edge_bucket_negative_edge | 116 | 62.1 | 25.7 | 62.0 | -36.4 | -0.24 | -0.2 | 0.3735 | 1.0466 |
| probability_bucket_50_to_60_pct | 8 | 87.5 | 54.1 | 64.9 | -10.8 | 2.77 | 34.7 | 0.2166 | 0.6257 |
| probability_bucket_60_to_70_pct | 4 | 75.0 | 64.0 | 69.8 | -5.7 | 0.21 | 5.2 | 0.2192 | 0.6331 |
| probability_bucket_under_50_pct | 105 | 59.0 | 22.4 | 61.5 | -39.1 | -4.23 | -4.0 | 0.3922 | 1.0953 |

## Positive Edge Results

- Positive-edge odds rows, edge >= 3%: **1**
- Positive-edge unique batter rows, edge >= 3%: **1**
- Unique positive-edge hit rate: **0.0%**
- Unique positive-edge unit profit: **-1.00 units**
- Unique positive-edge ROI: **-100.0%**

## Top Evaluated Edges

| batter_name | team | opponent | sportsbook | american_odds | model_edge_pct | calibrated_hit_probability_pct | actual_hits | actual_hit | unit_profit | data_quality_flag |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Adley Rutschman | BAL | NYY | DraftKings | -184 | 3.0 | 67.8 | 0 | 0 | -1.0 | complete_matchup |
| Jose Altuve | HOU | BOS | BetOnline.ag | -233 | -7.2 | 62.8 | 1 | 1 | 0.4291845493562232 | missing_pitcher_history_and_split |
| Trevor Story | BOS | HOU | BetMGM | -200 | -7.8 | 58.9 | 2 | 1 | 0.5 | complete_matchup |
| Samuel Basallo | BAL | NYY | BetMGM | -145 | -8.1 | 51.1 | 1 | 1 | 0.6896551724137931 | complete_matchup |
| Daylen Lile | WSH | MIL | BetOnline.ag | -164 | -8.4 | 53.7 | 1 | 1 | 0.6097560975609756 | complete_matchup |
| Junior Caminero | TB | SF | BetOnline.ag | -222 | -8.8 | 60.1 | 1 | 1 | 0.45045045045045046 | complete_matchup |
| James Wood | WSH | MIL | BetMGM | -140 | -9.8 | 48.5 | 0 | 0 | -1.0 | complete_matchup |
| Carlos Correa | HOU | BOS | BetRivers | -305 | -9.9 | 65.4 | 3 | 1 | 0.32786885245901637 | missing_pitcher_history_and_split |
| Caleb Durbin | BOS | HOU | BetOnline.ag | -172 | -10.2 | 53.0 | 1 | 1 | 0.5813953488372093 | complete_matchup |
| Cam Smith | HOU | BOS | BetMGM | -165 | -10.4 | 51.9 | 0 | 0 | -1.0 | missing_pitcher_history_and_split |
| Brice Matthews | HOU | BOS | BetOnline.ag | -123 | -11.5 | 43.7 | 1 | 1 | 0.8130081300813008 | missing_pitcher_history_and_split |
| CJ Abrams | WSH | MIL | BetOnline.ag | -152 | -11.5 | 48.8 | 0 | 0 | -1.0 | complete_matchup |
| Roman Anthony | BOS | HOU | BetOnline.ag | -185 | -12.3 | 52.6 | 3 | 1 | 0.5405405405405406 | complete_matchup |
| Luis Arraez | SF | TB | BetMGM | -275 | -13.4 | 59.9 | 1 | 1 | 0.36363636363636365 | missing_pitcher_split |
| Brady House | WSH | MIL | DraftKings | -145 | -13.8 | 45.4 | 0 | 0 | -1.0 | complete_matchup |
| Dylan Beavers | BAL | NYY | BetRivers | -137 | -13.9 | 43.9 | 0 | 0 | -1.0 | complete_matchup |
| Isaac Paredes | HOU | BOS | DraftKings | -205 | -15.6 | 51.6 | 2 | 1 | 0.4878048780487805 | missing_pitcher_history_and_split |
| Jung Hoo Lee | SF | TB | BetOnline.ag | -179 | -16.3 | 47.9 | 1 | 1 | 0.5586592178770949 | missing_pitcher_split |
| Taylor Walls | TB | SF | BetOnline.ag | 107 | -17.6 | 30.7 | 2 | 1 | 1.07 | complete_matchup |
| Drew Millas | WSH | MIL | BetRivers | -110 | -18.2 | 34.2 | 0 | 0 | -1.0 | complete_matchup |
