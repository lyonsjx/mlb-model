# SportsGameOdds Odds Quality Report — 2026-04-29

This report checks the raw SportsGameOdds batter-hit odds file before it is joined to model predictions.

## Source File

- Odds CSV: `/Users/jameslyons/projects/mlb-model/data/batter_hit_odds_sgo_2026-04-29.csv`
- Total raw rows: **1194**

## SportsGameOdds Notices

- Response is missing 5653 bookmaker odds. Upgrade your API key to access all data from this query.

## Basic Checks

- Rows with over 0.5 hits line: **1120**
- Rows with non-0.5 line: **74**
- Rows with blank team: **38**
- Rows where team is not home_team or away_team: **82**
- Rows where event_started is True: **0**
- Rows where is_pregame_odds is False: **0**

## Rows by Hit Line

| line | rows |
| --- | --- |
| 0.5 | 1120.0 |
| 1.5 | 74.0 |

## Rows by Sportsbook

| sportsbook | rows |
| --- | --- |
| espnbet | 247 |
| bovada | 240 |
| betmgm | 238 |
| draftkings | 236 |
| fanduel | 233 |

## Sample Team-Mapping Issues

| batter_name | sgo_player_id | team | home_team | away_team | line | sportsbook | event_id |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Austin Hays | AUSTIN_HAYS_1_MLB | CHW | CWS | LAA | 0.5 | betmgm | IUMYvEeRJy6XItrKK7iQ |
| Austin Hays | AUSTIN_HAYS_1_MLB | CHW | CWS | LAA | 0.5 | bovada | IUMYvEeRJy6XItrKK7iQ |
| Austin Hays | AUSTIN_HAYS_1_MLB | CHW | CWS | LAA | 0.5 | draftkings | IUMYvEeRJy6XItrKK7iQ |
| Austin Hays | AUSTIN_HAYS_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | IUMYvEeRJy6XItrKK7iQ |
| Austin Hays | AUSTIN_HAYS_1_MLB | CHW | CWS | LAA | 0.5 | fanduel | IUMYvEeRJy6XItrKK7iQ |
| Chase Meidroth | CHASE_MEIDROTH_1_MLB | CHW | CWS | LAA | 0.5 | betmgm | IUMYvEeRJy6XItrKK7iQ |
| Chase Meidroth | CHASE_MEIDROTH_1_MLB | CHW | CWS | LAA | 0.5 | bovada | IUMYvEeRJy6XItrKK7iQ |
| Chase Meidroth | CHASE_MEIDROTH_1_MLB | CHW | CWS | LAA | 0.5 | draftkings | IUMYvEeRJy6XItrKK7iQ |
| Chase Meidroth | CHASE_MEIDROTH_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | IUMYvEeRJy6XItrKK7iQ |
| Chase Meidroth | CHASE_MEIDROTH_1_MLB | CHW | CWS | LAA | 0.5 | fanduel | IUMYvEeRJy6XItrKK7iQ |
| Colson Montgomery | COLSON_MONTGOMERY_1_MLB | CHW | CWS | LAA | 0.5 | betmgm | IUMYvEeRJy6XItrKK7iQ |
| Colson Montgomery | COLSON_MONTGOMERY_1_MLB | CHW | CWS | LAA | 0.5 | bovada | IUMYvEeRJy6XItrKK7iQ |
| Colson Montgomery | COLSON_MONTGOMERY_1_MLB | CHW | CWS | LAA | 0.5 | draftkings | IUMYvEeRJy6XItrKK7iQ |
| Colson Montgomery | COLSON_MONTGOMERY_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | IUMYvEeRJy6XItrKK7iQ |
| Colson Montgomery | COLSON_MONTGOMERY_1_MLB | CHW | CWS | LAA | 0.5 | fanduel | IUMYvEeRJy6XItrKK7iQ |
| Derek Hill | DEREK_HILL_1_MLB | CHW | CWS | LAA | 0.5 | betmgm | IUMYvEeRJy6XItrKK7iQ |
| Derek Hill | DEREK_HILL_1_MLB | CHW | CWS | LAA | 0.5 | bovada | IUMYvEeRJy6XItrKK7iQ |
| Derek Hill | DEREK_HILL_1_MLB | CHW | CWS | LAA | 0.5 | draftkings | IUMYvEeRJy6XItrKK7iQ |
| Derek Hill | DEREK_HILL_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | IUMYvEeRJy6XItrKK7iQ |
| Derek Hill | DEREK_HILL_1_MLB | CHW | CWS | LAA | 0.5 | fanduel | IUMYvEeRJy6XItrKK7iQ |
| Edgar Quero | EDGAR_QUERO_1_MLB | CHW | CWS | LAA | 0.5 | betmgm | IUMYvEeRJy6XItrKK7iQ |
| Edgar Quero | EDGAR_QUERO_1_MLB | CHW | CWS | LAA | 0.5 | bovada | IUMYvEeRJy6XItrKK7iQ |
| Edgar Quero | EDGAR_QUERO_1_MLB | CHW | CWS | LAA | 0.5 | draftkings | IUMYvEeRJy6XItrKK7iQ |
| Edgar Quero | EDGAR_QUERO_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | IUMYvEeRJy6XItrKK7iQ |
| Edgar Quero | EDGAR_QUERO_1_MLB | CHW | CWS | LAA | 0.5 | fanduel | IUMYvEeRJy6XItrKK7iQ |
| Everson Pereira | EVERSON_PEREIRA_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | IUMYvEeRJy6XItrKK7iQ |
| Luisangel Acuña | LUISANGEL_ACUNA_1_MLB | CHW | CWS | LAA | 0.5 | betmgm | IUMYvEeRJy6XItrKK7iQ |
| Luisangel Acuña | LUISANGEL_ACUNA_1_MLB | CHW | CWS | LAA | 0.5 | bovada | IUMYvEeRJy6XItrKK7iQ |
| Luisangel Acuña | LUISANGEL_ACUNA_1_MLB | CHW | CWS | LAA | 0.5 | draftkings | IUMYvEeRJy6XItrKK7iQ |
| Luisangel Acuña | LUISANGEL_ACUNA_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | IUMYvEeRJy6XItrKK7iQ |

