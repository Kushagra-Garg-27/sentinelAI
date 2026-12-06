import React, { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Menu, Search, Activity } from 'lucide-react';
import { healthCheckReady } from '../../api/client';
import { useAuth } from '../../hooks/useAuth';

function getPageMeta(pathname) {
  if (pathname === '/') {
    return { section: 'Workspace', title: 'Investigation Overview' };
  }
  if (pathname.startsWith('/cases/')) {
    return { section: 'Complaints', title: 'Case Investigation' };
  }
  if (pathname.startsWith('/queue')) {
    return { section: 'Workspace', title: 'Complaints' };
  }
  if (pathname.startsWith('/intake')) {
    return { section: 'Workspace', title: 'New Complaint' };
  }
  if (pathname.startsWith('/graph')) {
    return { section: 'Intelligence', title: 'Entity & Network Graph' };
  }
  if (pathname.startsWith('/watchlist')) {
    return { section: 'Intelligence', title: 'Fraud Watchlist' };
  }
  if (pathname.startsWith('/architecture')) {
    return { section: 'System', title: 'System Architecture' };
  }
  return { section: 'Workspace', title: 'SentinelAI' };
}

export function Header({ sidebarCollapsed, onToggleSidebar }) {
  const location = useLocation();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [health, setHealth] = useState(null);
  const [quickQuery, setQuickQuery] = useState('');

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

  const { section, title } = getPageMeta(location.pathname);

  const dbUp = health?.components?.database?.status === 'up';
  const llmStatus = health?.components?.llm?.status;
  const isHealthy = health?.status === 'healthy';
  const isDegraded = health?.status === 'degraded' || (dbUp && llmStatus !== 'up');

  let readinessLabel = 'Checking Services...';
  let readinessClass = 'ws-status-checking';
  if (health) {
    if (isHealthy) {
      readinessLabel = 'Backend & LLM Ready';
      readinessClass = 'status-healthy';
    } else if (isDegraded && dbUp) {
      readinessLabel = 'Degraded (Heuristic Fallback)';
      readinessClass = 'status-degraded';
    } else {
      readinessLabel = 'Backend Unavailable';
      readinessClass = 'status-offline';
    }
  }

  const handleQuickSearch = (e) => {
    e.preventDefault();
    const trimmed = quickQuery.trim();
    if (!trimmed) {
      navigate('/queue');
      return;
    }
    navigate(`/queue?q=${encodeURIComponent(trimmed)}`);
  };

  return (
    <header className="app-header ws-header">
      <div className="ws-header-left">
        <button
          type="button"
          className="sidebar-toggle-btn ws-toggle-btn"
          onClick={onToggleSidebar}
          title={sidebarCollapsed ? 'Expand navigation' : 'Collapse navigation'}
          aria-label={sidebarCollapsed ? 'Expand navigation' : 'Collapse navigation'}
        >
          <Menu size={18} strokeWidth={1.85} />
        </button>

        <nav className="ws-breadcrumb" aria-label="Breadcrumb">
          <span className="ws-breadcrumb-section">{section}</span>
          <span className="ws-breadcrumb-sep" aria-hidden="true">/</span>
          <span className="ws-breadcrumb-current">{title}</span>
        </nav>
      </div>

      <div className="ws-header-right">
        <form onSubmit={handleQuickSearch} className="ws-header-search" role="search">
          <Search size={15} className="ws-header-search-icon" aria-hidden="true" />
          <input
            type="search"
            value={quickQuery}
            onChange={(e) => setQuickQuery(e.target.value)}
            placeholder="Search complaints or ID..."
            aria-label="Search complaints by ID or text"
            className="ws-header-search-input"
          />
        </form>

        <div
          className={`system-health-pill ws-readiness-pill ${readinessClass}`}
          title={
            health?.components
              ? `DB: ${health.components.database?.status} | LLM: ${health.components.llm?.status} (${health.components.llm?.model || 'none'}) | Storage: ${health.components.storage?.status}`
              : 'Checking live backend readiness...'
          }
        >
          <Activity size={13} strokeWidth={2} aria-hidden="true" />
          <span className="health-text">{readinessLabel}</span>
        </div>

        {user && (
          <div className="ws-header-user-pill" title={user.email}>
            <span className="ws-header-user-name">{user.name || user.email}</span>
          </div>
        )}
      </div>
    </header>
  );
}

export default Header;
