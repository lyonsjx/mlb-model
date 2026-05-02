# Daily Batter Hit Card — 2026-04-26

This report ranks batter over 0.5 hit props by model edge.

**Important:** This is a screening report, not betting advice. Large edges should be checked manually, especially when the data-quality flag is not `complete_matchup`.

## Run QA

- Matched odds rows: **292**
- Unique player/market rows shown on card: **60**
- Sportsbooks represented: **6**
- Unique rows with model edge >= 3.0%: **9**
- Complete-matchup positive edges: **9**
- Flagged positive edges: **0**
- Max model edge shown: **11.7%**
- Event matchup validation: **passed**
- Rows failing event matchup validation in final report: **0**
- Dated SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/sgo_odds_quality_2026-04-26.md`
- Latest SGO quality report: `/Users/jameslyons/projects/mlb-model/reports/latest_sgo_odds_quality.md`

## Best Complete-Matchup Edges

These are the cleaner rows where the key batter and pitcher context fields are present.

1. **Brenton Doyle** — COL vs NYM, batting 9 vs Nolan McLean (R)
   - Best price: **+103** at draftkings | Available books: **2**
   - Model: **61.0%** | Best implied: **49.3%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -125 at fanduel
   - Context: batter season xwOBA 0.298, last 7 xwOBA 0.187, pitcher season xwOBA allowed 0.283, pitcher split xwOBA allowed 0.287

2. **Ezequiel Tovar** — COL vs NYM, batting 7 vs Nolan McLean (R)
   - Best price: **-120** at fanduel | Available books: **3**
   - Model: **61.9%** | Best implied: **54.5%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -121 at draftkings; -140 at espnbet
   - Context: batter season xwOBA 0.315, last 7 xwOBA 0.274, pitcher season xwOBA allowed 0.283, pitcher split xwOBA allowed 0.287

3. **Marcus Semien** — NYM vs COL, batting 5 vs Jose Quintana (L)
   - Best price: **-165** at fanduel | Available books: **2**
   - Model: **69.0%** | Best implied: **62.3%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -165 at espnbet
   - Context: batter season xwOBA 0.308, last 7 xwOBA 0.392, pitcher season xwOBA allowed 0.353, pitcher split xwOBA allowed 0.361

4. **Heliot Ramos** — SF vs MIA, batting 6 vs Max Meyer (R)
   - Best price: **-190** at betmgm | Available books: **6**
   - Model: **72.2%** | Best implied: **65.5%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -200 at espnbet; -218 at caesars; -220 at fanduel; -222 at bovada; -256 at draftkings
   - Context: batter season xwOBA 0.321, last 7 xwOBA 0.431, pitcher season xwOBA allowed 0.326, pitcher split xwOBA allowed 0.305

5. **Kyle Tucker** — LAD vs CHC, batting 5 vs Shota Imanaga (L)
   - Best price: **-156** at bovada | Available books: **6**
   - Model: **67.5%** | Best implied: **60.9%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -160 at fanduel; -160 at betmgm; -161 at draftkings; -164 at caesars; -165 at espnbet
   - Context: batter season xwOBA 0.364, last 7 xwOBA 0.306, pitcher season xwOBA allowed 0.308, pitcher split xwOBA allowed 0.281

6. **Rafael Devers** — SF vs MIA, batting 5 vs Max Meyer (R)
   - Best price: **-160** at betmgm | Available books: **6**
   - Model: **67.7%** | Best implied: **61.5%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -165 at espnbet; -169 at bovada; -170 at caesars; -175 at draftkings; -175 at fanduel
   - Context: batter season xwOBA 0.360, last 7 xwOBA 0.373, pitcher season xwOBA allowed 0.326, pitcher split xwOBA allowed 0.352

7. **Otto Lopez** — MIA vs SF, batting 3 vs Landen Roupp (R)
   - Best price: **-235** at betmgm | Available books: **1**
   - Model: **74.7%** | Best implied: **70.1%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: None
   - Context: batter season xwOBA 0.325, last 7 xwOBA 0.278, pitcher season xwOBA allowed 0.319, pitcher split xwOBA allowed 0.301

8. **Luis Arraez** — SF vs MIA, batting 3 vs Max Meyer (R)
   - Best price: **-277** at draftkings | Available books: **1**
   - Model: **77.2%** | Best implied: **73.5%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: None
   - Context: batter season xwOBA 0.304, last 7 xwOBA 0.503, pitcher season xwOBA allowed 0.326, pitcher split xwOBA allowed 0.352

9. **Juan Soto** — NYM vs COL, batting 2 vs Jose Quintana (L)
   - Best price: **-210** at fanduel | Available books: **2**
   - Model: **71.3%** | Best implied: **67.7%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -220 at espnbet
   - Context: batter season xwOBA 0.423, last 7 xwOBA 0.410, pitcher season xwOBA allowed 0.353, pitcher split xwOBA allowed 0.303


## High Edge but Flagged

These rows have positive edge, but at least one key batter/pitcher feature is missing. Treat them as lower confidence.

No rows found.

## Most Overpriced by Model

These props have the largest negative model edge in the current odds file.

1. **Michael Busch** — CHC vs LAD, batting 6 vs Justin Wrobleski (L)
   - Best price: **-165** at espnbet | Available books: **6**
   - Model: **23.3%** | Best implied: **62.3%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -172 at bovada; -175 at fanduel; -177 at draftkings; -182 at caesars; -185 at betmgm
   - Context: batter season xwOBA 0.360, last 7 xwOBA 0.421, pitcher season xwOBA allowed 0.267, pitcher split xwOBA allowed 0.305

2. **Lane Thomas** — KC vs LAA, batting 1 vs Reid Detmers (L)
   - Best price: **-165** at espnbet | Available books: **6**
   - Model: **25.6%** | Best implied: **62.3%**
   - Quality: `missing_pitcher_split` | batter stand R / matchup side R
   - Other prices: -195 at fanduel; -196 at bovada; -197 at caesars; -199 at draftkings; -200 at betmgm
   - Context: batter season xwOBA 0.234, last 7 xwOBA 0.223, pitcher season xwOBA allowed 0.273, pitcher split xwOBA allowed N/A

3. **Carter Jensen** — KC vs LAA, batting 6 vs Reid Detmers (L)
   - Best price: **-155** at betmgm | Available books: **6**
   - Model: **25.0%** | Best implied: **60.8%**
   - Quality: `missing_pitcher_split` | batter stand L / matchup side L
   - Other prices: -164 at bovada; -165 at espnbet; -168 at draftkings; -170 at caesars; -175 at fanduel
   - Context: batter season xwOBA 0.427, last 7 xwOBA 0.440, pitcher season xwOBA allowed 0.273, pitcher split xwOBA allowed N/A

4. **Nick Loftin** — KC vs LAA, batting 7 vs Reid Detmers (L)
   - Best price: **-140** at espnbet | Available books: **6**
   - Model: **22.7%** | Best implied: **58.3%**
   - Quality: `missing_pitcher_split` | batter stand R / matchup side R
   - Other prices: -164 at bovada; -164 at caesars; -164 at draftkings; -165 at betmgm; -165 at fanduel
   - Context: batter season xwOBA 0.274, last 7 xwOBA 0.204, pitcher season xwOBA allowed 0.273, pitcher split xwOBA allowed N/A

5. **Miguel Rojas** — LAD vs CHC, batting 6 vs Shota Imanaga (L)
   - Best price: **-156** at bovada | Available books: **6**
   - Model: **29.8%** | Best implied: **60.9%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -165 at espnbet; -175 at fanduel; -179 at caesars; -184 at draftkings; -190 at betmgm
   - Context: batter season xwOBA 0.300, last 7 xwOBA 0.288, pitcher season xwOBA allowed 0.308, pitcher split xwOBA allowed 0.318

6. **Michael Massey** — KC vs LAA, batting 9 vs Reid Detmers (L)
   - Best price: **-121** at caesars | Available books: **6**
   - Model: **23.9%** | Best implied: **54.8%**
   - Quality: `missing_pitcher_split` | batter stand L / matchup side L
   - Other prices: -130 at espnbet; -135 at betmgm; -135 at bovada; -144 at draftkings; -145 at fanduel
   - Context: batter season xwOBA 0.250, last 7 xwOBA 0.352, pitcher season xwOBA allowed 0.273, pitcher split xwOBA allowed N/A

7. **Isaac Collins** — KC vs LAA, batting 8 vs Reid Detmers (L)
   - Best price: **-130** at betmgm | Available books: **6**
   - Model: **26.0%** | Best implied: **56.5%**
   - Quality: `missing_pitcher_split` | batter stand S / matchup side R
   - Other prices: -139 at bovada; -140 at espnbet; -143 at draftkings; -145 at caesars; -150 at fanduel
   - Context: batter season xwOBA 0.312, last 7 xwOBA 0.351, pitcher season xwOBA allowed 0.273, pitcher split xwOBA allowed N/A

8. **Salvador Perez** — KC vs LAA, batting 4 vs Reid Detmers (L)
   - Best price: **-200** at betmgm | Available books: **4**
   - Model: **39.1%** | Best implied: **66.7%**
   - Quality: `missing_pitcher_split` | batter stand R / matchup side R
   - Other prices: -200 at espnbet; -217 at bovada; -230 at draftkings
   - Context: batter season xwOBA 0.357, last 7 xwOBA 0.259, pitcher season xwOBA allowed 0.273, pitcher split xwOBA allowed N/A

9. **Andy Pages** — LAD vs CHC, batting 4 vs Shota Imanaga (L)
   - Best price: **-200** at espnbet | Available books: **6**
   - Model: **39.7%** | Best implied: **66.7%**
   - Quality: `complete_matchup` | batter stand R / matchup side R
   - Other prices: -200 at betmgm; -208 at bovada; -213 at caesars; -214 at draftkings; -220 at fanduel
   - Context: batter season xwOBA 0.307, last 7 xwOBA 0.256, pitcher season xwOBA allowed 0.308, pitcher split xwOBA allowed 0.318

10. **Hyeseong Kim** — LAD vs CHC, batting 9 vs Shota Imanaga (L)
   - Best price: **-115** at draftkings | Available books: **6**
   - Model: **27.1%** | Best implied: **53.5%**
   - Quality: `complete_matchup` | batter stand L / matchup side L
   - Other prices: -119 at bovada; -120 at fanduel; -124 at caesars; -130 at espnbet; -130 at betmgm
   - Context: batter season xwOBA 0.237, last 7 xwOBA 0.231, pitcher season xwOBA allowed 0.308, pitcher split xwOBA allowed 0.281

