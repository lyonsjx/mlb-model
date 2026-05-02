# Daily Batter Hit Card — 2026-04-28

This report ranks batter over 0.5 hit props by model edge.

**Important:** This is a screening report, not betting advice. Large edges should be checked manually, especially when the data-quality flag is not `complete_matchup`.

## Run QA

- Matched odds rows: **643**
- Unique player/market rows shown on card: **114**
- Sportsbooks represented: **6**
- Unique rows with model edge >= 3.0%: **28**
- Complete-matchup positive edges: **28**
- Flagged positive edges: **0**
- Max model edge shown: **13.8%**
- Event matchup validation: **passed**
- Rows failing event matchup validation in final report: **0**
- Dated SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/sgo_odds_quality_2026-04-28.md`
- Latest SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/latest_sgo_odds_quality.md`

## Best Complete-Matchup Edges

These are the cleaner rows where the key batter and pitcher context fields are present.

1. **Trevor Story** — BOS vs TOR, batting 5 vs Trey Yesavage (R)
   - Best price: **-150** at betmgm | Available books: **6**
   - Model: **73.8%** | Best implied: **60.0%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -165 at espnbet; -172 at bovada; -176 at caesars; -184 at draftkings; -200 at fanduel
   - Context: batter season xwOBA 0.312, last 7 xwOBA 0.351, pitcher season xwOBA allowed 0.353, pitcher split xwOBA allowed 0.447

2. **Heliot Ramos** — SF vs PHI, batting 7 vs Jesús Luzardo (L)
   - Best price: **-155** at betmgm | Available books: **6**
   - Model: **74.1%** | Best implied: **60.8%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -160 at espnbet; -170 at caesars; -182 at bovada; -200 at draftkings; -200 at fanduel
   - Context: batter season xwOBA 0.323, last 7 xwOBA 0.453, pitcher season xwOBA allowed 0.295, pitcher split xwOBA allowed 0.318

3. **Willy Adames** — SF vs PHI, batting 6 vs Jesús Luzardo (L)
   - Best price: **-125** at betmgm | Available books: **6**
   - Model: **68.0%** | Best implied: **55.6%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -133 at bovada; -135 at draftkings; -140 at espnbet; -143 at caesars; -150 at fanduel
   - Context: batter season xwOBA 0.322, last 7 xwOBA 0.360, pitcher season xwOBA allowed 0.295, pitcher split xwOBA allowed 0.318

4. **Elly De La Cruz** — CIN vs COL, batting 3 vs Kyle Freeland (L)
   - Best price: **-235** at betmgm | Available books: **6**
   - Model: **81.8%** | Best implied: **70.1%**
   - Quality: `complete_matchup` | batter stand S / matchup side R
   - Other prices: -240 at fanduel; -240 at espnbet; -244 at bovada; -245 at caesars; -257 at draftkings
   - Context: batter season xwOBA 0.323, last 7 xwOBA 0.369, pitcher season xwOBA allowed 0.346, pitcher split xwOBA allowed 0.347

5. **Jarren Duran** — BOS vs TOR, batting 1 vs Trey Yesavage (R)
   - Best price: **-175** at betmgm | Available books: **6**
   - Model: **73.7%** | Best implied: **63.6%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -180 at espnbet; -189 at bovada; -190 at caesars; -194 at draftkings; -210 at fanduel
   - Context: batter season xwOBA 0.324, last 7 xwOBA 0.242, pitcher season xwOBA allowed 0.353, pitcher split xwOBA allowed 0.285

6. **Mike Yastrzemski** — ATL vs DET, batting 9 vs Casey Mize (R)
   - Best price: **-117** at draftkings | Available books: **6**
   - Model: **63.4%** | Best implied: **53.9%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -119 at bovada; -120 at betmgm; -120 at caesars; -120 at espnbet; -125 at fanduel
   - Context: batter season xwOBA 0.313, last 7 xwOBA 0.491, pitcher season xwOBA allowed 0.302, pitcher split xwOBA allowed 0.285

