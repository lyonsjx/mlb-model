# SportsGameOdds Odds Quality Report — 2026-04-30

This report checks the raw SportsGameOdds batter-hit odds file before it is joined to model predictions.

## Source File

- Odds CSV: `/Users/jameslyons/projects/mlb-model/data/batter_hit_odds_sgo_2026-04-30.csv`
- Total raw rows: **986**

## SportsGameOdds Notices

- Response is missing 4248 bookmaker odds. Upgrade your API key to access all data from this query.

## Basic Checks

- Rows with over 0.5 hits line: **897**
- Rows with non-0.5 line: **89**
- Rows with blank team: **100**
- Rows where team is not home_team or away_team: **52**
- Rows where event_started is True: **0**
- Rows where is_pregame_odds is False: **0**

## Rows by Hit Line

| line | rows |
| --- | --- |
| 0.5 | 897.0 |
| 1.5 | 89.0 |

## Rows by Sportsbook

| sportsbook | rows |
| --- | --- |
| espnbet | 196 |
| fanduel | 181 |
| betmgm | 157 |
| bovada | 156 |
| caesars | 148 |
| draftkings | 148 |

## Sample Team-Mapping Issues

| batter_name | sgo_player_id | team | home_team | away_team | line | sportsbook | event_id |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Alec Burleson | ALEC_BURLESON_1_MLB |  | PIT | STL | 0.5 | betmgm | 6wqEvo4jrRkbNw50WfQp |
| Alec Burleson | ALEC_BURLESON_1_MLB |  | PIT | STL | 0.5 | bovada | 6wqEvo4jrRkbNw50WfQp |
| Alec Burleson | ALEC_BURLESON_1_MLB |  | PIT | STL | 0.5 | caesars | 6wqEvo4jrRkbNw50WfQp |
| Alec Burleson | ALEC_BURLESON_1_MLB |  | PIT | STL | 0.5 | draftkings | 6wqEvo4jrRkbNw50WfQp |
| Alec Burleson | ALEC_BURLESON_1_MLB |  | PIT | STL | 0.5 | espnbet | 6wqEvo4jrRkbNw50WfQp |
| Alec Burleson | ALEC_BURLESON_1_MLB |  | PIT | STL | 0.5 | fanduel | 6wqEvo4jrRkbNw50WfQp |
| Ivan Herrera | IVAN_HERRERA_1_MLB |  | PIT | STL | 0.5 | betmgm | 6wqEvo4jrRkbNw50WfQp |
| Ivan Herrera | IVAN_HERRERA_1_MLB |  | PIT | STL | 0.5 | bovada | 6wqEvo4jrRkbNw50WfQp |
| Ivan Herrera | IVAN_HERRERA_1_MLB |  | PIT | STL | 0.5 | caesars | 6wqEvo4jrRkbNw50WfQp |
| Ivan Herrera | IVAN_HERRERA_1_MLB |  | PIT | STL | 0.5 | draftkings | 6wqEvo4jrRkbNw50WfQp |
| Ivan Herrera | IVAN_HERRERA_1_MLB |  | PIT | STL | 0.5 | espnbet | 6wqEvo4jrRkbNw50WfQp |
| Ivan Herrera | IVAN_HERRERA_1_MLB |  | PIT | STL | 0.5 | fanduel | 6wqEvo4jrRkbNw50WfQp |
| Jordan Walker | JORDAN_WALKER_1_MLB |  | PIT | STL | 0.5 | betmgm | 6wqEvo4jrRkbNw50WfQp |
| Jordan Walker | JORDAN_WALKER_1_MLB |  | PIT | STL | 0.5 | bovada | 6wqEvo4jrRkbNw50WfQp |
| Jordan Walker | JORDAN_WALKER_1_MLB |  | PIT | STL | 0.5 | caesars | 6wqEvo4jrRkbNw50WfQp |
| Jordan Walker | JORDAN_WALKER_1_MLB |  | PIT | STL | 0.5 | draftkings | 6wqEvo4jrRkbNw50WfQp |
| Jordan Walker | JORDAN_WALKER_1_MLB |  | PIT | STL | 0.5 | espnbet | 6wqEvo4jrRkbNw50WfQp |
| Jordan Walker | JORDAN_WALKER_1_MLB |  | PIT | STL | 0.5 | fanduel | 6wqEvo4jrRkbNw50WfQp |
| Masyn Winn | MASYN_WINN_1_MLB |  | PIT | STL | 0.5 | betmgm | 6wqEvo4jrRkbNw50WfQp |
| Masyn Winn | MASYN_WINN_1_MLB |  | PIT | STL | 0.5 | bovada | 6wqEvo4jrRkbNw50WfQp |
| Masyn Winn | MASYN_WINN_1_MLB |  | PIT | STL | 0.5 | caesars | 6wqEvo4jrRkbNw50WfQp |
| Masyn Winn | MASYN_WINN_1_MLB |  | PIT | STL | 0.5 | draftkings | 6wqEvo4jrRkbNw50WfQp |
| Masyn Winn | MASYN_WINN_1_MLB |  | PIT | STL | 0.5 | espnbet | 6wqEvo4jrRkbNw50WfQp |
| Masyn Winn | MASYN_WINN_1_MLB |  | PIT | STL | 0.5 | fanduel | 6wqEvo4jrRkbNw50WfQp |
| Nathan Church | NATHAN_CHURCH_1_MLB |  | PIT | STL | 0.5 | betmgm | 6wqEvo4jrRkbNw50WfQp |
| Nathan Church | NATHAN_CHURCH_1_MLB |  | PIT | STL | 0.5 | bovada | 6wqEvo4jrRkbNw50WfQp |
| Nathan Church | NATHAN_CHURCH_1_MLB |  | PIT | STL | 0.5 | caesars | 6wqEvo4jrRkbNw50WfQp |
| Nathan Church | NATHAN_CHURCH_1_MLB |  | PIT | STL | 0.5 | draftkings | 6wqEvo4jrRkbNw50WfQp |
| Nathan Church | NATHAN_CHURCH_1_MLB |  | PIT | STL | 0.5 | espnbet | 6wqEvo4jrRkbNw50WfQp |
| Nathan Church | NATHAN_CHURCH_1_MLB |  | PIT | STL | 0.5 | fanduel | 6wqEvo4jrRkbNw50WfQp |

