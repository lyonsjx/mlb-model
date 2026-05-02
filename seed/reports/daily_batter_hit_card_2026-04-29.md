# Daily Batter Hit Card — 2026-04-29

This report ranks batter over 0.5 hit props by model edge.

**Important:** This is a screening report, not betting advice. Large edges should be checked manually, especially when the data-quality flag is not `complete_matchup`.

## Run QA

- Matched odds rows: **532**
- Unique player/market rows shown on card: **114**
- Sportsbooks represented: **5**
- Unique rows with model edge >= 3.0%: **21**
- Complete-matchup positive edges: **17**
- Flagged positive edges: **4**
- Max model edge shown: **10.8%**
- Event matchup validation: **passed**
- Rows failing event matchup validation in final report: **0**
- Dated SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/sgo_odds_quality_2026-04-29.md`
- Latest SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/latest_sgo_odds_quality.md`

## Best Complete-Matchup Edges

These are the cleaner rows where the key batter and pitcher context fields are present.

1. **Otto Lopez** — MIA vs LAD, batting 3 vs Tyler Glasnow (R)
   - Best price: **-175** at betmgm | Available books: **5**
   - Model: **74.4%** | Best implied: **63.6%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -190 at espnbet; -200 at bovada; -215 at draftkings; -220 at fanduel
   - Context: batter season xwOBA 0.323, last 7 xwOBA 0.260, pitcher season xwOBA allowed 0.313, pitcher split xwOBA allowed 0.291

2. **Manny Machado** — SD vs CHC, batting 3 vs Jameson Taillon (R)
   - Best price: **-190** at espnbet | Available books: **5**
   - Model: **75.9%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -200 at fanduel; -204 at bovada; -212 at draftkings; -220 at betmgm
   - Context: batter season xwOBA 0.353, last 7 xwOBA 0.428, pitcher season xwOBA allowed 0.307, pitcher split xwOBA allowed 0.320

3. **Josh Naylor** — SEA vs MIN, batting 4 vs Taj Bradley (R)
   - Best price: **-200** at espnbet | Available books: **4**
   - Model: **74.1%** | Best implied: **66.7%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -200 at betmgm; -220 at fanduel; -241 at draftkings
   - Context: batter season xwOBA 0.336, last 7 xwOBA 0.394, pitcher season xwOBA allowed 0.325, pitcher split xwOBA allowed 0.342

4. **Nick Castellanos** — SD vs CHC, batting 8 vs Jameson Taillon (R)
   - Best price: **-155** at betmgm | Available books: **4**
   - Model: **67.7%** | Best implied: **60.8%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -170 at fanduel; -185 at bovada; -195 at draftkings
   - Context: batter season xwOBA 0.300, last 7 xwOBA 0.299, pitcher season xwOBA allowed 0.307, pitcher split xwOBA allowed 0.320

5. **Xavier Edwards** — MIA vs LAD, batting 4 vs Tyler Glasnow (R)
   - Best price: **-190** at espnbet | Available books: **5**
   - Model: **71.9%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -196 at bovada; -200 at betmgm; -200 at fanduel; -202 at draftkings
   - Context: batter season xwOBA 0.295, last 7 xwOBA 0.430, pitcher season xwOBA allowed 0.313, pitcher split xwOBA allowed 0.321

6. **Junior Caminero** — TB vs CLE, batting 2 vs Gavin Williams (R)
   - Best price: **-200** at espnbet | Available books: **5**
   - Model: **72.4%** | Best implied: **66.7%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -200 at betmgm; -217 at bovada; -220 at fanduel; -230 at draftkings
   - Context: batter season xwOBA 0.339, last 7 xwOBA 0.386, pitcher season xwOBA allowed 0.325, pitcher split xwOBA allowed 0.339

7. **José Ramírez** — CLE vs TB, batting 3 vs Drew Rasmussen (R)
   - Best price: **-190** at espnbet | Available books: **5**
   - Model: **70.2%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -190 at betmgm; -200 at bovada; -210 at fanduel; -217 at draftkings
   - Context: batter season xwOBA 0.338, last 7 xwOBA 0.297, pitcher season xwOBA allowed 0.291, pitcher split xwOBA allowed 0.277

8. **Julio Rodríguez** — SEA vs MIN, batting 3 vs Taj Bradley (R)
   - Best price: **-240** at fanduel | Available books: **3**
   - Model: **75.2%** | Best implied: **70.6%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -250 at espnbet; -251 at draftkings
   - Context: batter season xwOBA 0.345, last 7 xwOBA 0.364, pitcher season xwOBA allowed 0.325, pitcher split xwOBA allowed 0.309

