

export const TEAM_LOGO_CODE_BY_ABBREVIATION: Record<string, string> = {
  ARI: 'ari',
  AZ: 'ari',
  ATL: 'atl',
  BAL: 'bal',
  BOS: 'bos',
  CHC: 'chc',
  CIN: 'cin',
  CLE: 'cle',
  COL: 'col',
  CWS: 'cws',
  CHW: 'cws',
  DET: 'det',
  HOU: 'hou',
  KC: 'kc',
  KCR: 'kc',
  LAA: 'laa',
  ANA: 'laa',
  LAD: 'lad',
  MIA: 'mia',
  FLA: 'mia',
  MIL: 'mil',
  MIN: 'min',
  NYM: 'nym',
  NYY: 'nyy',
  ATH: 'oak',
  OAK: 'oak',
  PHI: 'phi',
  PIT: 'pit',
  SD: 'sd',
  SDP: 'sd',
  SEA: 'sea',
  SF: 'sf',
  SFG: 'sf',
  STL: 'stl',
  TB: 'tb',
  TBR: 'tb',
  TEX: 'tex',
  TOR: 'tor',
  WSH: 'wsh',
  WAS: 'wsh',
}

export function getTeamLogoUrl(team?: string | null) {
  const normalizedTeam = team?.trim().toUpperCase()

  if (!normalizedTeam) {
    return null
  }

  const logoCode = TEAM_LOGO_CODE_BY_ABBREVIATION[normalizedTeam]

  if (!logoCode) {
    return null
  }

  return `https://a.espncdn.com/i/teamlogos/mlb/500/${logoCode}.png`
}