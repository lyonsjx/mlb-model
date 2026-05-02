# SportsGameOdds Odds Quality Report — 2026-04-27

This report checks the raw SportsGameOdds batter-hit odds file before it is joined to model predictions.

## Source File

- Odds CSV: `/Users/jameslyons/projects/mlb-model/data/batter_hit_odds_sgo_2026-04-27.csv`
- Total raw rows: **498**

## SportsGameOdds Notices

- Response is missing 3143 bookmaker odds. Upgrade your API key to access all data from this query.

## Basic Checks

- Rows with over 0.5 hits line: **453**
- Rows with non-0.5 line: **45**
- Rows with blank team: **47**
- Rows where team is not home_team or away_team: **48**
- Rows where event_started is True: **0**
- Rows where is_pregame_odds is False: **0**

## Rows by Hit Line

| line | rows |
| --- | --- |
| 0.5 | 453.0 |
| 1.5 | 45.0 |

## Rows by Sportsbook

| sportsbook | rows |
| --- | --- |
| espnbet | 90 |
| caesars | 83 |
| draftkings | 83 |
| fanduel | 83 |
| bovada | 82 |
| betmgm | 77 |

## Sample Team-Mapping Issues

| batter_name | sgo_player_id | team | home_team | away_team | line | sportsbook | event_id |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Andrew Benintendi | ANDREW_BENINTENDI_1_MLB | CHW | CWS | LAA | 0.5 | betmgm | UJ1xCNSoyiJX3JMDzXdc |
| Andrew Benintendi | ANDREW_BENINTENDI_1_MLB | CHW | CWS | LAA | 0.5 | bovada | UJ1xCNSoyiJX3JMDzXdc |
| Andrew Benintendi | ANDREW_BENINTENDI_1_MLB | CHW | CWS | LAA | 0.5 | caesars | UJ1xCNSoyiJX3JMDzXdc |
| Andrew Benintendi | ANDREW_BENINTENDI_1_MLB | CHW | CWS | LAA | 0.5 | draftkings | UJ1xCNSoyiJX3JMDzXdc |
| Andrew Benintendi | ANDREW_BENINTENDI_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | UJ1xCNSoyiJX3JMDzXdc |
| Andrew Benintendi | ANDREW_BENINTENDI_1_MLB | CHW | CWS | LAA | 0.5 | fanduel | UJ1xCNSoyiJX3JMDzXdc |
| Chase Meidroth | CHASE_MEIDROTH_1_MLB | CHW | CWS | LAA | 0.5 | betmgm | UJ1xCNSoyiJX3JMDzXdc |
| Chase Meidroth | CHASE_MEIDROTH_1_MLB | CHW | CWS | LAA | 0.5 | bovada | UJ1xCNSoyiJX3JMDzXdc |
| Chase Meidroth | CHASE_MEIDROTH_1_MLB | CHW | CWS | LAA | 0.5 | caesars | UJ1xCNSoyiJX3JMDzXdc |
| Chase Meidroth | CHASE_MEIDROTH_1_MLB | CHW | CWS | LAA | 0.5 | draftkings | UJ1xCNSoyiJX3JMDzXdc |
| Chase Meidroth | CHASE_MEIDROTH_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | UJ1xCNSoyiJX3JMDzXdc |
| Chase Meidroth | CHASE_MEIDROTH_1_MLB | CHW | CWS | LAA | 0.5 | fanduel | UJ1xCNSoyiJX3JMDzXdc |
| Colson Montgomery | COLSON_MONTGOMERY_1_MLB | CHW | CWS | LAA | 0.5 | betmgm | UJ1xCNSoyiJX3JMDzXdc |
| Colson Montgomery | COLSON_MONTGOMERY_1_MLB | CHW | CWS | LAA | 0.5 | bovada | UJ1xCNSoyiJX3JMDzXdc |
| Colson Montgomery | COLSON_MONTGOMERY_1_MLB | CHW | CWS | LAA | 0.5 | caesars | UJ1xCNSoyiJX3JMDzXdc |
| Colson Montgomery | COLSON_MONTGOMERY_1_MLB | CHW | CWS | LAA | 0.5 | draftkings | UJ1xCNSoyiJX3JMDzXdc |
| Colson Montgomery | COLSON_MONTGOMERY_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | UJ1xCNSoyiJX3JMDzXdc |
| Colson Montgomery | COLSON_MONTGOMERY_1_MLB | CHW | CWS | LAA | 0.5 | fanduel | UJ1xCNSoyiJX3JMDzXdc |
| Edgar Quero | EDGAR_QUERO_1_MLB | CHW | CWS | LAA | 0.5 | betmgm | UJ1xCNSoyiJX3JMDzXdc |
| Edgar Quero | EDGAR_QUERO_1_MLB | CHW | CWS | LAA | 0.5 | bovada | UJ1xCNSoyiJX3JMDzXdc |
| Edgar Quero | EDGAR_QUERO_1_MLB | CHW | CWS | LAA | 0.5 | caesars | UJ1xCNSoyiJX3JMDzXdc |
| Edgar Quero | EDGAR_QUERO_1_MLB | CHW | CWS | LAA | 0.5 | draftkings | UJ1xCNSoyiJX3JMDzXdc |
| Edgar Quero | EDGAR_QUERO_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | UJ1xCNSoyiJX3JMDzXdc |
| Edgar Quero | EDGAR_QUERO_1_MLB | CHW | CWS | LAA | 0.5 | fanduel | UJ1xCNSoyiJX3JMDzXdc |
| Everson Pereira | EVERSON_PEREIRA_1_MLB | CHW | CWS | LAA | 0.5 | betmgm | UJ1xCNSoyiJX3JMDzXdc |
| Everson Pereira | EVERSON_PEREIRA_1_MLB | CHW | CWS | LAA | 0.5 | bovada | UJ1xCNSoyiJX3JMDzXdc |
| Everson Pereira | EVERSON_PEREIRA_1_MLB | CHW | CWS | LAA | 0.5 | caesars | UJ1xCNSoyiJX3JMDzXdc |
| Everson Pereira | EVERSON_PEREIRA_1_MLB | CHW | CWS | LAA | 0.5 | draftkings | UJ1xCNSoyiJX3JMDzXdc |
| Everson Pereira | EVERSON_PEREIRA_1_MLB | CHW | CWS | LAA | 0.5 | espnbet | UJ1xCNSoyiJX3JMDzXdc |
| Everson Pereira | EVERSON_PEREIRA_1_MLB | CHW | CWS | LAA | 0.5 | fanduel | UJ1xCNSoyiJX3JMDzXdc |

