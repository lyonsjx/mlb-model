import PlayerHeadshot from './PlayerHeadshot'

export default function PlayerIdentity({
  playerId,
  name,
}: {
  playerId?: string | number | null
  name?: string | null
}) {
  return (
    <span className="player-identity">
      <PlayerHeadshot playerId={playerId} name={name} size="sm" />
      <span>{name ?? 'Unknown player'}</span>
    </span>
  )
}
