import React, { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Inbox,
  UploadCloud,
  ShieldAlert,
  Cpu,
  Layers,
} from 'lucide-react';
import { healthCheckReady } from '../../api/client';

const NAV_ITEMS = [
  {
    path: '/',
    label: 'Dashboard',
    icon: LayoutDashboard,
    badge: null,
  },
  {
    path: '/queue',
    label: 'Incident Queue',
    icon: Inbox,
    badge: null,
  },
  {
    path: '/intake',
    label: 'Ingest Evidence',
    icon: UploadCloud,
    badge: null,
  },
  {
    path: '/watchlist',
    label: 'Fraud Watchlist',
    icon: ShieldAlert,
    badge: null,
  },
  {
    path: '/architecture',
    label: 'Platform Architecture',
    icon: Cpu,
    badge: 'v0.1',
  },
];

export function Sidebar({ collapsed }) {
  const [llmModel, setLlmModel] = useState('model unavailable');

  useEffect(() => {
    let mounted = true;
    const loadModel = async () => {
      try {
        const resp = await healthCheckReady();
        const llmInfo = resp?.data?.components?.llm;
        const model = llmInfo?.model;
        if (mounted) {
          if (llmInfo?.reachable && llmInfo?.model_available === false) {
            setLlmModel('model not pulled');
          } else if (model) {
            setLlmModel(model);
          }
        }
      } catch {
        if (mounted) {
          setLlmModel('model unavailable');
        }
      }
    };
    loadModel();
    return () => {
      mounted = false;
    };
  }, []);

  return (
    <aside className={`app-sidebar ${collapsed ? 'sidebar-collapsed' : ''}`}>
      <div className="sidebar-section-title">
        {!collapsed && <span>OPERATIONAL INTELLIGENCE</span>}
      </div>

      <nav className="sidebar-nav">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `sidebar-link ${isActive ? 'active' : ''}`
              }
              title={collapsed ? item.label : undefined}
            >
              <div className="sidebar-link-icon">
                <Icon size={20} />
              </div>
              {!collapsed && (
                <div className="sidebar-link-content">
                  <span className="sidebar-link-label">{item.label}</span>
                  {item.badge && (
                    <span className="sidebar-badge">{item.badge}</span>
                  )}
                </div>
              )}
            </NavLink>
          );
        })}
      </nav>

      {!collapsed && (
        <div className="sidebar-footer-card">
          <div className="footer-card-header">
            <Layers size={16} />
            <span>Multi-Agent Core</span>
          </div>
          <p className="footer-card-text">
            LangGraph state machine with Whisper ASR, {llmModel} (heuristic fallbacks), and Louvain clustering.
          </p>
        </div>
      )}
    </aside>
  );
}

export default Sidebar;
