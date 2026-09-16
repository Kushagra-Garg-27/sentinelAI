import React from 'react';

export function ConfidenceBar({
  value = 0,
  max = 1,
  showLabel = true,
  label = null,
  colorScheme = 'default', // 'default' | 'risk' | 'success'
}) {
  // Normalize to percentage 0-100
  const pct = Math.min(100, Math.max(0, max === 1 ? Math.round(value * 100) : Math.round(value)));

  const getColorClass = () => {
    if (colorScheme === 'risk') {
      if (pct >= 75) return 'fill-critical';
      if (pct >= 50) return 'fill-high';
      if (pct >= 25) return 'fill-medium';
      return 'fill-low';
    }
    if (colorScheme === 'success') {
      return 'fill-emerald';
    }
    if (pct >= 80) return 'fill-indigo';
    if (pct >= 50) return 'fill-sky';
    return 'fill-slate';
  };

  return (
    <div className="confidence-meter">
      {(showLabel || label) && (
        <div className="confidence-label-row">
          <span>{label || 'Confidence'}</span>
          <span className="confidence-pct">{pct}%</span>
        </div>
      )}
      <div className="confidence-track">
        <div
          className={`confidence-fill ${getColorClass()}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export default ConfidenceBar;
