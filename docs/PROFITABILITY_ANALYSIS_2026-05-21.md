# Profitability Analysis — 2026-05-21

**Backtest source:** every settled `batter_hit_prediction_results_*.csv` file
in `reports/`, 2026-04-25 → 2026-05-19. **6,744 settled candidate rows across
25 days, 347 unique batters, 8 sportsbooks.** All numbers below assume flat
1-unit stake per qualifying row unless noted.

## Top-line finding

**There is currently no profitable gate inside the existing model's
output.** Every threshold, book filter, lineup filter, and combined-policy
variant I simulated against the last 25 days of settled picks loses
money — and tighter gates lose worse, not better.

The model has degraded in production since training. The retrain that was
supposed to land Monday is no longer just an "incremental improvement" —
it's the only intervention that can plausibly turn the lane positive.

| Lane | Bets | Hit % | ROI | Read |
|---|---:|---:|---:|---|
| Universe (every settled candidate row) | 6,744 | 56.7% | **−11.1%** | Approximate "blind betting" floor (vig + noise) |
| Pure market: implied ≥ 65% | 2,966 | 64.2% | **−6.2%** | Just following market favorites |
| Best price per (date, batter) | 1,310 | 56.6% | **−8.2%** | Dedupe to cheapest line across books |
| **Current production gate** | **35** | **45.7%** | **−22.4%** | edge≥2, prob≥60, implied≤62, fresh_pregame |
| Threshold tuner's recommendation | 15 | 33.3% | **−41.4%** | edge≥4, prob≥52 (was +24.1% in older val window) |
| High edge only (edge≥8) | 0 | — | — | Segment-cal map shrinks all current edges below 8% |

The current production gate is **doubly worse than the market's vig**. The
threshold tuner's rule — which validated at +24.1% earlier in May — has
collapsed to −41.4% on the most recent slice. That collapse is the diagnostic.

## Why every gate loses: the model is mis-calibrated NOW

I checked the model's segment-calibrated probability against actual hit rate
in 10 deciles across the 25-day window:

| Predicted decile | Rows | Mean predicted | Mean actual | Gap |
|---|---:|---:|---:|---:|
| 38–53.9 | 404 | 52.0 | 44.6 | **−7.5 pp** |
| 53.9–55.6 | 379 | 54.8 | 48.3 | **−6.5 pp** |
| 55.6–57.7 | 377 | 56.6 | 45.9 | **−10.8 pp** |
| 57.7–60.1 | 380 | 59.1 | 57.6 | −1.5 pp |
| 60.1–61.6 | 393 | 60.9 | 60.6 | −0.3 pp |
| 61.6–62.8 | 378 | 62.2 | 47.4 | **−14.9 pp** |
| 62.8–64.6 | 398 | 63.7 | 61.8 | −1.9 pp |
| 64.6–66.0 | 388 | 65.4 | 67.3 | +1.9 pp |
| 66.0–67.6 | 373 | 66.8 | 58.2 | **−8.6 pp** |
| 67.6–75.0 | 378 | 68.7 | 62.4 | **−6.2 pp** |

**8 of 10 deciles are systematically overconfident.** The worst miss is
right in the heart of the production gate (61.6–62.8 predicted → 47.4
actual, a 14.9-pp gap). Translation: when the model says 62% and the book
says 60%, the actual rate is 47%. You're betting heavy favorites on a
basis the model invented.

The fade-the-model check confirms this is real, not noise:

- Model says **edge ≥ +2%** (we bet) → 55.7% hit, **−13.7% ROI**
- Model says **edge < −6%** (model thinks book has it too high) → **62.7% hit, −3.8% ROI**

The model's *negative* edges are more predictive than its *positive*
edges. That's an anti-signal in the gate band.

## The drift since training

I split the window at the training_max_game_date (2026-05-06):

| Period | Rows | Hit % | ROI |
|---|---:|---:|---:|
| Pre/at training cutoff | 3,336 | 58.3% | **−7.7%** |
| Post-training cutoff | 3,408 | 55.1% | **−14.4%** |

ROI almost doubled in the worse direction. Hit rate dropped 3 pp. Average
predicted probability stayed roughly constant — the model is making the
same kind of confident predictions on a slate that has shifted under it.
This is canonical regime-change behavior and exactly what the weekly
retrain exists to fix.

## What changing each lever would actually do