## Sample Non-0.5 Hit Lines

| batter_name | team | home_team | away_team | line | american_odds | sportsbook |
| --- | --- | --- | --- | --- | --- | --- |
| Bo Bichette | NYM | NYM | WSH | 1.5 | 165 | betmgm |
| Bo Bichette | NYM | NYM | WSH | 1.5 | 161 | bovada |
| Bo Bichette | NYM | NYM | WSH | 1.5 | 150 | caesars |
| Bo Bichette | NYM | NYM | WSH | 1.5 | 153 | draftkings |
| Bo Bichette | NYM | NYM | WSH | 1.5 | 150 | espnbet |
| Bo Bichette | NYM | NYM | WSH | 1.5 | 165 | fanduel |
| Luis García Jr. | WSN | NYM | WSH | 1.5 | 230 | fanduel |
| Drake Baldwin | ATL | ATL | DET | 1.5 | 190 | bovada |
| Drake Baldwin | ATL | ATL | DET | 1.5 | 187 | caesars |
| Drake Baldwin | ATL | ATL | DET | 1.5 | 190 | draftkings |
| Drake Baldwin | ATL | ATL | DET | 1.5 | 220 | espnbet |
| Drake Baldwin | ATL | ATL | DET | 1.5 | 190 | fanduel |
| Ozzie Albies | ATL | ATL | DET | 1.5 | 175 | betmgm |
| Ozzie Albies | ATL | ATL | DET | 1.5 | 178 | bovada |
| Ozzie Albies | ATL | ATL | DET | 1.5 | 171 | caesars |
| Ozzie Albies | ATL | ATL | DET | 1.5 | 178 | draftkings |
| Ozzie Albies | ATL | ATL | DET | 1.5 | 180 | espnbet |
| Ozzie Albies | ATL | ATL | DET | 1.5 | 185 | fanduel |
| Ronald Acuña Jr. | ATL | ATL | DET | 1.5 | 186 | bovada |
| Ronald Acuña Jr. | ATL | ATL | DET | 1.5 | 179 | caesars |
| Ronald Acuña Jr. | ATL | ATL | DET | 1.5 | 192 | draftkings |
| Ronald Acuña Jr. | ATL | ATL | DET | 1.5 | 190 | espnbet |
| Ronald Acuña Jr. | ATL | ATL | DET | 1.5 | 185 | fanduel |
| Bobby Witt Jr. | KCR | OAK | KCR | 1.5 | 165 | betmgm |
| Bobby Witt Jr. | KCR | OAK | KCR | 1.5 | 144 | bovada |
| Bobby Witt Jr. | KCR | OAK | KCR | 1.5 | 141 | caesars |
| Bobby Witt Jr. | KCR | OAK | KCR | 1.5 | 134 | draftkings |
| Bobby Witt Jr. | KCR | OAK | KCR | 1.5 | 140 | espnbet |
| Bobby Witt Jr. | KCR | OAK | KCR | 1.5 | 130 | fanduel |
| Jacob Wilson |  | OAK | KCR | 1.5 | 138 | betmgm |
