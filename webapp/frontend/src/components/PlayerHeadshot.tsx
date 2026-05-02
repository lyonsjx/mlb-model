import { useState } from 'react'
import { getPlayerHeadshotUrl } from '../lib/playerHeadshots'

function initialsForName(name?: string | null) {
  const parts = (name ?? '')
    .trim()
    .split(/\s+/)
    .filter(Boolean)

  if (!parts.length) {
    return 'MLB'
  }

  return parts
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('')
}

export default function PlayerHeadshot({
  playerId,
  name,
  size = 'md',
}: {
  playerId?: string | number | null
  name?: string | null
  size?: 'sm' | 'md' | 'lg'
}) {
  const [hasImageError, setHasImageError] = useState(false)
  const [isLoaded, setIsLoaded] = useState(false)
  const imageUrl = getPlayerHeadshotUrl(playerId)
  const className = `player-headshot player-headshot-${size}${imageUrl && !isLoaded ? ' is-loading' : ''}`

  if (imageUrl && !hasImageError) {
    return (
      <span className={className}>
        <img
          src={imageUrl}
          alt={`${name ?? 'Player'} headshot`}
          onLoad={() => setIsLoaded(true)}
          onError={() => setHasImageError(true)}
        />
      </span>
    )
  }

  return <span className={`${className} player-headshot-fallback`}>{initialsForName(name)}</span>
}
