

import type { ReactNode } from 'react'
import {
  Activity,
  BookOpen,
  CalendarDays,
  LayoutDashboard,
  ReceiptText,
  Settings,
  ShieldCheck,
  TrendingUp,
  WalletCards,
} from 'lucide-react'
import BrandLogo from './BrandLogo'
import type { PageKey } from '../types/dashboard'

export default function Sidebar({
  activePage,
  onPageChange,
}: {
  activePage: PageKey
  onPageChange: (page: PageKey) => void
}) {
  const navItems: Array<{ key: PageKey; label: string; icon: ReactNode }> = [
    { key: 'overview', label: 'Overview', icon: <LayoutDashboard size={18} /> },
    { key: 'performance', label: 'Performance', icon: <TrendingUp size={18} /> },
    { key: 'recommended-picks', label: 'Recommended Picks', icon: <Activity size={18} /> },
    { key: 'todays-games', label: "Today's Games", icon: <CalendarDays size={18} /> },
    { key: 'bankroll', label: 'Bankroll', icon: <WalletCards size={18} /> },
    { key: 'bet-tracking', label: 'Bet Tracking', icon: <ReceiptText size={18} /> },
    { key: 'settings', label: 'Settings', icon: <Settings size={18} /> },
    { key: 'reports', label: 'Reports', icon: <BookOpen size={18} /> },
    { key: 'pipeline-status', label: 'Pipeline Status', icon: <ShieldCheck size={18} /> },
  ]

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="brand-icon">
          <BrandLogo size="sm" />
        </div>
        <div>
          <div className="brand-title">MLB Picks</div>
          <div className="brand-subtitle">Command Center</div>
        </div>
      </div>

      <nav className="sidebar-nav">
        {navItems.map((item) => (
          <button
            key={item.key}
            className={`nav-item ${activePage === item.key ? 'active' : ''}`}
            onClick={() => onPageChange(item.key)}
          >
            {item.icon}
            <span>{item.label}</span>
          </button>
        ))}
      </nav>
    </aside>
  )
}
