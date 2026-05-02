# SportsGameOdds Odds Quality Report — 2026-05-02

This report checks the raw SportsGameOdds batter-hit odds file before it is joined to model predictions.

## Source File

- Odds CSV: `/Users/jameslyons/projects/mlb-model/data/batter_hit_odds_sgo_2026-05-02.csv`
- Total raw rows: **816**

## SportsGameOdds Notices

- Response is missing 5886 bookmaker odds. Upgrade your API key to access all data from this query.

## Basic Checks

- Rows with over 0.5 hits line: **722**
- Rows with non-0.5 line: **94**
- Rows with blank team: **100**
- Rows where team is not home_team or away_team: **49**
- Rows where event_started is True: **0**
- Rows where is_pregame_odds is False: **0**

## Rows by Hit Line

| line | rows |
| --- | --- |
| 0.5 | 722.0 |
| 1.5 | 94.0 |

## Rows by Sportsbook

| sportsbook | rows |
| --- | --- |
| espnbet | 146 |
| betmgm | 135 |
| draftkings | 135 |
| bovada | 134 |
| caesars | 133 |
| fanduel | 133 |

## Sample Team-Mapping Issues

| batter_name | sgo_player_id | team | home_team | away_team | line | sportsbook | event_id |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Brady House | BRADY_HOUSE_1_MLB | WSN | WSH | MIL | 0.5 | betmgm | 0zd0GVbej9bCQAc6hY4Q |
| Brady House | BRADY_HOUSE_1_MLB | WSN | WSH | MIL | 0.5 | bovada | 0zd0GVbej9bCQAc6hY4Q |
| Brady House | BRADY_HOUSE_1_MLB | WSN | WSH | MIL | 0.5 | caesars | 0zd0GVbej9bCQAc6hY4Q |
| Brady House | BRADY_HOUSE_1_MLB | WSN | WSH | MIL | 0.5 | draftkings | 0zd0GVbej9bCQAc6hY4Q |
| Brady House | BRADY_HOUSE_1_MLB | WSN | WSH | MIL | 0.5 | espnbet | 0zd0GVbej9bCQAc6hY4Q |
| Brady House | BRADY_HOUSE_1_MLB | WSN | WSH | MIL | 0.5 | fanduel | 0zd0GVbej9bCQAc6hY4Q |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | WSH | MIL | 0.5 | betmgm | 0zd0GVbej9bCQAc6hY4Q |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | WSH | MIL | 0.5 | bovada | 0zd0GVbej9bCQAc6hY4Q |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | WSH | MIL | 0.5 | caesars | 0zd0GVbej9bCQAc6hY4Q |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | WSH | MIL | 0.5 | draftkings | 0zd0GVbej9bCQAc6hY4Q |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | WSH | MIL | 0.5 | espnbet | 0zd0GVbej9bCQAc6hY4Q |
| CJ Abrams | CJ_ABRAMS_1_MLB | WSN | WSH | MIL | 0.5 | fanduel | 0zd0GVbej9bCQAc6hY4Q |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | WSH | MIL | 0.5 | betmgm | 0zd0GVbej9bCQAc6hY4Q |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | WSH | MIL | 0.5 | bovada | 0zd0GVbej9bCQAc6hY4Q |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | WSH | MIL | 0.5 | caesars | 0zd0GVbej9bCQAc6hY4Q |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | WSH | MIL | 0.5 | draftkings | 0zd0GVbej9bCQAc6hY4Q |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | WSH | MIL | 0.5 | espnbet | 0zd0GVbej9bCQAc6hY4Q |
| Daylen Lile | DAYLEN_LILE_1_MLB | WSN | WSH | MIL | 0.5 | fanduel | 0zd0GVbej9bCQAc6hY4Q |
| Drew Millas | DREW_MILLAS_1_MLB | WSN | WSH | MIL | 0.5 | betmgm | 0zd0GVbej9bCQAc6hY4Q |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | WSH | MIL | 0.5 | betmgm | 0zd0GVbej9bCQAc6hY4Q |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | WSH | MIL | 0.5 | bovada | 0zd0GVbej9bCQAc6hY4Q |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | WSH | MIL | 0.5 | caesars | 0zd0GVbej9bCQAc6hY4Q |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | WSH | MIL | 0.5 | draftkings | 0zd0GVbej9bCQAc6hY4Q |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | WSH | MIL | 0.5 | espnbet | 0zd0GVbej9bCQAc6hY4Q |
| Jacob Young | JACOB_YOUNG_1_MLB | WSN | WSH | MIL | 0.5 | fanduel | 0zd0GVbej9bCQAc6hY4Q |
| James Wood | JAMES_WOOD_1_MLB | WSN | WSH | MIL | 0.5 | betmgm | 0zd0GVbej9bCQAc6hY4Q |
| James Wood | JAMES_WOOD_1_MLB | WSN | WSH | MIL | 0.5 | bovada | 0zd0GVbej9bCQAc6hY4Q |
| James Wood | JAMES_WOOD_1_MLB | WSN | WSH | MIL | 0.5 | caesars | 0zd0GVbej9bCQAc6hY4Q |
| James Wood | JAMES_WOOD_1_MLB | WSN | WSH | MIL | 0.5 | draftkings | 0zd0GVbej9bCQAc6hY4Q |
| James Wood | JAMES_WOOD_1_MLB | WSN | WSH | MIL | 0.5 | espnbet | 0zd0GVbej9bCQAc6hY4Q |

