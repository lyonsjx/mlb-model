# Batter Hit Prediction Results — 2026-04-25

This report compares the saved over 0.5 hit prediction/odds report to actual batter hit results.

## Overall

- Evaluated odds rows: **55**
- Unmatched rows: **11**
- Unique evaluated batters: **31**

## Summary Metrics

| section | rows | hit_rate_pct | average_model_probability_pct | average_implied_probability_pct | average_edge_pct | unit_profit | roi_pct | brier_score | log_loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_odds_rows | 55 | 29.1 | 56.9 | 31.8 | 25.0 | -2.09 | -3.8 | 0.2838 | 0.7689 |
| unique_best_price_rows | 31 | 29.0 | 56.8 | 30.9 | 25.9 | 0.86 | 2.8 | 0.2773 | 0.7548 |
| unique_edge_3_pct_plus | 29 | 31.0 | 57.4 | 29.8 | 27.6 | 2.86 | 9.9 | 0.2802 | 0.761 |
| unique_complete_matchup | 27 | 22.2 | 55.7 | 31.2 | 24.5 | -5.14 | -19.0 | 0.2733 | 0.7419 |
| edge_bucket_0_to_3_pct | 2 | 0.0 | 48.4 | 46.8 | 1.6 | -2.0 | -100.0 | 0.2359 | 0.6648 |
| edge_bucket_6_to_9_pct | 3 | 0.0 | 46.8 | 39.1 | 7.7 | -3.0 | -100.0 | 0.2209 | 0.6343 |
| edge_bucket_9_pct_plus | 26 | 34.6 | 58.6 | 28.7 | 29.9 | 5.86 | 22.5 | 0.287 | 0.7757 |
| probability_bucket_50_to_60_pct | 14 | 21.4 | 54.3 | 29.5 | 24.8 | -2.1 | -15.0 | 0.2788 | 0.7512 |
| probability_bucket_60_to_70_pct | 7 | 57.1 | 65.1 | 30.4 | 34.6 | 7.4 | 105.7 | 0.2595 | 0.7143 |
| probability_bucket_70_to_80_pct | 2 | 50.0 | 72.0 | 38.8 | 33.2 | 0.16 | 8.0 | 0.2977 | 0.799 |
| probability_bucket_80_pct_plus | 1 | 0.0 | 82.0 | 25.6 | 56.4 | -1.0 | -100.0 | 0.6724 | 1.7148 |
| probability_bucket_under_50_pct | 7 | 14.3 | 45.7 | 32.7 | 13.0 | -3.6 | -51.4 | 0.23 | 0.6529 |

## Positive Edge Results

- Positive-edge odds rows, edge >= 3%: **52**
- Positive-edge unique batter rows, edge >= 3%: **29**
- Unique positive-edge hit rate: **31.0%**
- Unique positive-edge unit profit: **2.86 units**
- Unique positive-edge ROI: **9.9%**

## Top Evaluated Edges

| batter_name | team | opponent | sportsbook | american_odds | model_edge_pct | calibrated_hit_probability_pct | actual_hits | actual_hit | unit_profit | data_quality_flag |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Vinnie Pasquantino | KC | LAA | DraftKings | 290 | 56.4 | 82.0 | 0.0 | 0.0 | -1.0 | missing_pitcher_history_and_split |
| Cody Bellinger | NYY | HOU | DraftKings | 220 | 40.7 | 71.9 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Carter Jensen | KC | LAA | DraftKings | 280 | 40.6 | 66.9 | 1.0 | 1.0 | 2.8 | missing_pitcher_history_and_split |
| Jose Altuve | HOU | NYY | DraftKings | 270 | 39.4 | 66.4 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Christian Walker | HOU | NYY | BetRivers | 280 | 37.3 | 63.6 | 1.0 | 1.0 | 2.8 | complete_matchup |
| Mike Trout | LAA | KC | DraftKings | 300 | 35.4 | 60.4 | 1.0 | 1.0 | 3.0 | complete_matchup |
| Zack Gelof | ATH | TEX | DraftKings | 450 | 32.1 | 50.3 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Amed Rosario | NYY | HOU | DraftKings | 425 | 32.0 | 51.0 | 1.0 | 1.0 | 4.25 | complete_matchup |
| Dillon Dingler | DET | CIN | DraftKings | 260 | 31.4 | 59.2 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Jac Caglianone | KC | LAA | DraftKings | 180 | 31.0 | 66.7 | 1.0 | 1.0 | 1.8 | missing_pitcher_history_and_split |
| Zach Neto | LAA | KC | DraftKings | 250 | 30.8 | 59.4 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Brandon Nimmo | TEX | ATH | BetRivers | 185 | 30.3 | 65.4 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Jake Burger | TEX | ATH | DraftKings | 240 | 29.4 | 58.8 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Austin Wynns | ATH | TEX | DraftKings | 340 | 28.9 | 51.6 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Brice Matthews | HOU | NYY | DraftKings | 325 | 28.7 | 52.2 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Pete Crow-Armstrong | CHC | LAD | BetRivers | 165 | 28.5 | 66.2 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Jazz Chisholm Jr. | NYY | HOU | DraftKings | 300 | 27.2 | 52.2 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Aaron Judge | NYY | HOU | DraftKings | 230 | 26.0 | 56.3 | 0.0 | 0.0 | -1.0 | complete_matchup |
| Kyle Tucker | LAD | CHC | BetRivers | 116 | 25.7 | 72.0 | 1.0 | 1.0 | 1.16 | complete_matchup |
| Ryan McMahon | NYY | HOU | DraftKings | 270 | 25.5 | 52.5 | 2.0 | 1.0 | 2.7 | complete_matchup |

## Unmatched Rows

These prediction/odds rows did not find a matching batter result row. Check names, teams, or whether the player appeared in the game.

| batter_name | team | opponent | sportsbook | american_odds | model_edge_pct | data_quality_flag |
| --- | --- | --- | --- | --- | --- | --- |
| Andrew McCutchen | TEX | ATH | DraftKings | 325 | 45.2 | complete_matchup |
| Andrew McCutchen | TEX | ATH | BetRivers | 265 | 41.3 | complete_matchup |
| Alex Bregman | CHC | LAD | BetRivers | 215 | 37.5 | complete_matchup |
| Nolan Schanuel | LAA | KC | DraftKings | 160 | 24.5 | complete_matchup |
| Bryce Teodosio | LAA | KC | DraftKings | 340 | 24.1 | complete_matchup |
| Logan O'Hoppe | LAA | KC | DraftKings | 185 | 20.9 | complete_matchup |
| Nolan Schanuel | LAA | KC | BetRivers | 135 | 20.4 | complete_matchup |
| Bryce Teodosio | LAA | KC | BetRivers | 235 | 16.9 | complete_matchup |
| Logan O'Hoppe | LAA | KC | BetRivers | 155 | 16.8 | complete_matchup |
| Ian Happ | CHC | LAD | BetMGM | 160 | 16.3 | complete_matchup |
| Ian Happ | CHC | LAD | BetRivers | 148 | 14.5 | complete_matchup |