## Sample Non-0.5 Hit Lines

| batter_name | team | home_team | away_team | line | american_odds | sportsbook |
| --- | --- | --- | --- | --- | --- | --- |
| Elly De La Cruz | CIN | CIN | COL | 1.5 | 175 | betmgm |
| Elly De La Cruz | CIN | CIN | COL | 1.5 | 182 | bovada |
| Elly De La Cruz | CIN | CIN | COL | 1.5 | 180 | espnbet |
| Elly De La Cruz | CIN | CIN | COL | 1.5 | 190 | fanduel |
| Hunter Goodman | COL | CIN | COL | 1.5 | 180 | draftkings |
| Sal Stewart | CIN | CIN | COL | 1.5 | 180 | betmgm |
| Sal Stewart | CIN | CIN | COL | 1.5 | 174 | bovada |
| Sal Stewart | CIN | CIN | COL | 1.5 | 161 | draftkings |
| Sal Stewart | CIN | CIN | COL | 1.5 | 180 | espnbet |
| Sal Stewart | CIN | CIN | COL | 1.5 | 175 | fanduel |
| Carlos Correa | HOU | BAL | HOU | 1.5 | 178 | bovada |
| Carlos Correa | HOU | BAL | HOU | 1.5 | 178 | draftkings |
| Carlos Correa | HOU | BAL | HOU | 1.5 | 190 | espnbet |
| Carlos Correa | HOU | BAL | HOU | 1.5 | 175 | fanduel |
| Yordan Alvarez | HOU | BAL | HOU | 1.5 | 165 | betmgm |
| Yordan Alvarez | HOU | BAL | HOU | 1.5 | 174 | bovada |
| Yordan Alvarez | HOU | BAL | HOU | 1.5 | 176 | draftkings |
| Yordan Alvarez | HOU | BAL | HOU | 1.5 | 180 | espnbet |
| Yordan Alvarez | HOU | BAL | HOU | 1.5 | 200 | fanduel |
| Freddie Freeman | LAD | LAD | MIA | 1.5 | 178 | bovada |
| Freddie Freeman | LAD | LAD | MIA | 1.5 | 166 | draftkings |
| Freddie Freeman | LAD | LAD | MIA | 1.5 | 190 | espnbet |
| Freddie Freeman | LAD | LAD | MIA | 1.5 | 185 | fanduel |
| Shohei Ohtani | LAD | LAD | MIA | 1.5 | 178 | bovada |
| Shohei Ohtani | LAD | LAD | MIA | 1.5 | 168 | draftkings |
| Shohei Ohtani | LAD | LAD | MIA | 1.5 | 190 | espnbet |
| Shohei Ohtani | LAD | LAD | MIA | 1.5 | 170 | fanduel |
| Fernando Tatis Jr. | SDP | SDP | CHC | 1.5 | 190 | bovada |
| Fernando Tatis Jr. | SDP | SDP | CHC | 1.5 | 196 | draftkings |
| Fernando Tatis Jr. | SDP | SDP | CHC | 1.5 | 220 | espnbet |
