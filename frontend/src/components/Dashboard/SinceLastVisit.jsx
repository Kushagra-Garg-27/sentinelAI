import React from 'react';
import { Clock, TrendingUp, AlertTriangle, Shield, Inbox } from 'lucide-react';

export function SinceLastVisit({ data }) {
  if (!data) return null;

  if (data.is_first_visit) {
    return (
      <div className="since-visit-bar since-visit-welcome">
        <Clock size={16} />
        <span className="since-visit-text">
          Welcome to the Sentinel Command Center — here is the current operational state.
        </span>
      </div>
    );
  }

  const items = [];

  if (data.new_cases > 0) {
    items.push({
      icon: Inbox,
      text: `${data.new_cases} new case${data.new_cases > 1 ? 's' : ''}`,
      type: 'info',
    });
  }

  if (data.new_clusters > 0) {
    items.push({
      icon: TrendingUp,
      text: `${data.new_clusters} new cluster${data.new_clusters > 1 ? 's' : ''}`,
      type: 'warning',
    });
  }

  if (data.escalated_critical > 0) {
    items.push({
      icon: AlertTriangle,
      text: `${data.escalated_critical} escalated to CRITICAL`,
      type: 'danger',
    });
  }

  if (data.new_watchlist_entries > 0) {
    items.push({
      icon: Shield,
      text: `${data.new_watchlist_entries} new watchlist entr${data.new_watchlist_entries > 1 ? 'ies' : 'y'}`,
      type: 'info',
    });
  }

  if (items.length === 0) {
    return (
      <div className="since-visit-bar since-visit-quiet">
        <Clock size={16} />
        <span className="since-visit-text">No significant changes since your last visit.</span>
      </div>
    );
  }

  // Compute relative time
  let sinceLabel = '';
  if (data.since) {
    const diffMs = Date.now() - new Date(data.since).getTime();
    const diffHr = Math.floor(diffMs / 3600000);
    if (diffHr < 1) sinceLabel = 'since last visit';
    else if (diffHr < 24) sinceLabel = `since ${diffHr}h ago`;
    else sinceLabel = `since ${Math.floor(diffHr / 24)}d ago`;
  }

  return (
    <div className="since-visit-bar">
      <Clock size={16} />
      <span className="since-visit-label">Since your last visit</span>
      <div className="since-visit-items">
        {items.map((item, i) => {
          const Icon = item.icon;
          return (
            <span key={i} className={`since-visit-chip chip-${item.type}`}>
              <Icon size={12} />
              {item.text}
            </span>
          );
        })}
      </div>
      {sinceLabel && <span className="since-visit-ago">{sinceLabel}</span>}
    </div>
  );
}

export default SinceLastVisit;