## Sample Non-0.5 Hit Lines

| batter_name | team | home_team | away_team | line | american_odds | sportsbook |
| --- | --- | --- | --- | --- | --- | --- |
| William Contreras | MIL | WSH | MIL | 1.5 | 199 | draftkings |
| Carlos Correa | HOU | BOS | HOU | 1.5 | 185 | betmgm |
| Carlos Correa | HOU | BOS | HOU | 1.5 | 171 | bovada |
| Carlos Correa | HOU | BOS | HOU | 1.5 | 167 | caesars |
| Carlos Correa | HOU | BOS | HOU | 1.5 | 142 | draftkings |
| Carlos Correa | HOU | BOS | HOU | 1.5 | 180 | espnbet |
| Carlos Correa | HOU | BOS | HOU | 1.5 | 175 | fanduel |
| Yordan Alvarez | HOU | BOS | HOU | 1.5 | 165 | betmgm |
| Yordan Alvarez | HOU | BOS | HOU | 1.5 | 178 | bovada |
| Yordan Alvarez | HOU | BOS | HOU | 1.5 | 176 | caesars |
| Yordan Alvarez | HOU | BOS | HOU | 1.5 | 197 | draftkings |
| Yordan Alvarez | HOU | BOS | HOU | 1.5 | 180 | espnbet |
| Yordan Alvarez | HOU | BOS | HOU | 1.5 | 200 | fanduel |
| Freddie Freeman | LAD | STL | LAD | 1.5 | 175 | betmgm |
| Freddie Freeman | LAD | STL | LAD | 1.5 | 167 | bovada |
| Freddie Freeman | LAD | STL | LAD | 1.5 | 164 | caesars |
| Freddie Freeman | LAD | STL | LAD | 1.5 | 167 | draftkings |
| Freddie Freeman | LAD | STL | LAD | 1.5 | 170 | espnbet |
| Freddie Freeman | LAD | STL | LAD | 1.5 | 165 | fanduel |
| Shohei Ohtani | LAD | STL | LAD | 1.5 | 180 | betmgm |
| Shohei Ohtani | LAD | STL | LAD | 1.5 | 182 | bovada |
| Shohei Ohtani | LAD | STL | LAD | 1.5 | 177 | caesars |
| Shohei Ohtani | LAD | STL | LAD | 1.5 | 181 | draftkings |
| Shohei Ohtani | LAD | STL | LAD | 1.5 | 180 | espnbet |
| Shohei Ohtani | LAD | STL | LAD | 1.5 | 175 | fanduel |
| Josh Jung | TEX | DET | TEX | 1.5 | 190 | bovada |
| Josh Jung | TEX | DET | TEX | 1.5 | 185 | caesars |
| Josh Jung | TEX | DET | TEX | 1.5 | 196 | draftkings |
| Josh Jung | TEX | DET | TEX | 1.5 | 240 | espnbet |
| Josh Jung | TEX | DET | TEX | 1.5 | 200 | fanduel |
