import type { PickRow } from '../types/dashboard'

export function getPickConfidence(pick: PickRow) {
  const edge = pick.model_edge_pct ?? 0
  const probability = pick.blended_hit_probability_pct ?? pick.calibrated_hit_probability_pct ?? 0
  const quality = String(pick.data_quality_flag ?? '')

  if (quality && quality !== 'complete_matchup' && quality !== 'missing_pitcher_split') {
    return {
      label: 'Data Risk',
      className: 'pill-red',
      description: 'Strong edge, but the matchup data needs manual review.',
    }
  }

  if (edge >= 8 && probability >= 58) {
    return {
      label: 'Strong',
      className: 'pill-green',
      description: 'High blended edge with a strong blended hit probability.',
    }
  }

  if (edge >= 5) {
    return {
      label: 'Watch',
      className: 'pill-amber',
      description: 'Positive blended edge that may be price sensitive.',
    }
  }

  return {
    label: 'Price Sensitive',
    className: 'pill-blue',
    description: 'Small edge; odds movement can change the case quickly.',
  }
}