7. **Kyle Schwarber** — PHI vs SF, batting 2 vs Tyler Mahle (R)
   - Best price: **-149** at bovada | Available books: **6**
   - Model: **68.8%** | Best implied: **59.8%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -155 at betmgm; -165 at espnbet; -167 at draftkings; -170 at caesars; -200 at fanduel
   - Context: batter season xwOBA 0.392, last 7 xwOBA 0.275, pitcher season xwOBA allowed 0.325, pitcher split xwOBA allowed 0.289

8. **Caleb Durbin** — BOS vs TOR, batting 9 vs Trey Yesavage (R)
   - Best price: **-115** at betmgm | Available books: **6**
   - Model: **62.3%** | Best implied: **53.5%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -139 at bovada; -140 at espnbet; -145 at caesars; -150 at fanduel; -162 at draftkings
   - Context: batter season xwOBA 0.311, last 7 xwOBA 0.244, pitcher season xwOBA allowed 0.353, pitcher split xwOBA allowed 0.447

9. **Alec Bohm** — PHI vs SF, batting 7 vs Tyler Mahle (R)
   - Best price: **-190** at espnbet | Available books: **6**
   - Model: **74.0%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -190 at betmgm; -205 at caesars; -208 at bovada; -220 at fanduel; -230 at draftkings
   - Context: batter season xwOBA 0.318, last 7 xwOBA 0.389, pitcher season xwOBA allowed 0.325, pitcher split xwOBA allowed 0.352

10. **Michael Harris II** — ATL vs DET, batting 5 vs Casey Mize (R)
   - Best price: **-235** at betmgm | Available books: **6**
   - Model: **77.8%** | Best implied: **70.1%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -240 at espnbet; -244 at bovada; -250 at caesars; -252 at draftkings; -270 at fanduel
   - Context: batter season xwOBA 0.323, last 7 xwOBA 0.735, pitcher season xwOBA allowed 0.302, pitcher split xwOBA allowed 0.285

11. **Carlos Narváez** — BOS vs TOR, batting 7 vs Trey Yesavage (R)
   - Best price: **-120** at betmgm | Available books: **6**
   - Model: **62.1%** | Best implied: **54.5%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -130 at bovada; -130 at espnbet; -134 at caesars; -140 at fanduel; -142 at draftkings
   - Context: batter season xwOBA 0.279, last 7 xwOBA 0.265, pitcher season xwOBA allowed 0.353, pitcher split xwOBA allowed 0.447

12. **Yainer Diaz** — HOU vs BAL, batting 6 vs Shane Baz (R)
   - Best price: **-200** at espnbet | Available books: **6**
   - Model: **74.0%** | Best implied: **66.7%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -200 at betmgm; -217 at bovada; -225 at caesars; -248 at draftkings; -270 at fanduel
   - Context: batter season xwOBA 0.322, last 7 xwOBA 0.336, pitcher season xwOBA allowed 0.312, pitcher split xwOBA allowed 0.322


## High Edge but Flagged

These rows have positive edge, but at least one key batter/pitcher feature is missing. Treat them as lower confidence.

No rows found.

## Most Overpriced by Model

These props have the largest negative model edge in the current odds file.

1. **Cal Raleigh** — SEA vs MIN, batting 2 vs Joe Ryan (R)
   - Best price: **-175** at betmgm | Available books: **6**
   - Model: **41.1%** | Best implied: **63.6%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -180 at draftkings; -180 at espnbet; -182 at bovada; -182 at caesars; -190 at fanduel
   - Context: batter season xwOBA 0.371, last 7 xwOBA 0.280, pitcher season xwOBA allowed 0.297, pitcher split xwOBA allowed 0.295

2. **Andrés Giménez** — TOR vs BOS, batting 9 vs Payton Tolle (L)
   - Best price: **-135** at betmgm | Available books: **6**
   - Model: **35.7%** | Best implied: **57.4%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -140 at espnbet; -141 at bovada; -144 at draftkings; -145 at caesars; -155 at fanduel
   - Context: batter season xwOBA 0.311, last 7 xwOBA 0.268, pitcher season xwOBA allowed 0.349, pitcher split xwOBA allowed 0.186

