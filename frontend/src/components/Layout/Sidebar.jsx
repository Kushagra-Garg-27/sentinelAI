import React, { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Files,
  FilePlus2,
  Network,
  ShieldCheck,
  Settings,
  Shield,
  LogOut,
  User,
  Cpu,
} from 'lucide-react';
import { healthCheckReady } from '../../api/client';
import { useAuth } from '../../hooks/useAuth';

const NAV_GROUPS = [
  {
    title: 'WORKSPACE',
    items: [
      { path: '/', label: 'Overview', icon: LayoutDashboard, end: true },
      { path: '/queue', label: 'Complaints', icon: Files },
      { path: '/intake', label: 'New Complaint', icon: FilePlus2 },
    ],
  },
  {
    title: 'INTELLIGENCE',
    items: [
      { path: '/graph', label: 'Network / Graph', icon: Network },
      { path: '/watchlist', label: 'Fraud Watchlist', icon: ShieldCheck },
    ],
  },
  {
    title: 'SYSTEM',
    items: [
      { path: '/architecture', label: 'System Architecture', icon: Settings },
    ],
  },
];

export function Sidebar({ collapsed }) {
  const { user, logout } = useAuth();
  const [llmStatusText, setLlmStatusText] = useState('checking model status...');

  useEffect(() => {
    let mounted = true;
    const loadModel = async () => {
      try {
        const resp = await healthCheckReady();
        const llmInfo = resp?.data?.components?.llm;
        const model = llmInfo?.model;
        if (mounted) {
          if (llmInfo?.reachable && llmInfo?.model_available === false) {
            setLlmStatusText('model not pulled');
          } else if (llmInfo?.status === 'up' && model) {
            setLlmStatusText(`${model} online`);
          } else if (model) {
            setLlmStatusText(`${model} (heuristic fallback)`);
          } else {
            setLlmStatusText('model unavailable');
          }
        }
      } catch {
        if (mounted) {
          setLlmStatusText('model unavailable');
        }
      }
    };
    loadModel();
    return () => {
      mounted = false;
    };
  }, []);

  return (
    <aside
      className={`app-sidebar ws-sidebar ${collapsed ? 'sidebar-collapsed' : ''}`}
      aria-label="Primary Navigation"
    >
      {/* Top Brand Header */}
      <div className="ws-sidebar-brand">
        <div className="ws-brand-badge" aria-hidden="true">
          <Shield size={18} strokeWidth={2} />
        </div>
        {!collapsed && (
          <div className="ws-brand-text">
            <span className="ws-brand-name">SentinelAI</span>
            <span className="ws-brand-sub">Cybercrime Intelligence</span>
          </div>
        )}
      </div>

      {/* Grouped Navigation */}
      <nav className="sidebar-nav ws-sidebar-nav">
        {NAV_GROUPS.map((group) => (
          <div key={group.title} className="ws-nav-group">
            {!collapsed && (
              <div className="sidebar-section-title ws-nav-group-label">
                <span>{group.title}</span>
              </div>
            )}
            <div className="ws-nav-group-items">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    end={Boolean(item.end)}
                    className={({ isActive }) =>
                      `sidebar-link ws-nav-link ${isActive ? 'active' : ''}`
                    }
                    title={collapsed ? item.label : undefined}
                  >
                    <span className="sidebar-link-icon ws-nav-icon">
                      <Icon size={18} strokeWidth={1.85} />
                    </span>
                    {!collapsed && (
                      <span className="sidebar-link-label">{item.label}</span>
                    )}
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Bottom Engine Note & Analyst Identity */}
      <div className="ws-sidebar-bottom">
        {!collapsed && (
          <div className="sidebar-footer-card ws-engine-note">
            <div className="footer-card-header">
              <Cpu size={14} strokeWidth={1.9} />
              <span>Local Pipeline</span>
            </div>
            <p className="footer-card-text">
              LangGraph workstation · {llmStatusText}
            </p>
          </div>
        )}

        {user && (
          <div className="ws-sidebar-user">
            <div className="ws-user-identity">
              <div className="ws-user-avatar" aria-hidden="true">
                <User size={15} strokeWidth={1.9} />
              </div>
              {!collapsed && (
                <div className="ws-user-meta">
                  <span className="ws-user-name" title={user.email}>
                    {user.name || user.email}
                  </span>
                  <span className="ws-user-role">
                    {(user.role || 'analyst').toUpperCase()}
                  </span>
                </div>
              )}
            </div>
            <button
              type="button"
              className="ws-sidebar-logout"
              onClick={logout}
              title="Sign out of SentinelAI"
              aria-label="Sign out"
            >
              <LogOut size={15} strokeWidth={1.9} />
              {!collapsed && <span>Sign out</span>}
            </button>
          </div>
        )}
      </div>
    </aside>
  );
}

export default Sidebar;
