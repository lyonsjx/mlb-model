# Model Performance Targets

Last updated: 2026-05-04

This project is optimizing batter over 0.5 hit probabilities for screening and
bet selection. Accuracy matters, but the betting value depends more on
calibration, edge quality, and disciplined filtering.

## Current Benchmark

Latest production model snapshot:

- Model family: histogram gradient boosting
- Feature set: batter history, pitcher history, matchup splits, game context,
  and actual batting order
- Holdout accuracy: 61.46%
- Holdout Brier score: 0.2331
- Holdout log loss: 0.6585

Earlier useful benchmark:

- First expanded-history matchup model accuracy: about 58.9%
- Very first small smoke-test model accuracy: 44.79%, but that was only a
  96-row test set and is not a fair production benchmark

## Target Bands

Broad all-batter daily model:

- 58-60% accuracy: basic usable model
- 60-62% accuracy: solid, credible model
- 62-64% accuracy: very strong for this market
- 65%+ accuracy: likely only realistic for narrow filtered subsets, not broad
  daily coverage

Current realistic goal:

- Accuracy: 63% broad holdout target
- Brier score: below 0.230
- Log loss: below 0.650

## Betting Quality Targets

A model improvement should ideally improve at least one of these without making
the others materially worse:

- Better Brier score or log loss on time-based holdouts
- Better calibration in high-confidence buckets
- Positive closing-line value on logged bets
- Positive ROI across settled recommended-pick samples
- Fewer high-edge rows that are later explained by missing or stale data

## Decision Rule

Promote a model change when it:

1. Improves Brier score or log loss on time-based validation.
2. Does not create obvious calibration damage in the high-probability buckets.
3. Still works through the daily prediction and pick-generation path.
4. Passes the test suite.

Small gains are worth taking when they are stable across holdouts and do not add
fragile data dependencies.
