import { NavLink, Outlet } from 'react-router-dom'
import { useDashboard } from '../api/queries'
import { Icon, type IconName } from './Icon'
import { StopControl } from './StopControl'
import { ToastHost } from './ToastHost'

const navItems: Array<{ to: string; label: string; icon: IconName; end?: boolean }> = [
  { to: '/', label: 'Dashboard', icon: 'dashboard', end: true },
  { to: '/assessments', label: 'Assessments', icon: 'shield' },
  { to: '/findings', label: 'Findings', icon: 'findings' },
  { to: '/evidence', label: 'Evidence Vault', icon: 'evidence' },
  { to: '/runs', label: 'Runs', icon: 'runs' },
  { to: '/reports', label: 'Reports', icon: 'reports' },
  { to: '/audit', label: 'Audit log', icon: 'audit' },
  { to: '/system', label: 'System', icon: 'system' },
]

export function Shell() {
  const dashboard = useDashboard()
  const counts = dashboard.data?.counts
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <aside className="nav-rail">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            <Icon name="target" size={20} />
          </span>
          <span>
            <strong>SCOPEX</strong>
            <small>Assess · Observe · Verify</small>
          </span>
        </div>
        <nav aria-label="Primary">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
            >
              <Icon name={item.icon} size={17} />
              <span>{item.label}</span>
              {item.to === '/findings' && counts ? (
                <span className="nav-count">{counts.total_findings}</span>
              ) : null}
            </NavLink>
          ))}
        </nav>
        <div className="nav-footer">
          <span className="local-badge">
            <Icon name="lock" size={12} /> Local only
          </span>
          <span className="nav-version">v{dashboard.data ? '1.0.0' : '—'} · loopback</span>
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <div className="topbar-context">
            <span className="dot-live" aria-hidden="true" />
            <span>Local workstation</span>
            <span className="muted-sep">/</span>
            <span className="topbar-meta">Authorized assessments only</span>
          </div>
          <StopControl />
        </header>
        {dashboard.data?.stop_engaged ? (
          <div className="global-banner" role="alert">
            <Icon name="alert" size={16} />
            <strong>Global stop is engaged.</strong>
            <span>No new runs can start until the stop is cleared.</span>
          </div>
        ) : null}
        <main id="main" className="content">
          <Outlet />
        </main>
      </div>
      <ToastHost />
    </div>
  )
}
