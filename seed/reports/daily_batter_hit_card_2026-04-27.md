# Daily Batter Hit Card — 2026-04-27

This report ranks batter over 0.5 hit props by model edge.

**Important:** This is a screening report, not betting advice. Large edges should be checked manually, especially when the data-quality flag is not `complete_matchup`.

## Run QA

- Matched odds rows: **351**
- Unique player/market rows shown on card: **63**
- Sportsbooks represented: **6**
- Unique rows with model edge >= 3.0%: **17**
- Complete-matchup positive edges: **12**
- Flagged positive edges: **5**
- Max model edge shown: **16.3%**
- Event matchup validation: **passed**
- Rows failing event matchup validation in final report: **0**
- Dated SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/sgo_odds_quality_2026-04-27.md`
- Latest SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/latest_sgo_odds_quality.md`

## Best Complete-Matchup Edges

These are the cleaner rows where the key batter and pitcher context fields are present.

1. **Trevor Story** — BOS vs TOR, batting 5 vs Dylan Cease (R)
   - Best price: **-130** at betmgm | Available books: **6**
   - Model: **69.5%** | Best implied: **56.5%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -130 at espnbet; -136 at caesars; -141 at bovada; -152 at draftkings; -160 at fanduel
   - Context: batter season xwOBA 0.313, last 7 xwOBA 0.336, pitcher season xwOBA allowed 0.290, pitcher split xwOBA allowed 0.281

2. **Ceddanne Rafaela** — BOS vs TOR, batting 7 vs Dylan Cease (R)
   - Best price: **-140** at betmgm | Available books: **6**
   - Model: **68.3%** | Best implied: **58.3%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -140 at espnbet; -145 at fanduel; -145 at caesars; -147 at bovada; -175 at draftkings
   - Context: batter season xwOBA 0.308, last 7 xwOBA 0.357, pitcher season xwOBA allowed 0.290, pitcher split xwOBA allowed 0.281

3. **Jarren Duran** — BOS vs TOR, batting 1 vs Dylan Cease (R)
   - Best price: **-165** at espnbet | Available books: **6**
   - Model: **71.7%** | Best implied: **62.3%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -165 at fanduel; -175 at bovada; -179 at caesars; -181 at draftkings; -185 at betmgm
   - Context: batter season xwOBA 0.324, last 7 xwOBA 0.219, pitcher season xwOBA allowed 0.290, pitcher split xwOBA allowed 0.305

4. **Taylor Walls** — TB vs CLE, batting 9 vs Parker Messick (L)
   - Best price: **-110** at betmgm | Available books: **6**
   - Model: **60.8%** | Best implied: **52.4%**
   - Quality: `complete_matchup` | batter stand S / matchup side R
   - Other prices: -110 at fanduel; -111 at bovada; -113 at caesars; -114 at draftkings; -115 at espnbet
   - Context: batter season xwOBA 0.251, last 7 xwOBA 0.196, pitcher season xwOBA allowed 0.256, pitcher split xwOBA allowed 0.273

5. **Josh Bell** — MIN vs SEA, batting 4 vs Luis Castillo (R)
   - Best price: **-190** at betmgm | Available books: **6**
   - Model: **73.7%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -190 at espnbet; -208 at bovada; -213 at caesars; -230 at draftkings; -230 at fanduel
   - Context: batter season xwOBA 0.357, last 7 xwOBA 0.456, pitcher season xwOBA allowed 0.315, pitcher split xwOBA allowed 0.351

6. **Carlos Narváez** — BOS vs TOR, batting 8 vs Dylan Cease (R)
   - Best price: **+100** at bovada | Available books: **6**
   - Model: **57.2%** | Best implied: **50.0%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: +100 at betmgm; +100 at fanduel; +100 at espnbet; -103 at caesars; -107 at draftkings
   - Context: batter season xwOBA 0.279, last 7 xwOBA 0.231, pitcher season xwOBA allowed 0.290, pitcher split xwOBA allowed 0.281

7. **Junior Caminero** — TB vs CLE, batting 3 vs Parker Messick (L)
   - Best price: **-250** at betmgm | Available books: **1**
   - Model: **78.3%** | Best implied: **71.4%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: None
   - Context: batter season xwOBA 0.342, last 7 xwOBA 0.393, pitcher season xwOBA allowed 0.256, pitcher split xwOBA allowed 0.273

8. **Matt Wallner** — MIN vs SEA, batting 8 vs Luis Castillo (R)
   - Best price: **-118** at draftkings | Available books: **6**
   - Model: **59.7%** | Best implied: **54.1%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -120 at fanduel; -122 at bovada; -124 at caesars; -125 at betmgm; -130 at espnbet
   - Context: batter season xwOBA 0.310, last 7 xwOBA 0.322, pitcher season xwOBA allowed 0.315, pitcher split xwOBA allowed 0.351

