# Daily Batter Hit Card — 2026-04-30

This report ranks batter over 0.5 hit props by model edge.

**Important:** This is a screening report, not betting advice. Large edges should be checked manually, especially when the data-quality flag is not `complete_matchup`.

## Run QA

- Matched odds rows: **536**
- Unique player/market rows shown on card: **84**
- Sportsbooks represented: **6**
- Unique rows with model edge >= 3.0%: **17**
- Complete-matchup positive edges: **14**
- Flagged positive edges: **3**
- Max model edge shown: **10.2%**
- Event matchup validation: **passed**
- Rows failing event matchup validation in final report: **0**
- Dated SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/sgo_odds_quality_2026-04-30.md`
- Latest SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/latest_sgo_odds_quality.md`

## Best Complete-Matchup Edges

These are the cleaner rows where the key batter and pitcher context fields are present.

1. **Heliot Ramos** — SF vs PHI, batting 1 vs Cristopher Sánchez (L)
   - Best price: **-165** at betmgm | Available books: **6**
   - Model: **72.5%** | Best implied: **62.3%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -170 at fanduel; -190 at espnbet; -192 at bovada; -200 at caesars; -220 at draftkings
   - Context: batter season xwOBA 0.323, last 7 xwOBA 0.417, pitcher season xwOBA allowed 0.280, pitcher split xwOBA allowed 0.294

2. **Willy Adames** — SF vs PHI, batting 6 vs Cristopher Sánchez (L)
   - Best price: **-135** at betmgm | Available books: **6**
   - Model: **67.4%** | Best implied: **57.4%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -140 at espnbet; -148 at caesars; -148 at draftkings; -152 at bovada; -185 at fanduel
   - Context: batter season xwOBA 0.321, last 7 xwOBA 0.314, pitcher season xwOBA allowed 0.280, pitcher split xwOBA allowed 0.294

3. **Rafael Devers** — SF vs PHI, batting 5 vs Cristopher Sánchez (L)
   - Best price: **-135** at betmgm | Available books: **6**
   - Model: **65.7%** | Best implied: **57.4%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -140 at espnbet; -141 at caesars; -149 at bovada; -152 at draftkings; -170 at fanduel
   - Context: batter season xwOBA 0.359, last 7 xwOBA 0.293, pitcher season xwOBA allowed 0.280, pitcher split xwOBA allowed 0.225

4. **Kyle Schwarber** — PHI vs SF, batting 2 vs Logan Webb (R)
   - Best price: **-150** at betmgm | Available books: **6**
   - Model: **67.7%** | Best implied: **60.0%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -164 at bovada; -165 at espnbet; -170 at caesars; -175 at fanduel; -189 at draftkings
   - Context: batter season xwOBA 0.392, last 7 xwOBA 0.232, pitcher season xwOBA allowed 0.301, pitcher split xwOBA allowed 0.299

5. **Adolis García** — PHI vs SF, batting 4 vs Logan Webb (R)
   - Best price: **-161** at draftkings | Available books: **6**
   - Model: **68.9%** | Best implied: **61.7%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -165 at fanduel; -169 at bovada; -175 at betmgm; -176 at caesars; -180 at espnbet
   - Context: batter season xwOBA 0.298, last 7 xwOBA 0.271, pitcher season xwOBA allowed 0.301, pitcher split xwOBA allowed 0.300

6. **Marcus Semien** — NYM vs WSH, batting 6 vs Miles Mikolas (R)
   - Best price: **-185** at betmgm | Available books: **6**
   - Model: **71.8%** | Best implied: **64.9%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -190 at espnbet; -204 at bovada; -209 at caesars; -220 at draftkings; -220 at fanduel
   - Context: batter season xwOBA 0.304, last 7 xwOBA 0.225, pitcher season xwOBA allowed 0.350, pitcher split xwOBA allowed 0.359

7. **CJ Abrams** — WSH vs NYM, batting 4 vs Freddy Peralta (R)
   - Best price: **-140** at espnbet | Available books: **6**
   - Model: **64.8%** | Best implied: **58.3%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -148 at caesars; -150 at betmgm; -161 at bovada; -164 at draftkings; -190 at fanduel
   - Context: batter season xwOBA 0.296, last 7 xwOBA 0.173, pitcher season xwOBA allowed 0.292, pitcher split xwOBA allowed 0.302