## Sample Non-0.5 Hit Lines

| batter_name | team | home_team | away_team | line | american_odds | sportsbook |
| --- | --- | --- | --- | --- | --- | --- |
| Angel Martínez | CLE | CLE | TBR | 1.5 | 195 | draftkings |
| José Ramírez | CLE | CLE | TBR | 1.5 | 199 | bovada |
| José Ramírez | CLE | CLE | TBR | 1.5 | 186 | caesars |
| José Ramírez | CLE | CLE | TBR | 1.5 | 199 | draftkings |
| José Ramírez | CLE | CLE | TBR | 1.5 | 190 | espnbet |
| José Ramírez | CLE | CLE | TBR | 1.5 | 210 | fanduel |
| Junior Caminero | TBR | CLE | TBR | 1.5 | 178 | bovada |
| Junior Caminero | TBR | CLE | TBR | 1.5 | 174 | caesars |
| Junior Caminero | TBR | CLE | TBR | 1.5 | 176 | draftkings |
| Junior Caminero | TBR | CLE | TBR | 1.5 | 200 | espnbet |
| Junior Caminero | TBR | CLE | TBR | 1.5 | 170 | fanduel |
| Yandy Díaz | TBR | CLE | TBR | 1.5 | 165 | betmgm |
| Yandy Díaz | TBR | CLE | TBR | 1.5 | 171 | bovada |
| Yandy Díaz | TBR | CLE | TBR | 1.5 | 163 | caesars |
| Yandy Díaz | TBR | CLE | TBR | 1.5 | 165 | draftkings |
| Yandy Díaz | TBR | CLE | TBR | 1.5 | 170 | espnbet |
| Yandy Díaz | TBR | CLE | TBR | 1.5 | 175 | fanduel |
| Josh Naylor | SEA | MIN | SEA | 1.5 | 171 | bovada |
| Josh Naylor | SEA | MIN | SEA | 1.5 | 164 | caesars |
| Josh Naylor | SEA | MIN | SEA | 1.5 | 171 | draftkings |
| Josh Naylor | SEA | MIN | SEA | 1.5 | 180 | espnbet |
| Josh Naylor | SEA | MIN | SEA | 1.5 | 160 | fanduel |
| Julio Rodríguez | SEA | MIN | SEA | 1.5 | 185 | betmgm |
| Julio Rodríguez | SEA | MIN | SEA | 1.5 | 182 | bovada |
| Julio Rodríguez | SEA | MIN | SEA | 1.5 | 177 | caesars |
| Julio Rodríguez | SEA | MIN | SEA | 1.5 | 171 | draftkings |
| Julio Rodríguez | SEA | MIN | SEA | 1.5 | 180 | espnbet |
| Julio Rodríguez | SEA | MIN | SEA | 1.5 | 185 | fanduel |
| Zach Neto | LAA | CWS | LAA | 1.5 | 195 | bovada |
| Zach Neto | LAA | CWS | LAA | 1.5 | 185 | caesars |
