import React from 'react';
import { Activity, Share2, ShieldAlert, AlertTriangle, Zap } from 'lucide-react';

const EVENT_CONFIG = {
  CASE_SCORED: { icon: Zap, color: 'var(--accent-amber)' },
  ENTITY_LINK: { icon: Share2, color: 'var(--accent-purple)' },
  AUTHORITY_IMPERSONATION: { icon: ShieldAlert, color: 'var(--accent-red)' },
  CLUSTER_FORMED: { icon: Share2, color: 'var(--accent-purple)' },
  DEFAULT: { icon: Activity, color: 'var(--text-muted)' },
};

const SEVERITY_COLORS = {
  critical: 'var(--accent-red)',
  medium: 'var(--accent-amber)',
  low: 'var(--accent-emerald)',
};

function formatRelativeTime(isoString) {
  if (!isoString) return '';
  const now = new Date();
  const then = new Date(isoString);
  const diffMs = now - then;
  const diffMin = Math.floor(diffMs / 60000);

  if (diffMin < 1) return 'Just now';
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDays = Math.floor(diffHr / 24);
  return `${diffDays}d ago`;
}

export function IntelligenceFeed({ feedItems = [] }) {
  if (!feedItems || feedItems.length === 0) {
    return (
      <div className="intel-feed-panel">
        <div className="intel-feed-header">
          <Activity size={16} />
          <h3>Intelligence Feed</h3>
        </div>
        <div className="intel-feed-empty">
          <Activity size={24} />
          <p>No intelligence events recorded yet.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="intel-feed-panel">
      <div className="intel-feed-header">
        <div className="intel-feed-header-left">
          <Activity size={16} />
          <h3>Intelligence Feed</h3>
        </div>
        <span className="intel-feed-live-badge">
          <span className="live-dot" />
          LIVE
        </span>
      </div>
      <div className="intel-feed-list">
        {feedItems.map((item, i) => {
          const config = EVENT_CONFIG[item.event_type] || EVENT_CONFIG.DEFAULT;
          const Icon = config.icon;
          const severityColor = SEVERITY_COLORS[item.severity] || SEVERITY_COLORS.low;

          return (
            <div key={i} className="intel-feed-item">
              <div className="feed-item-time">{formatRelativeTime(item.timestamp)}</div>
              <div
                className="feed-item-severity-dot"
                style={{ background: severityColor }}
              />
              <div className="feed-item-content">
                <div className="feed-item-label">
                  <Icon size={13} style={{ color: config.color }} />
                  <span className="feed-event-type">
                    {item.event_type?.replace(/_/g, ' ')}
                  </span>
                </div>
                <span className="feed-item-detail">{item.label}</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default IntelligenceFeed;