8. **Trea Turner** — PHI vs SF, batting 1 vs Logan Webb (R)
   - Best price: **-250** at espnbet | Available books: **4**
   - Model: **77.2%** | Best implied: **71.4%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -260 at caesars; -260 at fanduel; -269 at draftkings
   - Context: batter season xwOBA 0.317, last 7 xwOBA 0.335, pitcher season xwOBA allowed 0.301, pitcher split xwOBA allowed 0.300

9. **TJ Friedl** — CIN vs COL, batting 1 vs Michael Lorenzen (R)
   - Best price: **-190** at betmgm | Available books: **6**
   - Model: **70.4%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -200 at espnbet; -204 at bovada; -218 at caesars; -232 at draftkings; -260 at fanduel
   - Context: batter season xwOBA 0.296, last 7 xwOBA 0.257, pitcher season xwOBA allowed 0.328, pitcher split xwOBA allowed 0.315

10. **Nick Gonzales** — PIT vs STL, batting 5 vs Hunter Dobbins (R)
   - Best price: **-200** at espnbet | Available books: **6**
   - Model: **71.5%** | Best implied: **66.7%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -235 at betmgm; -235 at caesars; -238 at bovada; -251 at draftkings; -290 at fanduel
   - Context: batter season xwOBA 0.296, last 7 xwOBA 0.392, pitcher season xwOBA allowed 0.314, pitcher split xwOBA allowed 0.312

11. **Juan Soto** — NYM vs WSH, batting 2 vs Miles Mikolas (R)
   - Best price: **-240** at espnbet | Available books: **6**
   - Model: **75.0%** | Best implied: **70.6%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -244 at bovada; -244 at draftkings; -250 at caesars; -250 at betmgm; -270 at fanduel
   - Context: batter season xwOBA 0.424, last 7 xwOBA 0.445, pitcher season xwOBA allowed 0.350, pitcher split xwOBA allowed 0.357

12. **Yainer Diaz** — HOU vs BAL, batting 6 vs Chris Bassitt (R)
   - Best price: **-200** at espnbet | Available books: **6**
   - Model: **71.0%** | Best implied: **66.7%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -220 at betmgm; -233 at bovada; -235 at caesars; -240 at fanduel; -254 at draftkings
   - Context: batter season xwOBA 0.321, last 7 xwOBA 0.344, pitcher season xwOBA allowed 0.312, pitcher split xwOBA allowed 0.291


## High Edge but Flagged

These rows have positive edge, but at least one key batter/pitcher feature is missing. Treat them as lower confidence.

1. **Pete Alonso** — BAL vs HOU, batting 4 vs Peter Lambert (R)
   - Best price: **-190** at betmgm | Available books: **6**
   - Model: **74.2%** | Best implied: **65.5%**
   - Quality: `missing_pitcher_history_and_split` | batter stand R / matchup side R
   - Other prices: -200 at espnbet; -213 at bovada; -220 at fanduel; -225 at caesars; -245 at draftkings
   - Context: batter season xwOBA 0.380, last 7 xwOBA 0.342, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A

2. **Gunnar Henderson** — BAL vs HOU, batting 1 vs Peter Lambert (R)
   - Best price: **-250** at betmgm | Available books: **2**
   - Model: **75.0%** | Best implied: **71.4%**
   - Quality: `missing_pitcher_history_and_split` | batter stand L / matchup side L
   - Other prices: -270 at fanduel
   - Context: batter season xwOBA 0.348, last 7 xwOBA 0.383, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A

3. **Colton Cowser** — BAL vs HOU, batting 7 vs Peter Lambert (R)
   - Best price: **-115** at betmgm | Available books: **6**
   - Model: **56.6%** | Best implied: **53.5%**
   - Quality: `missing_pitcher_history_and_split` | batter stand L / matchup side L
   - Other prices: -117 at caesars; -120 at espnbet; -133 at bovada; -145 at fanduel; -152 at draftkings
   - Context: batter season xwOBA 0.271, last 7 xwOBA 0.268, pitcher season xwOBA allowed N/A, pitcher split xwOBA allowed N/A


## Most Overpriced by Model

These props have the largest negative model edge in the current odds file.

1. **Troy Johnston** — COL vs CIN, batting 9 vs Andrew Abbott (L)
   - Best price: **-140** at espnbet | Available books: **6**
   - Model: **32.1%** | Best implied: **58.3%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -145 at betmgm; -145 at caesars; -149 at bovada; -158 at draftkings; -165 at fanduel
   - Context: batter season xwOBA 0.318, last 7 xwOBA 0.221, pitcher season xwOBA allowed 0.296, pitcher split xwOBA allowed 0.265