9. **Kyle Tucker** — LAD vs MIA, batting 4 vs Sandy Alcantara (R)
   - Best price: **-190** at betmgm | Available books: **5**
   - Model: **70.1%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -190 at espnbet; -200 at bovada; -220 at fanduel; -230 at draftkings
   - Context: batter season xwOBA 0.365, last 7 xwOBA 0.300, pitcher season xwOBA allowed 0.334, pitcher split xwOBA allowed 0.353

10. **Steven Kwan** — CLE vs TB, batting 1 vs Drew Rasmussen (R)
   - Best price: **-190** at espnbet | Available books: **5**
   - Model: **69.9%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -200 at fanduel; -208 at bovada; -209 at draftkings; -220 at betmgm
   - Context: batter season xwOBA 0.304, last 7 xwOBA 0.247, pitcher season xwOBA allowed 0.291, pitcher split xwOBA allowed 0.277

11. **J.P. Crawford** — SEA vs MIN, batting 1 vs Taj Bradley (R)
   - Best price: **-171** at draftkings | Available books: **5**
   - Model: **67.5%** | Best implied: **63.1%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -180 at espnbet; -182 at bovada; -190 at fanduel; -200 at betmgm
   - Context: batter season xwOBA 0.326, last 7 xwOBA 0.261, pitcher season xwOBA allowed 0.325, pitcher split xwOBA allowed 0.342

12. **Fernando Tatis Jr.** — SD vs CHC, batting 2 vs Jameson Taillon (R)
   - Best price: **-275** at betmgm | Available books: **1**
   - Model: **77.7%** | Best implied: **73.3%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: None
   - Context: batter season xwOBA 0.370, last 7 xwOBA 0.473, pitcher season xwOBA allowed 0.307, pitcher split xwOBA allowed 0.320


## High Edge but Flagged

These rows have positive edge, but at least one key batter/pitcher feature is missing. Treat them as lower confidence.

1. **Pete Crow-Armstrong** — CHC vs SD, batting 8 vs Matt Waldron (R)
   - Best price: **-175** at betmgm | Available books: **5**
   - Model: **70.0%** | Best implied: **63.6%**
   - Quality: `missing_pitcher_history_and_split` | batter stand L / matchup side L
   - Other prices: -180 at espnbet; -185 at bovada; -190 at draftkings; -210 at fanduel
   - Context: batter season xwOBA 0.321, last 7 xwOBA 0.423, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A

2. **Brandon Nimmo** — TEX vs NYY, batting 1 vs Elmer Rodríguez (R)
   - Best price: **-220** at espnbet | Available books: **5**
   - Model: **73.8%** | Best implied: **68.8%**
   - Quality: `missing_pitcher_history_and_split` | batter stand L / matchup side L
   - Other prices: -230 at fanduel; -233 at bovada; -237 at draftkings; -250 at betmgm
   - Context: batter season xwOBA 0.316, last 7 xwOBA 0.320, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A

3. **Joc Pederson** — TEX vs NYY, batting 4 vs Elmer Rodríguez (R)
   - Best price: **-103** at bovada | Available books: **5**
   - Model: **53.9%** | Best implied: **50.7%**
   - Quality: `missing_pitcher_history_and_split` | batter stand L / matchup side L
   - Other prices: -115 at betmgm; -115 at draftkings; -120 at fanduel; -120 at espnbet
   - Context: batter season xwOBA 0.313, last 7 xwOBA 0.356, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A

4. **Alex Bregman** — CHC vs SD, batting 3 vs Matt Waldron (R)
   - Best price: **-217** at bovada | Available books: **5**
   - Model: **71.6%** | Best implied: **68.5%**
   - Quality: `missing_pitcher_history_and_split` | batter stand R / matchup side R
   - Other prices: -220 at fanduel; -220 at espnbet; -225 at betmgm; -228 at draftkings
   - Context: batter season xwOBA 0.347, last 7 xwOBA 0.364, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A


## Most Overpriced by Model

These props have the largest negative model edge in the current odds file.

1. **Mike Trout** — LAA vs CWS, batting 2 vs Erick Fedde (R)
   - Best price: **-185** at betmgm | Available books: **5**
   - Model: **36.2%** | Best implied: **64.9%**
   - Quality: `missing_pitcher_split` | batter stand R / matchup side R
   - Other prices: -190 at espnbet; -208 at bovada; -220 at fanduel; -229 at draftkings
   - Context: batter season xwOBA 0.368, last 7 xwOBA 0.766, pitcher season xwOBA allowed 0.352, pitcher split xwOBA allowed N/A