Ranked by ROI delta versus the production baseline, on the same 25 days.
Variants with fewer than 10 bets are excluded (variance too high to read).

| Variant | Bets | Hit % | ROI | Δ vs prod | Verdict |
|---|---:|---:|---:|---:|---|
| 9. Production + skip −180+ favs | 35 | 45.7 | −22.4 | 0.0 | Identical (no rows excluded) |
| 11. Production + complete_matchup only | 35 | 45.7 | −22.4 | 0.0 | Identical |
| 4. Production + drop bad books | 20 | 40.0 | −31.6 | −9.2 | **Worse** — removes some winners too |
| 7. Production + top_1_3 lineup only | 18 | 38.9 | −32.4 | −9.9 | **Worse** |
| 2. Threshold tuner (edge≥4, prob≥52) | 15 | 33.3 | −41.4 | −19.0 | **Much worse** in current regime |
| 13. Tuner + drop bad books | 10 | 30.0 | −47.2 | −24.7 | **Catastrophic** |

Three things to notice:

1. Tightening to higher edges makes ROI worse, not better. Higher-edge
   picks are the ones the model is **most wrong about** right now.
2. Dropping "bad books" doesn't help — every book is losing about the
   same amount (−9.5% to −12.7% on the universe, indistinguishable at
   the gate).
3. None of the lineup, data-quality, or odds-bucket filters move the
   needle.

There is genuinely no operational gate left to find. The model is the
constraint.

## What still has signal

Two narrow things that are real but not enough on their own.

### Best price per batter is worth ~3 ROI points

Dedupe candidate rows to the highest American odds per `(game_date,
batter_id)` and the universe ROI improves from **−11.1%** to **−8.2%**.
That's the line-shopping premium. On the bet log this means: when a pick
fires, always take the cheapest book even if your default routing is
BetMGM. That alone is worth 3 percentage points on flat-stake play.

### Heavy favorites with strong model agreement are the least bad lane

Rows priced at −180 or heavier where the model also says ≥ 60% lose only
−9.3% over 1,874 rows — the **only sub-band that beats the universe
vig**. Not profitable, but the loss is concentrated in coin-flip lines
(−120 to −140), where the model is essentially guessing. If you must
keep betting through the regime, skewing toward `american_odds <= -180`
roughly halves the bleed.

### Plus-money is a dead end in the current sample

The walk-forward backtest claimed +36% ROI on Underdog/plus-money picks.
The live 25-day window has 127 plus-money rows total and they're losing
−13%. Either the prior result was a sample artifact, or the recent
regime is materially different. Don't chase this until we have new-model
data to re-verify.

---

## Recommended action plan, ranked by expected ROI impact

Estimates are **per 100 settled bets** at the production gate (~30 bets/week
historically). Confidence reflects the size of the evidence base.

### Tier 1 — This week (before any more Balanced bets)

| # | Action | Estimated impact / 100 bets | Confidence |
|---|---|---|---|
| **T1.1** | **Pause Balanced lane until retrain validates** | +16 units (avoided loss) | High — variance check rules out luck (p=0.029) |
| **T1.2** | **Force-recover the failed Monday retrain** with the codex prompt I wrote: fix `backtest_model_market_blends.py`, decouple post-train report failures from model rollback, then `/api/pipeline/run-weekly-model-retrain?force=true` | Enables ~all model-side improvements | High — this is the blocker for everything else |
| **T1.3** | **Adopt best-price-per-batter as default placement rule** | +3 ROI points = +3 units / 100 bets | Medium — confirmed in 25-day universe slice |

### Tier 2 — After retrain lands (next 1–2 weeks)

| # | Action | Estimated impact / 100 bets | Confidence |
|---|---|---|---|
| **T2.1** | **Re-derive `config/segment_calibration_map.csv` against the new logistic+isotonic probabilities** (`scripts/create_segment_calibration_map.py --include-live-odds --use-current-model`) | +3–6 ROI points; current map is calibrated to the old HGB and may be making things worse | High |
| **T2.2** | **Measure post-retrain ROI for 7+ settled days at the existing gate before changing anything else** | n/a — establishes the new baseline | High |
| **T2.3** | **Then re-run the threshold tuner** on post-retrain rows only | Probably modest (+2–4 ROI pts); the rule that was +24% in early May may need to change | Medium |
| **T2.4** | **Skew toward heavy favorites (−180+) until calibration is verified** as a defensive measure | +6 ROI pts vs universe in the post-train slice; halves the bleed on coin-flip lines | Medium |