9. **Brooks Lee** — MIN vs SEA, batting 2 vs Luis Castillo (R)
   - Best price: **-180** at espnbet | Available books: **6**
   - Model: **69.9%** | Best implied: **64.3%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -194 at draftkings; -195 at fanduel; -197 at caesars; -200 at bovada; -210 at betmgm
   - Context: batter season xwOBA 0.291, last 7 xwOBA 0.195, pitcher season xwOBA allowed 0.315, pitcher split xwOBA allowed 0.351

10. **Kody Clemens** — MIN vs SEA, batting 6 vs Luis Castillo (R)
   - Best price: **-150** at betmgm | Available books: **6**
   - Model: **64.3%** | Best implied: **60.0%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -150 at espnbet; -151 at draftkings; -159 at bovada; -159 at caesars; -170 at fanduel
   - Context: batter season xwOBA 0.333, last 7 xwOBA 0.286, pitcher season xwOBA allowed 0.315, pitcher split xwOBA allowed 0.351

11. **Brandon Lowe** — PIT vs STL, batting 2 vs Dustin May (R)
   - Best price: **-190** at betmgm | Available books: **6**
   - Model: **69.4%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -200 at espnbet; -204 at bovada; -209 at caesars; -210 at fanduel; -219 at draftkings
   - Context: batter season xwOBA 0.327, last 7 xwOBA 0.323, pitcher season xwOBA allowed 0.346, pitcher split xwOBA allowed 0.336

12. **Trevor Larnach** — MIN vs SEA, batting 3 vs Luis Castillo (R)
   - Best price: **-180** at espnbet | Available books: **6**
   - Model: **67.8%** | Best implied: **64.3%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -189 at bovada; -190 at betmgm; -190 at fanduel; -190 at draftkings; -190 at caesars
   - Context: batter season xwOBA 0.310, last 7 xwOBA 0.161, pitcher season xwOBA allowed 0.315, pitcher split xwOBA allowed 0.351


## High Edge but Flagged

These rows have positive edge, but at least one key batter/pitcher feature is missing. Treat them as lower confidence.

1. **Vaughn Grissom** — LAA vs CWS, batting 3 vs Anthony Kay (L)
   - Best price: **-220** at espnbet | Available books: **6**
   - Model: **85.1%** | Best implied: **68.8%**
   - Quality: `missing_pitcher_history_and_split` | batter stand R / matchup side R
   - Other prices: -233 at bovada; -235 at betmgm; -235 at caesars; -239 at draftkings; -250 at fanduel
   - Context: batter season xwOBA 0.455, last 7 xwOBA 0.455, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A

2. **Randy Arozarena** — SEA vs MIN, batting 5 vs Connor Prielipp (L)
   - Best price: **-190** at espnbet | Available books: **6**
   - Model: **74.0%** | Best implied: **65.5%**
   - Quality: `missing_pitcher_history_and_split` | batter stand R / matchup side R
   - Other prices: -197 at caesars; -200 at betmgm; -200 at bovada; -206 at draftkings; -210 at fanduel
   - Context: batter season xwOBA 0.325, last 7 xwOBA 0.274, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A

3. **J.P. Crawford** — SEA vs MIN, batting 6 vs Connor Prielipp (L)
   - Best price: **-160** at betmgm | Available books: **6**
   - Model: **68.6%** | Best implied: **61.5%**
   - Quality: `missing_pitcher_history_and_split` | batter stand L / matchup side L
   - Other prices: -165 at espnbet; -175 at caesars; -185 at bovada; -190 at fanduel; -211 at draftkings
   - Context: batter season xwOBA 0.327, last 7 xwOBA 0.293, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A

4. **Cal Raleigh** — SEA vs MIN, batting 2 vs Connor Prielipp (L)
   - Best price: **-190** at betmgm | Available books: **6**
   - Model: **71.2%** | Best implied: **65.5%**
   - Quality: `missing_pitcher_history_and_split` | batter stand S / matchup side R
   - Other prices: -200 at espnbet; -204 at bovada; -209 at caesars; -235 at draftkings; -240 at fanduel
   - Context: batter season xwOBA 0.370, last 7 xwOBA 0.354, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A

5. **Nolan Schanuel** — LAA vs CWS, batting 7 vs Anthony Kay (L)
   - Best price: **-175** at betmgm | Available books: **6**
   - Model: **66.7%** | Best implied: **63.6%**
   - Quality: `missing_pitcher_history_and_split` | batter stand L / matchup side L
   - Other prices: -180 at espnbet; -182 at caesars; -186 at draftkings; -189 at bovada; -220 at fanduel
   - Context: batter season xwOBA 0.321, last 7 xwOBA 0.284, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A


## Most Overpriced by Model

These props have the largest negative model edge in the current odds file.

