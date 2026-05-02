import { useState } from 'react'
import { getTeamLogoUrl } from '../lib/teamLogos'

export default function TeamBadge({ team }: { team?: string | null }) {
  const label = team?.trim().toUpperCase() || 'TBD'
  const logoUrl = getTeamLogoUrl(label)
  const [hasLogoError, setHasLogoError] = useState(false)

  return (
    <span className="team-badge">
      {logoUrl && !hasLogoError ? (
        <img
          className="team-badge-logo"
          src={logoUrl}
          alt={`${label} logo`}
          onError={() => setHasLogoError(true)}
        />
      ) : null}
      <span className="team-badge-label">{label}</span>
    </span>
  )
}
