import type { PickRadarRow, PickRow } from '../types/dashboard'

export function radarTargetToPickRow(row: PickRadarRow): PickRow {
  const pick = row as PickRadarRow & Partial<PickRow>

  return {
    ...pick,
    recommendation_tier: pick.recommendation_tier ?? 'Radar',
    strategy_mode: pick.strategy_mode ?? 'radar',
    sportsbook: pick.sportsbook ?? pick.best_book,
    american_odds: pick.american_odds ?? pick.best_odds,
    market: pick.market ?? 'over_hits',
    line: pick.line ?? 0.5,
  }
}