1. **Daniel Schneemann** — CLE vs TB, batting 7 vs Steven Matz (L)
   - Best price: **-130** at espnbet | Available books: **6**
   - Model: **19.7%** | Best implied: **56.5%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -135 at betmgm; -141 at bovada; -143 at caesars; -145 at fanduel; -149 at draftkings
   - Context: batter season xwOBA 0.294, last 7 xwOBA 0.198, pitcher season xwOBA allowed 0.296, pitcher split xwOBA allowed 0.248

2. **Angel Martínez** — CLE vs TB, batting 2 vs Steven Matz (L)
   - Best price: **-235** at betmgm | Available books: **4**
   - Model: **34.6%** | Best implied: **70.1%**
   - Quality: `complete_matchup` | batter stand S / matchup side R
   - Other prices: -240 at espnbet; -245 at caesars; -260 at fanduel
   - Context: batter season xwOBA 0.252, last 7 xwOBA 0.245, pitcher season xwOBA allowed 0.296, pitcher split xwOBA allowed 0.378

3. **Chase DeLauter** — CLE vs TB, batting 5 vs Steven Matz (L)
   - Best price: **-180** at espnbet | Available books: **5**
   - Model: **29.9%** | Best implied: **64.3%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -190 at fanduel; -190 at caesars; -192 at bovada; -204 at draftkings
   - Context: batter season xwOBA 0.326, last 7 xwOBA 0.326, pitcher season xwOBA allowed 0.296, pitcher split xwOBA allowed 0.248

4. **David Fry** — CLE vs TB, batting 6 vs Steven Matz (L)
   - Best price: **-145** at bovada | Available books: **6**
   - Model: **25.3%** | Best implied: **59.2%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -145 at fanduel; -148 at caesars; -150 at espnbet; -150 at betmgm; -152 at draftkings
   - Context: batter season xwOBA 0.187, last 7 xwOBA 0.091, pitcher season xwOBA allowed 0.296, pitcher split xwOBA allowed 0.378

5. **Austin Hedges** — CLE vs TB, batting 8 vs Steven Matz (L)
   - Best price: **+100** at caesars | Available books: **6**
   - Model: **26.4%** | Best implied: **50.0%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: +100 at betmgm; -108 at bovada; -110 at espnbet; -115 at fanduel; -118 at draftkings
   - Context: batter season xwOBA 0.248, last 7 xwOBA 0.348, pitcher season xwOBA allowed 0.296, pitcher split xwOBA allowed 0.378

6. **Brayan Rocchio** — CLE vs TB, batting 9 vs Steven Matz (L)
   - Best price: **-135** at betmgm | Available books: **6**
   - Model: **35.2%** | Best implied: **57.4%**
   - Quality: `complete_matchup` | batter stand S / matchup side R
   - Other prices: -140 at espnbet; -143 at bovada; -145 at caesars; -155 at draftkings; -155 at fanduel
   - Context: batter season xwOBA 0.288, last 7 xwOBA 0.300, pitcher season xwOBA allowed 0.296, pitcher split xwOBA allowed 0.378

7. **Jesús Sánchez** — TOR vs BOS, batting 7 vs Ranger Suarez (L)
   - Best price: **-150** at draftkings | Available books: **5**
   - Model: **42.5%** | Best implied: **60.0%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -159 at caesars; -160 at espnbet; -161 at bovada; -195 at fanduel
   - Context: batter season xwOBA 0.315, last 7 xwOBA 0.256, pitcher season xwOBA allowed 0.272, pitcher split xwOBA allowed 0.294

8. **Myles Straw** — TOR vs BOS, batting 1 vs Ranger Suarez (L)
   - Best price: **-175** at fanduel | Available books: **6**
   - Model: **46.7%** | Best implied: **63.6%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -177 at draftkings; -185 at bovada; -193 at caesars; -200 at espnbet; -200 at betmgm
   - Context: batter season xwOBA 0.279, last 7 xwOBA 0.421, pitcher season xwOBA allowed 0.272, pitcher split xwOBA allowed 0.274

9. **Steven Kwan** — CLE vs TB, batting 1 vs Steven Matz (L)
   - Best price: **-260** at caesars | Available books: **5**
   - Model: **55.3%** | Best implied: **72.2%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -260 at fanduel; -260 at espnbet; -274 at draftkings; -275 at betmgm
   - Context: batter season xwOBA 0.305, last 7 xwOBA 0.297, pitcher season xwOBA allowed 0.296, pitcher split xwOBA allowed 0.248

10. **Oswald Peraza** — LAA vs CWS, batting 6 vs Anthony Kay (L)
   - Best price: **-160** at betmgm | Available books: **6**
   - Model: **45.0%** | Best implied: **61.5%**
   - Quality: `missing_pitcher_history_and_split` | batter stand R / matchup side R
   - Other prices: -169 at bovada; -172 at draftkings; -179 at caesars; -180 at espnbet; -185 at fanduel
   - Context: batter season xwOBA 0.245, last 7 xwOBA 0.234, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A

