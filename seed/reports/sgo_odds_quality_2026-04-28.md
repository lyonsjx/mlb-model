# SportsGameOdds Odds Quality Report — 2026-04-28

This report checks the raw SportsGameOdds batter-hit odds file before it is joined to model predictions.

## Source File

- Odds CSV: `/Users/jameslyons/projects/mlb-model/data/batter_hit_odds_sgo_2026-04-28.csv`
- Total raw rows: **1108**

## SportsGameOdds Notices

- Response is missing 5537 bookmaker odds. Upgrade your API key to access all data from this query.

## Basic Checks

- Rows with over 0.5 hits line: **1050**
- Rows with non-0.5 line: **58**
- Rows with blank team: **48**
- Rows where team is not home_team or away_team: **98**
- Rows where event_started is True: **0**
- Rows where is_pregame_odds is False: **0**

## Rows by Hit Line

| line | rows |
| --- | --- |
| 0.5 | 1050.0 |
| 1.5 | 58.0 |

## Rows by Sportsbook

| sportsbook | rows |
| --- | --- |
| espnbet | 187 |
| bovada | 186 |
| draftkings | 186 |
| fanduel | 184 |
| caesars | 183 |
| betmgm | 182 |

## Sample Team-Mapping Issues

| batter_name | sgo_player_id | team | home_team | away_team | line | sportsbook | event_id |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Brady House | BRADY_HOUSE_1_MLB | WSN | NYM | WSH | 0.5 | bovada | LTZYkNYUvkCbBfLZX4Ci |
| Brady House | BRADY_HOUSE_1_MLB | WSN | NYM | WSH | 0.5 | caesars | LTZYkNYUvkCbBfLZX4Ci |
| Brady House | BRADY_HOUSE_1_MLB | WSN | NYM | WSH | 0.5 | draftkings | LTZYkNYUvkCbBfLZX4Ci |
| Brady House | BRADY_HOUSE_1_MLB | WSN | NYM | WSH | 0.5 | espnbet | LTZYkNYUvkCbBfLZX4Ci |
| Brady House | BRADY_HOUSE_1_MLB | WSN | NYM | WSH | 0.5 | fanduel | LTZYkNYUvkCbBfLZX4Ci |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | NYM | WSH | 0.5 | betmgm | LTZYkNYUvkCbBfLZX4Ci |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | NYM | WSH | 0.5 | bovada | LTZYkNYUvkCbBfLZX4Ci |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | NYM | WSH | 0.5 | caesars | LTZYkNYUvkCbBfLZX4Ci |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | NYM | WSH | 0.5 | draftkings | LTZYkNYUvkCbBfLZX4Ci |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | NYM | WSH | 0.5 | espnbet | LTZYkNYUvkCbBfLZX4Ci |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | NYM | WSH | 0.5 | fanduel | LTZYkNYUvkCbBfLZX4Ci |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | NYM | WSH | 0.5 | betmgm | LTZYkNYUvkCbBfLZX4Ci |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | NYM | WSH | 0.5 | bovada | LTZYkNYUvkCbBfLZX4Ci |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | NYM | WSH | 0.5 | caesars | LTZYkNYUvkCbBfLZX4Ci |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | NYM | WSH | 0.5 | draftkings | LTZYkNYUvkCbBfLZX4Ci |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | NYM | WSH | 0.5 | espnbet | LTZYkNYUvkCbBfLZX4Ci |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | NYM | WSH | 0.5 | fanduel | LTZYkNYUvkCbBfLZX4Ci |
| Drew Millas | DREW_MILLAS_1_MLB | WSN | NYM | WSH | 0.5 | betmgm | LTZYkNYUvkCbBfLZX4Ci |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | NYM | WSH | 0.5 | betmgm | LTZYkNYUvkCbBfLZX4Ci |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | NYM | WSH | 0.5 | bovada | LTZYkNYUvkCbBfLZX4Ci |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | NYM | WSH | 0.5 | caesars | LTZYkNYUvkCbBfLZX4Ci |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | NYM | WSH | 0.5 | draftkings | LTZYkNYUvkCbBfLZX4Ci |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | NYM | WSH | 0.5 | espnbet | LTZYkNYUvkCbBfLZX4Ci |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | NYM | WSH | 0.5 | fanduel | LTZYkNYUvkCbBfLZX4Ci |
| James Wood | JAMES_WOOD_1_MLB | WSN | NYM | WSH | 0.5 | betmgm | LTZYkNYUvkCbBfLZX4Ci |
| James Wood | JAMES_WOOD_1_MLB | WSN | NYM | WSH | 0.5 | bovada | LTZYkNYUvkCbBfLZX4Ci |
| James Wood | JAMES_WOOD_1_MLB | WSN | NYM | WSH | 0.5 | caesars | LTZYkNYUvkCbBfLZX4Ci |
| James Wood | JAMES_WOOD_1_MLB | WSN | NYM | WSH | 0.5 | draftkings | LTZYkNYUvkCbBfLZX4Ci |
| James Wood | JAMES_WOOD_1_MLB | WSN | NYM | WSH | 0.5 | espnbet | LTZYkNYUvkCbBfLZX4Ci |
| James Wood | JAMES_WOOD_1_MLB | WSN | NYM | WSH | 0.5 | fanduel | LTZYkNYUvkCbBfLZX4Ci |

