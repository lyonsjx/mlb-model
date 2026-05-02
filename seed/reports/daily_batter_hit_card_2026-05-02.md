# Daily Batter Hit Card — 2026-05-02

This report ranks batter over 0.5 hit props by model edge.

**Important:** This is a screening report, not betting advice. Large edges should be checked manually, especially when the data-quality flag is not `complete_matchup`.

## Run QA

- Matched odds rows: **605**
- Unique player/market rows shown on card: **105**
- Sportsbooks represented: **6**
- Unique rows with model edge >= 3.0%: **1**
- Complete-matchup positive edges: **0**
- Flagged positive edges: **1**
- Max model edge shown: **13.1%**
- Event matchup validation: **passed**
- Rows failing event matchup validation in final report: **0**
- Dated SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/sgo_odds_quality_2026-05-02.md`
- Latest SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/latest_sgo_odds_quality.md`

## Best Complete-Matchup Edges

These are the cleaner rows where the key batter and pitcher context fields are present.

No rows found.

## High Edge but Flagged

These rows have positive edge, but at least one key batter/pitcher feature is missing. Treat them as lower confidence.

1. **Agustín Ramírez** — MIA vs PHI, batting 6 vs Andrew Painter (R)
   - Best price: **-180** at espnbet | Available books: **6**
   - Model: **77.4%** | Best implied: **64.3%**
   - Quality: `missing_pitcher_split` | batter stand R / matchup side R
   - Other prices: -185 at draftkings; -189 at bovada; -190 at betmgm; -193 at caesars; -200 at fanduel
   - Context: batter season xwOBA 0.321, last 7 xwOBA 0.324, pitcher season xwOBA allowed 0.275, pitcher split xwOBA allowed N/A


## Most Overpriced by Model

These props have the largest negative model edge in the current odds file.

1. **Jung Hoo Lee** — SF vs TB, batting 1 vs Griffin Jax (R)
   - Best price: **-275** at betmgm | Available books: **1**
   - Model: **8.6%** | Best implied: **73.3%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: None
   - Context: batter season xwOBA 0.317, last 7 xwOBA 0.349, pitcher season xwOBA allowed 0.245, pitcher split xwOBA allowed 0.276

2. **Casey Schmitt** — SF vs TB, batting 3 vs Griffin Jax (R)
   - Best price: **-175** at betmgm | Available books: **6**
   - Model: **3.4%** | Best implied: **63.6%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -180 at espnbet; -185 at bovada; -192 at draftkings; -193 at caesars; -200 at fanduel
   - Context: batter season xwOBA 0.306, last 7 xwOBA 0.401, pitcher season xwOBA allowed 0.245, pitcher split xwOBA allowed 0.218

3. **Heliot Ramos** — SF vs TB, batting 7 vs Griffin Jax (R)
   - Best price: **-175** at betmgm | Available books: **6**
   - Model: **4.5%** | Best implied: **63.6%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -179 at draftkings; -180 at espnbet; -185 at bovada; -190 at caesars; -195 at fanduel
   - Context: batter season xwOBA 0.319, last 7 xwOBA 0.360, pitcher season xwOBA allowed 0.245, pitcher split xwOBA allowed 0.218

4. **Elly De La Cruz** — CIN vs PIT, batting 3 vs Carmen Mlodzinski (R)
   - Best price: **-190** at espnbet | Available books: **6**
   - Model: **6.9%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -192 at draftkings; -196 at bovada; -200 at fanduel; -200 at caesars; -210 at betmgm
   - Context: batter season xwOBA 0.322, last 7 xwOBA 0.319, pitcher season xwOBA allowed 0.294, pitcher split xwOBA allowed 0.263

5. **Rafael Devers** — SF vs TB, batting 4 vs Griffin Jax (R)
   - Best price: **-165** at betmgm | Available books: **6**
   - Model: **3.9%** | Best implied: **62.3%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -165 at espnbet; -172 at bovada; -174 at draftkings; -179 at caesars; -185 at fanduel
   - Context: batter season xwOBA 0.360, last 7 xwOBA 0.163, pitcher season xwOBA allowed 0.245, pitcher split xwOBA allowed 0.276

6. **Matt Chapman** — SF vs TB, batting 5 vs Griffin Jax (R)
   - Best price: **-156** at draftkings | Available books: **6**
   - Model: **3.1%** | Best implied: **60.9%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -164 at caesars; -164 at bovada; -165 at fanduel; -165 at espnbet; -175 at betmgm
   - Context: batter season xwOBA 0.333, last 7 xwOBA 0.272, pitcher season xwOBA allowed 0.245, pitcher split xwOBA allowed 0.218

7. **Willy Adames** — SF vs TB, batting 6 vs Griffin Jax (R)
   - Best price: **-150** at espnbet | Available books: **6**
   - Model: **3.8%** | Best implied: **60.0%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -152 at draftkings; -157 at caesars; -159 at bovada; -160 at betmgm; -165 at fanduel
   - Context: batter season xwOBA 0.326, last 7 xwOBA 0.144, pitcher season xwOBA allowed 0.245, pitcher split xwOBA allowed 0.218

8. **Patrick Bailey** — SF vs TB, batting 9 vs Griffin Jax (R)
   - Best price: **-120** at fanduel | Available books: **6**
   - Model: **1.9%** | Best implied: **54.5%**
   - Quality: `complete_matchup` | batter stand S / matchup side L
   - Other prices: -125 at bovada; -127 at caesars; -127 at draftkings; -130 at espnbet; -135 at betmgm
   - Context: batter season xwOBA 0.291, last 7 xwOBA 0.372, pitcher season xwOBA allowed 0.245, pitcher split xwOBA allowed 0.276

9. **Brent Rooker** — ATH vs CLE, batting 4 vs Slade Cecconi (R)
   - Best price: **-220** at espnbet | Available books: **5**
   - Model: **16.2%** | Best implied: **68.8%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -230 at fanduel; -235 at caesars; -235 at betmgm; -238 at bovada
   - Context: batter season xwOBA 0.349, last 7 xwOBA 0.261, pitcher season xwOBA allowed 0.340, pitcher split xwOBA allowed 0.354

10. **Drew Gilbert** — SF vs TB, batting 8 vs Griffin Jax (R)
   - Best price: **-130** at espnbet | Available books: **6**
   - Model: **4.4%** | Best implied: **56.5%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -133 at draftkings; -135 at bovada; -136 at caesars; -140 at fanduel; -155 at betmgm
   - Context: batter season xwOBA 0.237, last 7 xwOBA 0.233, pitcher season xwOBA allowed 0.245, pitcher split xwOBA allowed 0.276

