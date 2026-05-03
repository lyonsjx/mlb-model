import { useState } from 'react'
import { BarChart3, CircleDollarSign, ReceiptText, TrendingUp } from 'lucide-react'
import BetDetailDrawer from '../components/BetDetailDrawer'
import EmptyState from '../components/EmptyState'
import MetricCard from '../components/MetricCard'
import PlayerIdentity from '../components/PlayerIdentity'
import TeamBadge from '../components/TeamBadge'
import { formatCurrency, formatOdds, formatPercent } from '../lib/formatters'
import type { PerformanceBetDetail, PerformanceGroupRow, PerformancePayload } from '../types/dashboard'

function groupLabel(value?: string | null) {
  if (!value) return 'Untracked'
  return value
    .split(/[_\s-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ')
}

function PerformanceTable({ title, rows }: { title: string; rows: PerformanceGroupRow[] }) {
  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>{title}</h2>
          <p>Settled bet performance grouped for quick pattern review.</p>
        </div>
      </div>
      {rows.length ? (
        <div className="table-card compact-table-card">
          <table>
            <thead>
              <tr>
                <th>Group</th>
                <th>Bets</th>
                <th>Win Rate</th>
                <th>Stake</th>
                <th>P/L</th>
                <th>ROI</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={`${title}-${row.group}`}>
                  <td data-label="Group">{row.group ?? 'N/A'}</td>
                  <td data-label="Bets">{row.settled_bets}/{row.bets}</td>
                  <td data-label="Win Rate">{formatPercent(row.win_rate_pct)}</td>
                  <td data-label="Stake">{formatCurrency(row.stake_dollars)}</td>
                  <td data-label="P/L">{formatCurrency(row.profit_loss_dollars)}</td>
                  <td data-label="ROI">{formatPercent(row.roi_pct)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState title="No settled data yet" body="Settled bets will populate this performance view." />
      )}
    </section>
  )
}

function StrategyTable({ rows }: { rows: PerformanceGroupRow[] }) {
  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h2>By Strategy</h2>
          <p>Track whether Balanced, Selective, Aggressive, Custom, manual, or watchlist bets are actually winning.</p>
        </div>
      </div>
      {rows.length ? (
        <div className="table-card compact-table-card">
          <table>
            <thead>
              <tr>
                <th>Strategy</th>
                <th>Bets</th>
                <th>Win Rate</th>
                <th>Stake</th>
                <th>P/L</th>
                <th>ROI</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={`strategy-${row.group}`}>
                  <td data-label="Strategy">{groupLabel(row.group)}</td>
                  <td data-label="Bets">{row.settled_bets}/{row.bets}</td>
                  <td data-label="Win Rate">{formatPercent(row.win_rate_pct)}</td>
                  <td data-label="Stake">{formatCurrency(row.stake_dollars)}</td>
                  <td data-label="P/L">{formatCurrency(row.profit_loss_dollars)}</td>
                  <td data-label="ROI">{formatPercent(row.roi_pct)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState title="No strategy data yet" body="Newly logged bets will carry a strategy tag automatically." />
      )}
    </section>
  )
}

export default function PerformancePage({ performance }: { performance: PerformancePayload | null }) {
  const [selectedBet, setSelectedBet] = useState<PerformanceBetDetail | null>(null)
  const summary = performance?.summary

  return (
    <>
      <section className="metric-grid">
        <MetricCard label="Logged Bets" value={summary?.logged_bets ?? 0} icon={<ReceiptText size={22} />} tone="neutral" />
        <MetricCard label="Settled P/L" value={formatCurrency(summary?.settled_profit_loss)} icon={<TrendingUp size={22} />} tone={(summary?.settled_profit_loss ?? 0) >= 0 ? 'green' : 'red'} />
        <MetricCard label="Settled ROI" value={formatPercent(summary?.settled_roi_pct)} icon={<BarChart3 size={22} />} tone={(summary?.settled_roi_pct ?? 0) >= 0 ? 'green' : 'red'} />
        <MetricCard label="Pending Exposure" value={formatCurrency(summary?.pending_exposure)} icon={<CircleDollarSign size={22} />} tone="amber" />
      </section>

      <section className="content-grid three-column">
        <StrategyTable rows={performance?.by_strategy ?? []} />
        <PerformanceTable title="By Sportsbook" rows={performance?.by_book ?? []} />
        <PerformanceTable title="By Team" rows={performance?.by_team ?? []} />
        <PerformanceTable title="By Day" rows={performance?.by_day ?? []} />
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Bet Result Audit</h2>
            <p>Tap a bet to inspect model context, result, stake, and P/L.</p>
          </div>
        </div>
        {performance?.bet_details?.length ? (
          <div className="table-card">
            <table>
              <thead>
                <tr>
                  <th>Batter</th>
                  <th>Team</th>
                  <th>Book</th>
                  <th>Odds</th>
                  <th>Status</th>
                  <th>Result</th>
                  <th>P/L</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {performance.bet_details.map((bet) => (
                  <tr key={`${bet.row_index}-${bet.batter_name}`}>
                    <td data-label="Batter"><PlayerIdentity playerId={bet.batter_id} name={bet.batter_name} /></td>
                    <td data-label="Team"><TeamBadge team={bet.team} /></td>
                    <td data-label="Book">{bet.sportsbook}</td>
                    <td data-label="Odds">{formatOdds(Number(bet.american_odds))}</td>
                    <td data-label="Status">{bet.status}</td>
                    <td data-label="Result">{bet.result}</td>
                    <td data-label="P/L">{formatCurrency(Number(bet.profit_loss_dollars))}</td>
                    <td data-label="Details">
                      <button className="secondary-button compact-button" onClick={() => setSelectedBet(bet)}>
                        Open
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState title="No bet audit rows yet" body="Add and settle bets to build result details." />
        )}
      </section>
      <BetDetailDrawer bet={selectedBet} onClose={() => setSelectedBet(null)} />
    </>
  )
}
