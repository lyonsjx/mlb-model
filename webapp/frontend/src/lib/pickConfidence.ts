import type { PickRow } from '../types/dashboard'

export function getPickConfidence(pick: PickRow) {
  const edge = pick.model_edge_pct ?? 0
  const probability = pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct ?? 0
  const quality = String(pick.data_quality_flag ?? '')

  if (quality && quality !== 'complete_matchup' && quality !== 'missing_pitcher_split') {
    return {
      label: 'Data Risk',
      className: 'pill-red',
      description: 'Promising edge, but the matchup data needs manual review.',
    }
  }

  if (edge >= 2.5 && probability >= 58) {
    return {
      label: 'Strong',
      className: 'pill-green',
      description: 'High blended edge with a strong blended hit probability.',
    }
  }

  if (edge >= 1 && probability >= 58) {
    return {
      label: 'Watch',
      className: 'pill-amber',
      description: 'Useful edge, but not quite an auto-pick.',
    }
  }

  return {
    label: 'Price Sensitive',
    className: 'pill-blue',
    description: 'Small edge; odds movement can change the case quickly.',
  }
}