3. **Leo Rivas** — SEA vs MIN, batting 9 vs Joe Ryan (R)
   - Best price: **-117** at caesars | Available books: **6**
   - Model: **32.6%** | Best implied: **53.9%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -118 at bovada; -120 at fanduel; -120 at betmgm; -120 at espnbet; -123 at draftkings
   - Context: batter season xwOBA 0.333, last 7 xwOBA 0.346, pitcher season xwOBA allowed 0.297, pitcher split xwOBA allowed 0.295

4. **Leody Taveras** — BAL vs HOU, batting 6 vs Kai-Wei Teng (R)
   - Best price: **-165** at espnbet | Available books: **6**
   - Model: **41.4%** | Best implied: **62.3%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -185 at betmgm; -189 at bovada; -190 at caesars; -193 at draftkings; -200 at fanduel
   - Context: batter season xwOBA 0.216, last 7 xwOBA 0.225, pitcher season xwOBA allowed 0.321, pitcher split xwOBA allowed 0.286

5. **Drew Gilbert** — SF vs PHI, batting 8 vs Jesús Luzardo (L)
   - Best price: **+100** at draftkings | Available books: **5**
   - Model: **29.8%** | Best implied: **50.0%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -104 at caesars; -105 at betmgm; -112 at bovada; -145 at fanduel
   - Context: batter season xwOBA 0.254, last 7 xwOBA 0.304, pitcher season xwOBA allowed 0.295, pitcher split xwOBA allowed 0.214

6. **Luke Raley** — SEA vs MIN, batting 6 vs Joe Ryan (R)
   - Best price: **-125** at betmgm | Available books: **6**
   - Model: **37.6%** | Best implied: **55.6%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -128 at bovada; -129 at caesars; -130 at espnbet; -132 at draftkings; -135 at fanduel
   - Context: batter season xwOBA 0.304, last 7 xwOBA 0.407, pitcher season xwOBA allowed 0.297, pitcher split xwOBA allowed 0.295

7. **Daulton Varsho** — TOR vs BOS, batting 5 vs Payton Tolle (L)
   - Best price: **-140** at espnbet | Available books: **6**
   - Model: **40.6%** | Best implied: **58.3%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -150 at betmgm; -150 at fanduel; -150 at caesars; -152 at bovada; -156 at draftkings
   - Context: batter season xwOBA 0.322, last 7 xwOBA 0.252, pitcher season xwOBA allowed 0.349, pitcher split xwOBA allowed 0.186

8. **Victor Caratini** — MIN vs SEA, batting 6 vs Logan Gilbert (R)
   - Best price: **-150** at betmgm | Available books: **6**
   - Model: **42.9%** | Best implied: **60.0%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -150 at espnbet; -151 at caesars; -156 at bovada; -160 at draftkings; -175 at fanduel
   - Context: batter season xwOBA 0.309, last 7 xwOBA 0.256, pitcher season xwOBA allowed 0.269, pitcher split xwOBA allowed 0.281

9. **Cole Young** — SEA vs MIN, batting 8 vs Joe Ryan (R)
   - Best price: **-140** at espnbet | Available books: **6**
   - Model: **43.6%** | Best implied: **58.3%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -143 at caesars; -145 at fanduel; -147 at bovada; -150 at betmgm; -152 at draftkings
   - Context: batter season xwOBA 0.309, last 7 xwOBA 0.366, pitcher season xwOBA allowed 0.297, pitcher split xwOBA allowed 0.295

10. **Jake Fraley** — TB vs CLE, batting 5 vs Tanner Bibee (R)
   - Best price: **-140** at espnbet | Available books: **6**
   - Model: **44.7%** | Best implied: **58.3%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -147 at draftkings; -148 at caesars; -152 at bovada; -155 at fanduel; -165 at betmgm
   - Context: batter season xwOBA 0.289, last 7 xwOBA 0.337, pitcher season xwOBA allowed 0.298, pitcher split xwOBA allowed 0.296

