import React from 'react';

export function StatCard({
  icon: Icon,
  label,
  value,
  subtext,
  badge,
  badgeType = 'info', // 'danger' | 'warning' | 'success' | 'info'
  accentColor = 'primary', // 'primary' | 'red' | 'amber' | 'emerald' | 'purple'
  signal,
  onClick,
}) {
  return (
    <div
      className={`stat-card accent-${accentColor} ${onClick ? 'clickable' : ''}`}
      onClick={onClick}
    >
      <div className="stat-card-header">
        <span className="stat-card-label">{label}</span>
        {Icon && (
          <div className={`stat-card-icon-wrap icon-${accentColor}`}>
            <Icon size={20} />
          </div>
        )}
      </div>

      <div className="stat-card-body">
        <div className="stat-card-value">{value}</div>
        {badge && (
          <span className={`stat-card-badge badge-${badgeType}`}>{badge}</span>
        )}
      </div>

      {signal && <div className="stat-card-signal">{signal}</div>}
      {subtext && <div className="stat-card-subtext">{subtext}</div>}
    </div>
  );
}

export default StatCard;