2. **Willi Castro** — COL vs CIN, batting 5 vs Andrew Abbott (L)
   - Best price: **-165** at betmgm | Available books: **6**
   - Model: **41.4%** | Best implied: **62.3%**
   - Quality: `complete_matchup` | batter stand S / matchup side R
   - Other prices: -174 at draftkings; -175 at bovada; -180 at espnbet; -182 at caesars; -210 at fanduel
   - Context: batter season xwOBA 0.295, last 7 xwOBA 0.242, pitcher season xwOBA allowed 0.296, pitcher split xwOBA allowed 0.300

3. **Elly De La Cruz** — CIN vs COL, batting 3 vs Michael Lorenzen (R)
   - Best price: **-275** at betmgm | Available books: **1**
   - Model: **54.6%** | Best implied: **73.3%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: None
   - Context: batter season xwOBA 0.323, last 7 xwOBA 0.381, pitcher season xwOBA allowed 0.328, pitcher split xwOBA allowed 0.315

4. **Jake Mangum** — PIT vs STL, batting 8 vs Hunter Dobbins (R)
   - Best price: **-200** at espnbet | Available books: **6**
   - Model: **50.4%** | Best implied: **66.7%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -202 at draftkings; -217 at bovada; -218 at caesars; -220 at betmgm; -240 at fanduel
   - Context: batter season xwOBA 0.269, last 7 xwOBA 0.208, pitcher season xwOBA allowed 0.314, pitcher split xwOBA allowed 0.323

5. **Jordan Beck** — COL vs CIN, batting 1 vs Andrew Abbott (L)
   - Best price: **-190** at espnbet | Available books: **6**
   - Model: **49.4%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -192 at bovada; -196 at draftkings; -200 at betmgm; -200 at caesars; -210 at fanduel
   - Context: batter season xwOBA 0.298, last 7 xwOBA 0.277, pitcher season xwOBA allowed 0.296, pitcher split xwOBA allowed 0.300

6. **Matt Vierling** — DET vs ATL, batting 7 vs Bryce Elder (R)
   - Best price: **-172** at draftkings | Available books: **6**
   - Model: **48.4%** | Best implied: **63.2%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -175 at fanduel; -180 at espnbet; -182 at bovada; -190 at caesars; -210 at betmgm
   - Context: batter season xwOBA 0.339, last 7 xwOBA 0.547, pitcher season xwOBA allowed 0.342, pitcher split xwOBA allowed 0.333

7. **JJ Bleday** — CIN vs COL, batting 7 vs Michael Lorenzen (R)
   - Best price: **-122** at bovada | Available books: **6**
   - Model: **40.3%** | Best implied: **55.0%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -130 at espnbet; -141 at caesars; -145 at betmgm; -150 at fanduel; -155 at draftkings
   - Context: batter season xwOBA 0.288, last 7 xwOBA 0.436, pitcher season xwOBA allowed 0.328, pitcher split xwOBA allowed 0.315

8. **Bryan Reynolds** — PIT vs STL, batting 3 vs Hunter Dobbins (R)
   - Best price: **-200** at espnbet | Available books: **6**
   - Model: **53.6%** | Best implied: **66.7%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -210 at betmgm; -222 at bovada; -230 at caesars; -236 at draftkings; -240 at fanduel
   - Context: batter season xwOBA 0.332, last 7 xwOBA 0.402, pitcher season xwOBA allowed 0.314, pitcher split xwOBA allowed 0.323

9. **Drake Baldwin** — ATL vs DET, batting 2 vs Framber Valdez (L)
   - Best price: **-200** at betmgm | Available books: **1**
   - Model: **54.3%** | Best implied: **66.7%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: None
   - Context: batter season xwOBA 0.344, last 7 xwOBA 0.328, pitcher season xwOBA allowed 0.304, pitcher split xwOBA allowed 0.265

10. **José Tena** — WSH vs NYM, batting 5 vs Freddy Peralta (R)
   - Best price: **-130** at caesars | Available books: **6**
   - Model: **45.1%** | Best implied: **56.5%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -130 at espnbet; -134 at draftkings; -135 at betmgm; -137 at bovada; -165 at fanduel
   - Context: batter season xwOBA 0.328, last 7 xwOBA 0.530, pitcher season xwOBA allowed 0.292, pitcher split xwOBA allowed 0.302

