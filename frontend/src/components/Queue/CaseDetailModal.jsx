import React, { useState } from 'react';
import {
  X,
  Zap,
  CheckCircle,
  XCircle,
  FileText,
  Share2,
  ShieldAlert,
  Clock,
  Layers,
  History,
} from 'lucide-react';
import ThreatFusionCard from './ThreatFusionCard';
import SignalCard from './SignalCard';
import EntityGraphPanel from './EntityGraphPanel';

export function CaseDetailModal({
  caseData,
  graphData,
  onClose,
  onAnalyze,
  onDecision,
  analyzing,
  actionLoading,
}) {
  const [activeTab, setActiveTab] = useState('assessment'); // 'assessment' | 'graph' | 'evidence' | 'audit'

  if (!caseData) return null;

  const {
    id,
    status,
    submitted_at,
    complaint_text,
    transcript,
    transaction_data,
    audio_file_ref,
    screenshot_file_ref,
    signals = [],
    actions = [],
    entities = [],
  } = caseData;

  const handleConfirm = () => {
    onDecision(id, 'confirm');
  };

  const handleReject = () => {
    onDecision(id, 'reject');
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-dialog-large" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="modal-header">
          <div className="modal-header-info">
            <div className="modal-title-row">
              <h2 className="modal-title">Case Intelligence File #{id.slice(0, 8)}</h2>
              <span className={`status-badge status-${status}`}>{status.toUpperCase()}</span>
            </div>
            <span className="modal-timestamp">
              <Clock size={12} />
              Submitted: {new Date(submitted_at).toLocaleString()}
            </span>
          </div>

          <button className="btn-modal-close" onClick={onClose} title="Close inspection">
            <X size={20} />
          </button>
        </div>

        {/* Action Bar (Human-in-the-loop & Pipeline Trigger) */}
        <div className="modal-action-bar">
          <div className="pipeline-trigger-col">
            <button
              className="btn btn-primary btn-run-pipeline"
              onClick={() => onAnalyze(id)}
              disabled={analyzing}
            >
              <Zap size={16} className={analyzing ? 'spin' : ''} />
              <span>
                {analyzing
                  ? 'Executing LangGraph Pipeline...'
                  : signals.length > 0
                  ? 'Re-run 4-Agent Pipeline'
                  : 'Run AI Threat Assessment'}
              </span>
            </button>
          </div>

          {/* Decision Buttons (Human-in-the-loop) */}
          <div className="decision-buttons-group">
            <button
              className="btn btn-success"
              onClick={handleConfirm}
              disabled={actionLoading || status === 'confirmed'}
              title="Confirm as verified cybercrime incident and push linked entities to Fraud Watchlist"
            >
              <CheckCircle size={16} />
              <span>{status === 'confirmed' ? 'Confirmed Fraud' : 'Confirm Fraud (+Watchlist)'}</span>
            </button>
            <button
              className="btn btn-danger"
              onClick={handleReject}
              disabled={actionLoading || status === 'rejected'}
              title="Reject false positive / benign report"
            >
              <XCircle size={16} />
              <span>{status === 'rejected' ? 'Rejected' : 'Dismiss / Reject'}</span>
            </button>
          </div>
        </div>

        {/* Modal Navigation Tabs */}
        <div className="modal-nav-tabs">
          <button
            className={`modal-tab-btn ${activeTab === 'assessment' ? 'active' : ''}`}
            onClick={() => setActiveTab('assessment')}
          >
            <Layers size={15} />
            <span>Threat Assessment & Signals ({signals.length})</span>
          </button>

          <button
            className={`modal-tab-btn ${activeTab === 'graph' ? 'active' : ''}`}
            onClick={() => setActiveTab('graph')}
          >
            <Share2 size={15} />
            <span>Syndicate Entity Graph</span>
          </button>

          <button
            className={`modal-tab-btn ${activeTab === 'evidence' ? 'active' : ''}`}
            onClick={() => setActiveTab('evidence')}
          >
            <FileText size={15} />
            <span>Submitted Evidence</span>
          </button>

          <button
            className={`modal-tab-btn ${activeTab === 'audit' ? 'active' : ''}`}
            onClick={() => setActiveTab('audit')}
          >
            <History size={15} />
            <span>Analyst Audit Log ({actions.length})</span>
          </button>
        </div>

        {/* Tab Body */}
        <div className="modal-tab-body">
          {/* 1. Assessment Tab */}
          {activeTab === 'assessment' && (
            <div className="tab-pane">
              <ThreatFusionCard caseData={caseData} />

              <div className="signals-section">
                <div className="section-title-row">
                  <h3>Specialist Agent Signals ({signals.length})</h3>
                  <span className="text-muted">
                    Linguistic deception, typology classification, and watchlist detections
                  </span>
                </div>

                {signals.length > 0 ? (
                  <div className="signals-grid">
                    {signals.map((sig, idx) => (
                      <SignalCard key={idx} signal={sig} />
                    ))}
                  </div>
                ) : (
                  <div className="empty-signals-box">
                    <ShieldAlert size={28} />
                    <p>No intelligence signals recorded yet.</p>
                    <button
                      className="btn btn-sm btn-primary"
                      onClick={() => onAnalyze(id)}
                      disabled={analyzing}
                    >
                      Run 4-Agent Pipeline
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 2. Graph Tab */}
          {activeTab === 'graph' && (
            <div className="tab-pane">
              <div className="section-title-row">
                <div>
                  <h3>Cross-Case Syndicate Graph Topology</h3>
                  <span className="text-muted">
                    Interactive visualization of co-occurring phones, UPI IDs, and bank accounts linked by Louvain clustering
                  </span>
                </div>
              </div>

              <EntityGraphPanel graphData={graphData} currentCaseId={id} />

              {entities.length > 0 && (
                <div className="extracted-entities-list">
                  <h4>Extracted Entities for this Case:</h4>
                  <div className="entity-chips-wrap">
                    {entities.map((e) => (
                      <span
                        key={e.id}
                        className={`entity-chip ${e.on_watchlist ? 'watchlist-hit' : ''}`}
                      >
                        <span className="chip-type">{e.type}:</span>
                        <span className="chip-val">{e.value}</span>
                        {e.on_watchlist && <span className="chip-wl">WATCHLIST</span>}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* 3. Evidence Tab */}
          {activeTab === 'evidence' && (
            <div className="tab-pane evidence-tab-pane">
              {complaint_text && (
                <div className="evidence-card">
                  <h4>Complaint Statement / Incident Report</h4>
                  <div className="evidence-text-content">{complaint_text}</div>
                </div>
              )}

              {transcript && (
                <div className="evidence-card">
                  <h4>Voice Recording Transcript (Whisper ASR)</h4>
                  <div className="evidence-text-content transcript-box">{transcript}</div>
                </div>
              )}

              {transaction_data && (
                <div className="evidence-card">
                  <h4>Financial Transaction Telemetry</h4>
                  <pre className="evidence-code-block">
                    {JSON.stringify(transaction_data, null, 2)}
                  </pre>
                </div>
              )}

              <div className="evidence-files-grid">
                {audio_file_ref && (
                  <div className="file-attachment-card">
                    <span className="file-type-pill">AUDIO EVIDENCE</span>
                    <span className="file-path-text">{audio_file_ref}</span>
                  </div>
                )}
                {screenshot_file_ref && (
                  <div className="file-attachment-card">
                    <span className="file-type-pill">SCREENSHOT EVIDENCE</span>
                    <span className="file-path-text">{screenshot_file_ref}</span>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 4. Audit Log Tab */}
          {activeTab === 'audit' && (
            <div className="tab-pane">
              <div className="section-title-row">
                <h3>Human Governance Audit Trail</h3>
                <span className="text-muted">
                  Chain-of-custody logging of all human-in-the-loop actions
                </span>
              </div>

              {actions.length > 0 ? (
                <div className="audit-timeline">
                  {actions.map((act) => (
                    <div key={act.id} className="audit-timeline-item">
                      <div className="timeline-marker" />
                      <div className="timeline-content">
                        <div className="timeline-header">
                          <span className="analyst-name">
                            {act.analyst_name || 'System Analyst'}
                          </span>
                          <span className="action-tag">{act.action.toUpperCase()}</span>
                          <span className="action-time">
                            {new Date(act.created_at).toLocaleString()}
                          </span>
                        </div>
                        <p className="timeline-note">
                          Incident reviewed and marked as {act.action} under operational authority.
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="empty-signals-box">
                  <History size={24} />
                  <p>No analyst actions recorded yet for this case.</p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default CaseDetailModal;