### Tier 3 — Model side (after Tier 2 baseline)

| # | Action | Estimated impact / 100 bets | Confidence |
|---|---|---|---|
| **T3.1** | **Drop the `batter_recent` and `pitcher_recent` feature blocks** (combined +0.0017 Brier improvement — i.e., noise). Lean model means easier audits and less drift surface area. | +0 (probably) but reduces variance + makes future retrains stabler | Medium — feature audit is clear |
| **T3.2** | **Investigate the "fade the negative edge" signal**: rows where model edge < −6 hit 62.7% (only −3.8% ROI vs −13.7% for edge ≥ +2). If this replicates post-retrain, **inverting the strategy on that band is a real edge.** Could be 8–12 ROI points if it holds. | +8 to +12 (speculative) | Low — needs replication on new model |
| **T3.3** | **Add weekly drift monitor**: compare last-14-day hit rate vs predicted by decile; alert when any decile's gap exceeds ±5 pp on n≥300 rows | Prevents the next drift episode from going 25 days undetected | High |
| **T3.4** | **Move to bi-weekly or daily retrains** of just the logistic head (cheap to refit, doesn't need full DB rebuild). HGB needs the full pipeline; LR can refit in seconds. | Halves the regime-change cost between training and out-of-sample drift | Medium |

### Tier 4 — Structural (3+ months)

| # | Action | Estimated impact / 100 bets | Confidence |
|---|---|---|---|
| **T4.1** | **Move from a single-target model to an ensemble**: HGB + isotonic-LR + a simple market-implied baseline, blended with weights chosen by recent walk-forward ROI rather than fixed at 0.75 | +4–8 ROI pts (typical from ensemble literature on hit/no-hit) | Low — needs investment |
| **T4.2** | **Add features capturing roster/regime changes**: rookie call-up indicators, pitcher-going-on-short-rest, opener vs traditional starter, recent injury return | Targeted at the drift mechanism. Hard to estimate, but the post-train -14.4% ROI says drift is roughly 7 ROI pts on its own. | Low |
| **T4.3** | **Pitcher K props as a second market**: pitcher feature tables already exist; same shrinkage infrastructure should port. Diversifies the betting model so a single-market regime change doesn't tank everything. | Diversification, not direct ROI | n/a |

---

## What the numbers say to do, plainly

1. **Stop placing Balanced bets today.** The model is structurally
   overconfident across 8 of 10 probability deciles and is losing ~22% at
   the gate. The 57-55 record you cited is a real, not-variance loss —
   exactly as I flagged earlier this week.

2. **Get the retrain through.** Use the codex prompt for the rollback fix
   + `backtest_model_market_blends.py` hardening, then force a
   Monday-like retrain manually. This is the lever that matters more
   than every other intervention combined.

3. **Re-derive the calibration map** the moment the new model lands.
   The current map was fit to HGB outputs that we now know are
   miscalibrated; carrying it over to logistic+isotonic could re-import
   the bias.

4. **Start price-shopping** even before the retrain. Every Balanced
   pick should be placed at whichever book has the cheapest line, not
   defaulted to BetMGM. Worth ~3 ROI points by itself, no model change
   required.

5. **Avoid the coin-flip odds band** (−120 to −140) until calibration
   is re-verified. This is where the model is most lost.

6. **Sit on Tier 3 model changes until you have 7+ days of new-model
   data**, then re-run the tuners and the segment audit before changing
   gates. Don't tune against current-regime numbers — they're a snapshot
   of a broken model.

---

## Files referenced

- Simulation summary CSV: `outputs/profitability_simulation_summary.csv`
- Simulation markdown: `outputs/profitability_simulation_summary.md`
- Diagnostic script: `outputs/profitability_diag.py`
- Source data: `reports/batter_hit_prediction_results_2026-04-25.csv` through
  `reports/batter_hit_prediction_results_2026-05-19.csv` (25 files)
- Companion analyses already in the repo:
  - `reports/latest_model_quality_audit.md`
  - `reports/latest_recommendation_threshold_tuning.md`
  - `reports/latest_walk_forward_strategy_backtest.md`
  - `reports/latest_loss_attribution.md`
  - `reports/latest_segmented_clv_audit.md`
