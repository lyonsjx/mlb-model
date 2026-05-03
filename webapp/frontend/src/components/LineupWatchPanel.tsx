import { BellRing } from 'lucide-react'
import TeamBadge from './TeamBadge'
import { formatTime } from '../lib/formatters'
import type { LineupWatchPayload } from '../types/dashboard'

function priorityClass(priority?: string) {
  if (priority === 'High' || priority === 'Review') {
    return 'status-badge danger'
  }
  if (priority === 'Medium') {
    return 'status-badge warn'
  }
  if (priority === 'Complete') {
    return 'status-badge ok'
  }
  return 'status-badge'
}

export default function LineupWatchPanel({
  lineupWatch,
}: {
  lineupWatch: LineupWatchPayload | null
}) {
  const summary = lineupWatch?.summary

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>Lineup Watch</h2>
          <p>Uses first pitch times to decide which games need another lineup check.</p>
        </div>
        <span className={summary?.high_priority_games ? 'status-badge warn' : 'status-badge ok'}>
          {summary?.high_priority_games ? `${summary.high_priority_games} need attention` : 'All quiet'}
        </span>
      </div>

      <div className="mini-metric-row">
        <span>{summary?.games_monitored ?? 0} games monitored</span>
        <span>{summary?.games_ready ?? 0} ready</span>
        <span>{summary?.games_open ?? 0} still open</span>
        <span>
          <BellRing size={14} />{' '}
          {summary?.next_check_minutes ? `Next check in ${summary.next_check_minutes} min` : 'No check needed'}
        </span>
      </div>

      {lineupWatch?.rows?.length ? (
        <div className="table-card compact-table-card">
          <table>
            <thead>
              <tr>
                <th>Game</th>
                <th>First Pitch</th>
                <th>Minutes to Pitch</th>
                <th>Priority</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {lineupWatch.rows.slice(0, 8).map((row, index) => (
                <tr key={`${row.game_pk}-${index}`}>
                  <td data-label="Game">
                    <span className="team-matchup-inline">
                      <TeamBadge team={row.away_team} />
                      <span>at</span>
                      <TeamBadge team={row.home_team} />
                    </span>
                  </td>
                  <td data-label="First Pitch">{formatTime(row.first_pitch_time_utc)}</td>
                  <td data-label="Minutes to Pitch">{row.minutes_to_first_pitch ?? 'Unknown'}</td>
                  <td data-label="Priority">
                    <span className={priorityClass(row.priority)}>{row.priority ?? 'Watch'}</span>
                  </td>
                  <td data-label="Action">{row.recommended_action ?? 'No action needed'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  )
}
