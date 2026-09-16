import React from 'react';

export function LoadingSkeleton({ rows = 4, type = 'table' }) {
  if (type === 'card') {
    return (
      <div className="skeleton-grid">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="skeleton-card shimmer">
            <div className="skeleton-line title" />
            <div className="skeleton-line subtitle" />
            <div className="skeleton-line detail" />
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="skeleton-table">
      <div className="skeleton-header shimmer" />
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="skeleton-row shimmer">
          <div className="skeleton-cell w-20" />
          <div className="skeleton-cell w-40" />
          <div className="skeleton-cell w-15" />
          <div className="skeleton-cell w-15" />
          <div className="skeleton-cell w-10" />
        </div>
      ))}
    </div>
  );
}

export default LoadingSkeleton;
