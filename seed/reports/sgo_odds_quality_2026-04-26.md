# SportsGameOdds Odds Quality Report — 2026-04-26

This report checks the raw SportsGameOdds batter-hit odds file before it is joined to model predictions.

## Source File

- Odds CSV: `/Users/jameslyons/projects/mlb-model/data/batter_hit_odds_sgo_2026-04-26.csv`
- Total raw rows: **444**

## SportsGameOdds Notices

- Response is missing 6744 bookmaker odds. Upgrade your API key to access all data from this query.

## Basic Checks

- Rows with over 0.5 hits line: **337**
- Rows with non-0.5 line: **107**
- Rows with blank team: **0**
- Rows where team is not home_team or away_team: **0**
- Rows where event_started is True: **0**
- Rows where is_pregame_odds is False: **0**

## Rows by Hit Line

| line | rows |
| --- | --- |
| 0.5 | 337.0 |
| 1.5 | 107.0 |

## Rows by Sportsbook

| sportsbook | rows |
| --- | --- |
| espnbet | 87 |
| fanduel | 82 |
| draftkings | 76 |
| bovada | 67 |
| betmgm | 66 |
| caesars | 66 |

## Sample Non-0.5 Hit Lines

| batter_name | team | home_team | away_team | line | american_odds | sportsbook |
| --- | --- | --- | --- | --- | --- | --- |
| Bo Bichette | NYM | NYM | COL | 1.5 | 160 | espnbet |
| Bo Bichette | NYM | NYM | COL | 1.5 | 170 | fanduel |
| Jung Hoo Lee | SFG | SFG | MIA | 1.5 | 186 | bovada |
| Jung Hoo Lee | SFG | SFG | MIA | 1.5 | 182 | caesars |
| Jung Hoo Lee | SFG | SFG | MIA | 1.5 | 192 | draftkings |
| Jung Hoo Lee | SFG | SFG | MIA | 1.5 | 200 | espnbet |
| Jung Hoo Lee | SFG | SFG | MIA | 1.5 | 180 | fanduel |
| Luis Arraez | SFG | SFG | MIA | 1.5 | 170 | betmgm |
| Luis Arraez | SFG | SFG | MIA | 1.5 | 182 | bovada |
| Luis Arraez | SFG | SFG | MIA | 1.5 | 174 | caesars |
| Luis Arraez | SFG | SFG | MIA | 1.5 | 180 | espnbet |
| Luis Arraez | SFG | SFG | MIA | 1.5 | 200 | fanduel |
| Otto Lopez | MIA | SFG | MIA | 1.5 | 161 | bovada |
| Otto Lopez | MIA | SFG | MIA | 1.5 | 167 | caesars |
| Otto Lopez | MIA | SFG | MIA | 1.5 | 162 | draftkings |
| Otto Lopez | MIA | SFG | MIA | 1.5 | 190 | espnbet |
| Otto Lopez | MIA | SFG | MIA | 1.5 | 170 | fanduel |
| Xavier Edwards | MIA | SFG | MIA | 1.5 | 180 | betmgm |
| Xavier Edwards | MIA | SFG | MIA | 1.5 | 190 | bovada |
| Xavier Edwards | MIA | SFG | MIA | 1.5 | 179 | caesars |
| Xavier Edwards | MIA | SFG | MIA | 1.5 | 190 | espnbet |
| Xavier Edwards | MIA | SFG | MIA | 1.5 | 200 | fanduel |
| Corbin Carroll | ARI | ARI | SDP | 1.5 | 150 | betmgm |
| Corbin Carroll | ARI | ARI | SDP | 1.5 | 133 | caesars |
| Corbin Carroll | ARI | ARI | SDP | 1.5 | 133 | draftkings |
| Corbin Carroll | ARI | ARI | SDP | 1.5 | 140 | espnbet |
| Corbin Carroll | ARI | ARI | SDP | 1.5 | 135 | fanduel |
| Fernando Tatis Jr. | SDP | ARI | SDP | 1.5 | 100 | betmgm |
| Fernando Tatis Jr. | SDP | ARI | SDP | 1.5 | -110 | bovada |
| Fernando Tatis Jr. | SDP | ARI | SDP | 1.5 | -113 | caesars |
