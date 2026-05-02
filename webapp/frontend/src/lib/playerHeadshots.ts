export function getPlayerHeadshotUrl(playerId?: string | number | null) {
  if (playerId === undefined || playerId === null) {
    return null
  }

  const normalizedId = String(playerId).trim().replace(/\.0$/, '')

  if (!/^\d+$/.test(normalizedId)) {
    return null
  }

  return `https://img.mlbstatic.com/mlb-photos/image/upload/c_thumb,g_face,w_180,h_180,q_100/v1/people/${normalizedId}/headshot/67/current`
}
