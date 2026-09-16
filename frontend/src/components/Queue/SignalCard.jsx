import React from 'react';
import {
  AlertOctagon,
  FileSearch,
  ShieldAlert,
  Share2,
  Tag,
} from 'lucide-react';
import ConfidenceBar from '../common/ConfidenceBar';

export function SignalCard({ signal }) {
  if (!signal) return null;

  const { type, confidence, excerpt, metadata = {} } = signal;

  const getSignalConfig = () => {
    switch (type) {
      case 'authority_impersonation':
        return {
          title: 'Authority Impersonation',
          icon: ShieldAlert,
          color: 'danger',
          category: 'Voice / Linguistic',
        };
      case 'urgency_fear':
        return {
          title: 'Urgency & Coercive Pressure',
          icon: AlertOctagon,
          color: 'warning',
          category: 'Voice / Linguistic',
        };
      case 'typology':
        return {
          title: `Typology: ${(metadata.typology || 'Scam Pattern').replace(/_/g, ' ').toUpperCase()}`,
          icon: Tag,
          color: 'indigo',
          category: 'Fraud Intelligence',
        };
      case 'watchlist_match':
        return {
          title: 'Watchlist Target Hit',
          icon: ShieldAlert,
          color: 'critical',
          category: 'Registry Match',
        };
      case 'cross_case_link':
      case 'graph_link':
        return {
          title: 'Syndicate Entity Link',
          icon: Share2,
          color: 'purple',
          category: 'Graph Intelligence',
        };
      default:
        return {
          title: (type || 'Intelligence Signal').replace(/_/g, ' ').toUpperCase(),
          icon: FileSearch,
          color: 'default',
          category: 'Triage Indicator',
        };
    }
  };

  const config = getSignalConfig();
  const Icon = config.icon;

  return (
    <div className={`signal-card border-${config.color}`}>
      <div className="signal-card-top">
        <div className="signal-header-left">
          <div className={`signal-icon-wrap icon-${config.color}`}>
            <Icon size={16} />
          </div>
          <div>
            <h4 className="signal-title">{config.title}</h4>
            <span className="signal-category">{config.category}</span>
          </div>
        </div>
        <div className="signal-meter-wrap">
          <ConfidenceBar
            value={confidence}
            showLabel={true}
            colorScheme={config.color === 'danger' || config.color === 'critical' ? 'risk' : 'default'}
          />
        </div>
      </div>

      {excerpt && (
        <div className="signal-excerpt">
          <span className="excerpt-quote">“</span>
          <p>{excerpt}</p>
        </div>
      )}

      {Object.keys(metadata).length > 0 && (
        <div className="signal-metadata-row">
          {Object.entries(metadata).map(([k, v]) => {
            if (typeof v === 'object' || v === null || v === undefined) return null;
            return (
              <span key={k} className="signal-meta-tag">
                <strong>{k.replace(/_/g, ' ')}:</strong> {String(v)}
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default SignalCard;