## Sample Non-0.5 Hit Lines

| batter_name | team | home_team | away_team | line | american_odds | sportsbook |
| --- | --- | --- | --- | --- | --- | --- |
| Ernie Clement | TOR | TOR | BOS | 1.5 | 175 | betmgm |
| Ernie Clement | TOR | TOR | BOS | 1.5 | 178 | bovada |
| Ernie Clement | TOR | TOR | BOS | 1.5 | 176 | caesars |
| Ernie Clement | TOR | TOR | BOS | 1.5 | 190 | espnbet |
| Ernie Clement | TOR | TOR | BOS | 1.5 | 180 | fanduel |
| Vladimir Guerrero Jr. | TOR | TOR | BOS | 1.5 | 174 | bovada |
| Vladimir Guerrero Jr. | TOR | TOR | BOS | 1.5 | 171 | caesars |
| Vladimir Guerrero Jr. | TOR | TOR | BOS | 1.5 | 186 | draftkings |
| Vladimir Guerrero Jr. | TOR | TOR | BOS | 1.5 | 190 | espnbet |
| Vladimir Guerrero Jr. | TOR | TOR | BOS | 1.5 | 165 | fanduel |
| Luis Arraez | SFG | PHI | SFG | 1.5 | 186 | bovada |
| Luis Arraez | SFG | PHI | SFG | 1.5 | 179 | caesars |
| Luis Arraez | SFG | PHI | SFG | 1.5 | 193 | draftkings |
| Luis Arraez | SFG | PHI | SFG | 1.5 | 190 | espnbet |
| Luis Arraez | SFG | PHI | SFG | 1.5 | 175 | fanduel |
| Trea Turner | PHI | PHI | SFG | 1.5 | 180 | betmgm |
| Trea Turner | PHI | PHI | SFG | 1.5 | 182 | bovada |
| Trea Turner | PHI | PHI | SFG | 1.5 | 180 | caesars |
| Trea Turner | PHI | PHI | SFG | 1.5 | 185 | draftkings |
| Trea Turner | PHI | PHI | SFG | 1.5 | 180 | espnbet |
| Trea Turner | PHI | PHI | SFG | 1.5 | 185 | fanduel |
| Dane Myers | CIN | CIN | COL | 1.5 | 180 | betmgm |
| Dane Myers | CIN | CIN | COL | 1.5 | 186 | bovada |
| Dane Myers | CIN | CIN | COL | 1.5 | 179 | caesars |
| Dane Myers | CIN | CIN | COL | 1.5 | 190 | espnbet |
| Dane Myers | CIN | CIN | COL | 1.5 | 190 | fanduel |
| Sal Stewart | CIN | CIN | COL | 1.5 | 195 | betmgm |
| Sal Stewart | CIN | CIN | COL | 1.5 | 199 | bovada |
| Sal Stewart | CIN | CIN | COL | 1.5 | 189 | caesars |
| Sal Stewart | CIN | CIN | COL | 1.5 | 198 | draftkings |
