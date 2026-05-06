

import { useState, type ReactNode } from 'react'
import {
  Activity,
  BookOpen,
  CalendarDays,
  LayoutDashboard,
  MoreHorizontal,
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
  const [mobileMoreOpen, setMobileMoreOpen] = useState(false)
  const navItems: Array<{ key: PageKey; label: string; mobileLabel?: string; icon: ReactNode; mobilePrimary?: boolean }> = [
    { key: 'overview', label: 'Overview', icon: <LayoutDashboard size={18} />, mobilePrimary: true },
    { key: 'performance', label: 'Performance', icon: <TrendingUp size={18} /> },
    { key: 'recommended-picks', label: 'Recommended Picks', mobileLabel: 'Picks', icon: <Activity size={18} />, mobilePrimary: true },
    { key: 'todays-games', label: "Today's Games", mobileLabel: 'Games', icon: <CalendarDays size={18} />, mobilePrimary: true },
    { key: 'bankroll', label: 'Bankroll', icon: <WalletCards size={18} />, mobilePrimary: true },
    { key: 'bet-tracking', label: 'Bet Tracking', mobileLabel: 'Bets', icon: <ReceiptText size={18} />, mobilePrimary: true },
    { key: 'settings', label: 'Settings', icon: <Settings size={18} /> },
    { key: 'reports', label: 'Reports', icon: <BookOpen size={18} /> },
    { key: 'pipeline-status', label: 'Pipeline Status', mobileLabel: 'Pipeline', icon: <ShieldCheck size={18} /> },
  ]
  const secondaryMobileItems = navItems.filter((item) => !item.mobilePrimary)
  const secondaryActiveItem = secondaryMobileItems.find((item) => item.key === activePage)

  function selectPage(page: PageKey) {
    onPageChange(page)
    setMobileMoreOpen(false)
  }

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="brand-icon">
          <BrandLogo size="sm" />
        </div>
        <div>
          <div className="brand-title">MLB Picks</div>
        </div>
      </div>

      <nav className="sidebar-nav">
        {navItems.map((item) => (
          <button
            key={item.key}
            className={[
              'nav-item',
              item.mobilePrimary ? 'mobile-primary-nav' : 'mobile-secondary-nav',
              activePage === item.key ? 'active' : '',
            ].filter(Boolean).join(' ')}
            onClick={() => selectPage(item.key)}
            type="button"
          >
            {item.icon}
            <span className="nav-label-full">{item.label}</span>
            <span className="nav-label-mobile">{item.mobileLabel ?? item.label}</span>
          </button>
        ))}
        <button
          aria-expanded={mobileMoreOpen}
          className={`nav-item mobile-more-button ${mobileMoreOpen || secondaryActiveItem ? 'active' : ''}`}
          onClick={() => setMobileMoreOpen((current) => !current)}
          type="button"
        >
          <MoreHorizontal size={18} />
          <span>{secondaryActiveItem?.mobileLabel ?? secondaryActiveItem?.label ?? 'More'}</span>
        </button>
        {mobileMoreOpen ? (
          <div className="mobile-nav-overflow">
            {secondaryMobileItems.map((item) => (
              <button
                className={`mobile-nav-overflow-item ${activePage === item.key ? 'active' : ''}`}
                key={`mobile-${item.key}`}
                onClick={() => selectPage(item.key)}
                type="button"
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            ))}
          </div>
        ) : null}
      </nav>
    </aside>
  )
}
