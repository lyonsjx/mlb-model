# Daily Batter Hit Card — 2026-05-01

This report ranks batter over 0.5 hit props by model edge.

**Important:** This is a screening report, not betting advice. Large edges should be checked manually, especially when the data-quality flag is not `complete_matchup`.

## Run QA

- Matched odds rows: **451**
- Unique player/market rows shown on card: **117**
- Sportsbooks represented: **4**
- Unique rows with model edge >= 3.0%: **1**
- Complete-matchup positive edges: **1**
- Flagged positive edges: **0**
- Max model edge shown: **3.0%**
- Event matchup validation: **passed**
- Rows failing event matchup validation in final report: **0**
- Dated SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/sgo_odds_quality_2026-05-01.md`
- Latest SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/latest_sgo_odds_quality.md`

## Best Complete-Matchup Edges

These are the cleaner rows where the key batter and pitcher context fields are present.

1. **Adley Rutschman** — BAL vs NYY, batting 3 vs Will Warren (R)
   - Best price: **-184** at DraftKings | Available books: **4**
   - Model: **67.8%** | Best implied: **64.8%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -185 at BetOnline.ag; -190 at BetMGM; -200 at BetRivers
   - Context: batter season xwOBA 0.340, last 7 xwOBA 0.284, pitcher season xwOBA allowed 0.332, pitcher split xwOBA allowed 0.357


## High Edge but Flagged

These rows have positive edge, but at least one key batter/pitcher feature is missing. Treat them as lower confidence.

No rows found.

## Most Overpriced by Model

These props have the largest negative model edge in the current odds file.

1. **Luis Rengifo** — MIL vs WSH, batting 5 vs Jake Irvin (R)
   - Best price: **-275** at BetRivers | Available books: **2**
   - Model: **9.1%** | Best implied: **73.3%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -385 at BetOnline.ag
   - Context: batter season xwOBA 0.296, last 7 xwOBA 0.273, pitcher season xwOBA allowed 0.345, pitcher split xwOBA allowed 0.391

2. **Elly De La Cruz** — CIN vs PIT, batting 3 vs Mitch Keller (R)
   - Best price: **-220** at BetMGM | Available books: **4**
   - Model: **6.7%** | Best implied: **68.8%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -244 at BetOnline.ag; -259 at DraftKings; -265 at BetRivers
   - Context: batter season xwOBA 0.322, last 7 xwOBA 0.408, pitcher season xwOBA allowed 0.321, pitcher split xwOBA allowed 0.362

3. **Jake Bauers** — MIL vs WSH, batting 4 vs Jake Irvin (R)
   - Best price: **-175** at BetMGM | Available books: **4**
   - Model: **5.4%** | Best implied: **63.6%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -200 at BetOnline.ag; -215 at BetRivers; -238 at DraftKings
   - Context: batter season xwOBA 0.335, last 7 xwOBA 0.294, pitcher season xwOBA allowed 0.345, pitcher split xwOBA allowed 0.391

4. **Ryan O'Hearn** — PIT vs CIN, batting 4 vs Brady Singer (R)
   - Best price: **-200** at BetMGM | Available books: **4**
   - Model: **9.3%** | Best implied: **66.7%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -227 at BetOnline.ag; -251 at DraftKings; -265 at BetRivers
   - Context: batter season xwOBA 0.347, last 7 xwOBA 0.389, pitcher season xwOBA allowed 0.336, pitcher split xwOBA allowed 0.364

5. **Josh Jung** — TEX vs DET, batting 4 vs Jack Flaherty (R)
   - Best price: **-210** at BetMGM | Available books: **4**
   - Model: **10.6%** | Best implied: **67.7%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -217 at BetOnline.ag; -233 at DraftKings; -250 at BetRivers
   - Context: batter season xwOBA 0.316, last 7 xwOBA 0.431, pitcher season xwOBA allowed 0.321, pitcher split xwOBA allowed 0.295

6. **Kyle Stowers** — MIA vs PHI, batting 2 vs Zack Wheeler (R)
   - Best price: **-179** at BetOnline.ag | Available books: **4**
   - Model: **7.6%** | Best implied: **64.2%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -190 at BetMGM; -193 at DraftKings; -195 at BetRivers
   - Context: batter season xwOBA 0.332, last 7 xwOBA 0.329, pitcher season xwOBA allowed 0.264, pitcher split xwOBA allowed 0.248

7. **Riley Greene** — DET vs TEX, batting 5 vs MacKenzie Gore (L)
   - Best price: **-154** at DraftKings | Available books: **4**
   - Model: **5.1%** | Best implied: **60.6%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -159 at BetOnline.ag; -175 at BetMGM; -177 at BetRivers
   - Context: batter season xwOBA 0.343, last 7 xwOBA 0.464, pitcher season xwOBA allowed 0.329, pitcher split xwOBA allowed 0.305

8. **Garrett Mitchell** — MIL vs WSH, batting 1 vs Jake Irvin (R)
   - Best price: **-185** at BetMGM | Available books: **4**
   - Model: **9.6%** | Best implied: **64.9%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -192 at BetOnline.ag; -200 at BetRivers; -201 at DraftKings
   - Context: batter season xwOBA 0.290, last 7 xwOBA 0.196, pitcher season xwOBA allowed 0.345, pitcher split xwOBA allowed 0.391

9. **Edmundo Sosa** — PHI vs MIA, batting 5 vs Eury Pérez (R)
   - Best price: **-195** at BetRivers | Available books: **3**
   - Model: **10.8%** | Best implied: **66.1%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -196 at BetOnline.ag; -198 at DraftKings
   - Context: batter season xwOBA 0.294, last 7 xwOBA 0.329, pitcher season xwOBA allowed 0.305, pitcher split xwOBA allowed 0.300

10. **Kevin McGonigle** — DET vs TEX, batting 2 vs MacKenzie Gore (L)
   - Best price: **-186** at DraftKings | Available books: **4**
   - Model: **10.0%** | Best implied: **65.0%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -200 at BetOnline.ag; -230 at BetRivers; -235 at BetMGM
   - Context: batter season xwOBA 0.411, last 7 xwOBA 0.374, pitcher season xwOBA allowed 0.329, pitcher split xwOBA allowed 0.305

