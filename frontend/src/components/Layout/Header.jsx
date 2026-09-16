import React, { useEffect, useState } from 'react';
import { Shield, LogOut, User } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { healthCheckReady } from '../../api/client';

export function Header({ sidebarCollapsed, onToggleSidebar }) {
  const { user, logout } = useAuth();
  const [health, setHealth] = useState(null);

  useEffect(() => {
    let mounted = true;
    const check = async () => {
      try {
        const resp = await healthCheckReady();
        if (mounted) setHealth(resp.data);
      } catch {
        if (mounted) setHealth({ status: 'offline' });
      }
    };
    check();
    const timer = setInterval(check, 30000);
    return () => {
      mounted = false;
      clearInterval(timer);
    };
  }, []);

  const isHealthy = health?.status === 'healthy';
  const isDegraded = health?.status === 'degraded';

  return (
    <header className="app-header">
      <div className="header-left">
        <button
          className="sidebar-toggle-btn"
          onClick={onToggleSidebar}
          title={sidebarCollapsed ? 'Expand navigation' : 'Collapse navigation'}
        >
          <span className="toggle-bar" />
          <span className="toggle-bar" />
          <span className="toggle-bar" />
        </button>

        <div className="header-brand">
          <div className="brand-icon-wrap">
            <Shield className="brand-icon" size={22} />
          </div>
          <div>
            <h1 className="header-title">SentinelAI</h1>
            <span className="header-subtitle">Digital Public Safety Intelligence</span>
          </div>
        </div>
      </div>

      <div className="header-right">
        <div
          className={`system-health-pill ${
            isHealthy ? 'status-healthy' : isDegraded ? 'status-degraded' : 'status-offline'
          }`}
          title={
            health?.components
              ? `DB: ${health.components.database?.status} | LLM: ${health.components.llm?.status} | Storage: ${health.components.storage?.status}`
              : 'Checking system readiness...'
          }
        >
          <span className="pulse-dot" />
          <span className="health-text">
            {isHealthy ? 'SYSTEM OPERATIONAL' : isDegraded ? 'DEGRADED (HEURISTIC)' : 'BACKEND OFFLINE'}
          </span>
        </div>

        {user && (
          <div className="user-profile-menu">
            <div className="user-avatar-badge">
              <User size={16} />
            </div>
            <div className="user-details">
              <span className="user-name">{user.name}</span>
              <span className="user-role">{user.role}</span>
            </div>
            <button
              className="btn-logout"
              onClick={logout}
              title="Sign out of SentinelAI"
            >
              <LogOut size={16} />
              <span>Logout</span>
            </button>
          </div>
        )}
      </div>
    </header>
  );
}

export default Header;
