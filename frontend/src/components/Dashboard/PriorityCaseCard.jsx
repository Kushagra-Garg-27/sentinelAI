import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ShieldAlert,
  AlertTriangle,
  CheckCircle,
  XCircle,
  Share2,
  Tag,
  AlertOctagon,
  FileSearch,
} from 'lucide-react';
import { submitDecision } from '../../api/client';

const SIGNAL_ICONS = {
  authority_impersonation: ShieldAlert,
  urgency_fear: AlertOctagon,
  typology: Tag,
  watchlist_match: ShieldAlert,
  entity_link: Share2,
  cross_case_link: Share2,
  graph_link: Share2,
};

export function PriorityCaseCard({ caseData, onAction, onInspect }) {
  const navigate = useNavigate();
  const [acting, setActing] = React.useState(null);

  if (!caseData) return null;

  const {
    id,
    risk_score,
    priority_tier = 'LOW',
    complaint_preview,
    signal_reasons = [],
    cluster_id,
  } = caseData;

  const shortId = id?.slice(0, 8);

  const tierClass =
    priority_tier?.toUpperCase() === 'CRITICAL' || priority_tier?.toUpperCase() === 'HIGH'
      ? 'tier-critical'
      : priority_tier?.toUpperCase() === 'MEDIUM'
        ? 'tier-medium'
        : 'tier-low';

  const handleDecision = async (action) => {
    setActing(action);
    try {
      await submitDecision(id, action);
      onAction?.(id, action);
    } catch (err) {
      console.error('Decision failed:', err);
    } finally {
      setActing(null);
    }
  };

  return (
    <div className={`priority-case-card ${tierClass}`}>
      {/* Header row: ID + Score */}
      <div className="pcc-header">
        <div className="pcc-id-group">
          <span className="pcc-case-id">#{shortId}</span>
          {cluster_id && (
            <span className="pcc-cluster-tag">
              <Share2 size={10} />
              Cluster
            </span>
          )}
        </div>
        <div className={`pcc-risk-badge ${tierClass}`}>
          <span className="pcc-risk-value">{risk_score}</span>
          <span className="pcc-risk-label">RISK</span>
        </div>
      </div>

      {/* Why flagged — signal checklist */}
      {signal_reasons.length > 0 && (
        <div className="pcc-signals">
          <span className="pcc-signals-title">Why flagged:</span>
          <ul className="pcc-signal-list">
            {signal_reasons.slice(0, 4).map((sig, i) => {
              const Icon = SIGNAL_ICONS[sig.type] || FileSearch;
              return (
                <li key={i} className="pcc-signal-item">
                  <Icon size={12} className="pcc-signal-icon" />
                  <span>{sig.label}</span>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {/* Complaint preview */}
      {complaint_preview && (
        <p className="pcc-preview">{complaint_preview}</p>
      )}

      {/* Action buttons */}
      <div className="pcc-actions">
        <button
          className="pcc-btn pcc-btn-confirm"
          onClick={() => handleDecision('confirm')}
          disabled={!!acting}
        >
          <CheckCircle size={14} />
          <span>{acting === 'confirm' ? 'Confirming...' : 'Confirm'}</span>
        </button>
        <button
          className="pcc-btn pcc-btn-reject"
          onClick={() => handleDecision('reject')}
          disabled={!!acting}
        >
          <XCircle size={14} />
          <span>{acting === 'reject' ? 'Rejecting...' : 'Reject'}</span>
        </button>
        <button
          className="pcc-btn pcc-btn-inspect"
          onClick={() => (onInspect ? onInspect(id) : navigate(`/queue?caseId=${id}`))}
        >
          Inspect
        </button>
      </div>
    </div>
  );
}

export default PriorityCaseCard;