2. **Isiah Kiner-Falefa** — BOS vs TOR, batting 8 vs Eric Lauer (L)
   - Best price: **-165** at espnbet | Available books: **5**
   - Model: **35.7%** | Best implied: **62.3%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -165 at betmgm; -179 at bovada; -189 at draftkings; -190 at fanduel
   - Context: batter season xwOBA 0.257, last 7 xwOBA 0.173, pitcher season xwOBA allowed 0.285, pitcher split xwOBA allowed 0.266

3. **Travis d'Arnaud** — LAA vs CWS, batting 8 vs Erick Fedde (R)
   - Best price: **-135** at betmgm | Available books: **5**
   - Model: **31.5%** | Best implied: **57.4%**
   - Quality: `missing_pitcher_split` | batter stand R / matchup side R
   - Other prices: -140 at espnbet; -147 at bovada; -150 at fanduel; -172 at draftkings
   - Context: batter season xwOBA 0.281, last 7 xwOBA 0.359, pitcher season xwOBA allowed 0.352, pitcher split xwOBA allowed N/A

4. **Wilyer Abreu** — BOS vs TOR, batting 3 vs Eric Lauer (L)
   - Best price: **-200** at espnbet | Available books: **5**
   - Model: **41.0%** | Best implied: **66.7%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -220 at betmgm; -230 at fanduel; -233 at bovada; -254 at draftkings
   - Context: batter season xwOBA 0.322, last 7 xwOBA 0.421, pitcher season xwOBA allowed 0.285, pitcher split xwOBA allowed 0.313

5. **Mickey Moniak** — COL vs CIN, batting 9 vs Brandon Williamson (L)
   - Best price: **-170** at draftkings | Available books: **2**
   - Model: **40.0%** | Best implied: **63.0%**
   - Quality: `missing_pitcher_history_and_split` | batter stand L / matchup side L
   - Other prices: -190 at fanduel
   - Context: batter season xwOBA 0.333, last 7 xwOBA 0.335, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A

6. **Zach Neto** — LAA vs CWS, batting 1 vs Erick Fedde (R)
   - Best price: **-200** at betmgm | Available books: **5**
   - Model: **44.1%** | Best implied: **66.7%**
   - Quality: `missing_pitcher_split` | batter stand R / matchup side R
   - Other prices: -220 at espnbet; -227 at bovada; -230 at fanduel; -247 at draftkings
   - Context: batter season xwOBA 0.340, last 7 xwOBA 0.319, pitcher season xwOBA allowed 0.352, pitcher split xwOBA allowed N/A

7. **Jorge Soler** — LAA vs CWS, batting 4 vs Erick Fedde (R)
   - Best price: **-150** at betmgm | Available books: **5**
   - Model: **37.7%** | Best implied: **60.0%**
   - Quality: `missing_pitcher_split` | batter stand R / matchup side R
   - Other prices: -165 at espnbet; -172 at bovada; -185 at fanduel; -191 at draftkings
   - Context: batter season xwOBA 0.295, last 7 xwOBA 0.334, pitcher season xwOBA allowed 0.352, pitcher split xwOBA allowed N/A

8. **Jo Adell** — LAA vs CWS, batting 5 vs Erick Fedde (R)
   - Best price: **-185** at betmgm | Available books: **5**
   - Model: **44.5%** | Best implied: **64.9%**
   - Quality: `missing_pitcher_split` | batter stand R / matchup side R
   - Other prices: -190 at espnbet; -200 at bovada; -210 at fanduel; -221 at draftkings
   - Context: batter season xwOBA 0.359, last 7 xwOBA 0.320, pitcher season xwOBA allowed 0.352, pitcher split xwOBA allowed N/A

9. **Andruw Monasterio** — BOS vs TOR, batting 6 vs Eric Lauer (L)
   - Best price: **-160** at betmgm | Available books: **5**
   - Model: **43.6%** | Best implied: **61.5%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -165 at espnbet; -169 at bovada; -170 at fanduel; -182 at draftkings
   - Context: batter season xwOBA 0.284, last 7 xwOBA 0.226, pitcher season xwOBA allowed 0.285, pitcher split xwOBA allowed 0.266

10. **Roman Anthony** — BOS vs TOR, batting 1 vs Eric Lauer (L)
   - Best price: **-185** at betmgm | Available books: **5**
   - Model: **47.5%** | Best implied: **64.9%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -190 at espnbet; -192 at bovada; -201 at draftkings; -210 at fanduel
   - Context: batter season xwOBA 0.363, last 7 xwOBA 0.338, pitcher season xwOBA allowed 0.285, pitcher split xwOBA allowed 0.313

