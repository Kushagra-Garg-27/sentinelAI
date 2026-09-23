import React, { useState, useMemo, useEffect } from 'react';
import {
  X,
  Zap,
  CheckCircle,
  XCircle,
  FileText,
  Share2,
  ShieldAlert,
  AlertTriangle,
  Clock,
  History,
  BookOpenCheck,
  Fingerprint,
  GitCommit,
  Maximize2,
  Minimize2,
} from 'lucide-react';
import SignalCard from './SignalCard';
import EntityGraphPanel from './EntityGraphPanel';
import PlaybookPanel from '../Playbook/PlaybookPanel';
import FingerprintPanel from '../Fingerprint/FingerprintPanel';
import ProvenanceTimeline from '../Provenance/ProvenanceTimeline';

function formatThreatRationale(text) {
  if (!text) return null;
  const cleaned = text
    .replace(/^###\s*Executive Summary:?\s*/i, '')
    .replace(/^#+\s*/gm, '')
    .trim();

  const paragraphs = cleaned.split(/\n\s*\n/).filter(Boolean);

  return (
    <div className="threat-rationale-content">
      {paragraphs.map((p, idx) => {
        const parts = p.split(/(\*\*[^*]+\*\*)/g);
        return (
          <p key={idx} className="threat-rationale-para">
            {parts.map((part, pIdx) => {
              if (part.startsWith('**') && part.endsWith('**')) {
                return <strong key={pIdx}>{part.slice(2, -2)}</strong>;
              }
              return part;
            })}
          </p>
        );
      })}
    </div>
  );
}

export function CaseDetailModal({
  caseData,
  graphData,
  onClose,
  onAnalyze,
  onDecision,
  onInspectCase,
  analyzing,
  actionLoading,
}) {
  const [activeTab, setActiveTab] = useState('evidence'); // 'evidence' | 'playbook' | 'fingerprint' | 'provenance' | 'graph' | 'audit'
  const [isFullscreen, setIsFullscreen] = useState(true);

  // Keyboard shortcut: Escape to close modal
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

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

  const uniqueSignals = useMemo(() => {
    if (!signals || !Array.isArray(signals)) return [];
    const seen = new Set();
    const result = [];
    for (const sig of signals) {
      if (!sig || typeof sig !== 'object') continue;
      const type = (sig.type || '').trim().toLowerCase();
      const meta = sig.metadata || {};
      const entityVal = (meta.entity_value || meta.entity_id || '').toString().trim().toLowerCase();
      const typoLabel = (meta.typology_label || meta.typology || sig.label || '').toString().trim().toLowerCase();
      const excerpt = (sig.excerpt || '').trim().toLowerCase();

      let key = `${type}:${excerpt}`;
      if (type === 'typology') {
        key = `typology:${typoLabel}`;
      } else if (
        (type === 'watchlist_match' || type === 'entity_link' || type === 'cross_case_link' || type === 'graph_link') &&
        entityVal
      ) {
        key = `${type}:${meta.entity_type || ''}:${entityVal}`;
      }

      if (!seen.has(key)) {
        seen.add(key);
        result.push(sig);
      }
    }
    return result;
  }, [signals]);

  const handleConfirm = () => {
    onDecision(id, 'confirm');
  };

  const handleReject = () => {
    onDecision(id, 'reject');
  };

  return (
    <div
      className={`modal-backdrop ${isFullscreen ? 'modal-backdrop-fullscreen' : ''}`}
      onClick={onClose}
    >
      <div
        className={`modal-dialog-large ${isFullscreen ? 'modal-fullscreen' : ''}`}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Consolidated Systematic Header */}
        <div className="modal-header">
          <div className="modal-header-info">
            <div className="modal-title-row">
              <h2 className="modal-title">Case Intelligence #{id.slice(0, 8)}</h2>
              <span className={`status-badge status-${status}`}>{status.toUpperCase()}</span>

              {/* Systematic Threat Score & Priority Pill */}
              {caseData?.risk_score !== null && caseData?.risk_score !== undefined && (
                <span
                  className={`threat-score-pill threat-score-${(caseData.priority_tier || 'LOW').toLowerCase()}`}
                  title={`Threat Score: ${caseData.risk_score}/100 (${caseData.priority_tier || 'Risk'})`}
                >
                  <AlertTriangle size={13} />
                  <strong>{caseData.risk_score}</strong>/100 {caseData.priority_tier || 'RISK'}
                </span>
              )}

              {/* Syndicate Cluster Pill if correlated */}
              {caseData?.cluster_id && (
                <span
                  className="cluster-pill-header"
                  title={`Linked to Syndicate Cluster #${caseData.cluster_id}`}
                >
                  <Share2 size={12} />
                  <span>Cluster #{String(caseData.cluster_id).slice(0, 8)}</span>
                </span>
              )}
            </div>

            <span className="modal-timestamp">
              <Clock size={12} />
              Submitted: {new Date(submitted_at).toLocaleString()}
            </span>
          </div>

          {/* Unified Operational Actions & Controls */}
          <div className="modal-header-actions">
            <button
              className="btn btn-sm btn-pipeline-action"
              onClick={() => onAnalyze(id)}
              disabled={analyzing}
              title="Re-run 4-Agent LangGraph Intelligence Pipeline"
            >
              <Zap size={14} className={analyzing ? 'spin' : ''} />
              <span>{analyzing ? 'Analyzing...' : signals.length > 0 ? 'Re-run Pipeline' : 'Run Pipeline'}</span>
            </button>

            <button
              className="btn btn-sm btn-success"
              onClick={handleConfirm}
              disabled={actionLoading || status === 'confirmed'}
              title="Confirm verified fraud incident and push linked entities to Watchlist"
            >
              <CheckCircle size={14} />
              <span>{status === 'confirmed' ? 'Confirmed Fraud' : 'Confirm Fraud'}</span>
            </button>

            <button
              className="btn btn-sm btn-ghost-danger"
              onClick={handleReject}
              disabled={actionLoading || status === 'rejected'}
              title="Dismiss / reject false positive"
            >
              <XCircle size={14} />
              <span>{status === 'rejected' ? 'Rejected' : 'Dismiss / Reject'}</span>
            </button>

            <div className="header-divider" />

            <button
              className="btn-modal-action-icon"
              onClick={() => setIsFullscreen(!isFullscreen)}
              title={isFullscreen ? 'Restore windowed view' : 'Open in full screen'}
              aria-label={isFullscreen ? 'Exit Fullscreen' : 'Open Fullscreen'}
            >
              {isFullscreen ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
            </button>
            <button className="btn-modal-close" onClick={onClose} title="Close inspection (Esc)">
              <X size={18} />
            </button>
          </div>
        </div>

        {/* Modal Navigation Tabs (Directly Below Unified Header) */}
        <div className="modal-nav-tabs">
          <button
            className={`modal-tab-btn ${activeTab === 'evidence' ? 'active' : ''}`}
            onClick={() => setActiveTab('evidence')}
          >
            <FileText size={15} />
            <span>Evidence & Signals ({uniqueSignals.length})</span>
          </button>

          <button
            className={`modal-tab-btn ${activeTab === 'playbook' ? 'active' : ''}`}
            onClick={() => setActiveTab('playbook')}
          >
            <BookOpenCheck size={15} />
            <span>Investigation Playbook</span>
          </button>

          <button
            className={`modal-tab-btn ${activeTab === 'fingerprint' ? 'active' : ''}`}
            onClick={() => setActiveTab('fingerprint')}
          >
            <Fingerprint size={15} />
            <span>Fraud Fingerprint</span>
          </button>

          <button
            className={`modal-tab-btn ${activeTab === 'provenance' ? 'active' : ''}`}
            onClick={() => setActiveTab('provenance')}
          >
            <GitCommit size={15} />
            <span>Evidence Provenance</span>
          </button>

          <button
            className={`modal-tab-btn ${activeTab === 'graph' ? 'active' : ''}`}
            onClick={() => setActiveTab('graph')}
          >
            <Share2 size={15} />
            <span>Syndicate Entity Graph</span>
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
          {/* 1. Evidence & Agent Signals Split-Pane */}
          {activeTab === 'evidence' && (
            <div className="tab-pane evidence-tab-pane">
              <div className="evidence-split-layout">
                {/* Left Column: Submitted Primary Evidence */}
                <div className="evidence-col-primary">
                  <div className="section-title-row">
                    <h3>Submitted Incident Evidence</h3>
                    <span className="text-muted">
                      Primary victim statements, Whisper ASR recordings & financial telemetry
                    </span>
                  </div>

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

                {/* Right Column: Specialist Agent Detections */}
                <div className="evidence-col-signals">
                  {/* AI Executive Threat Briefing */}
                  {caseData?.explanation && (
                    <div className="executive-assessment-card">
                      <div className="assessment-card-header">
                        <div className="assessment-title-wrap">
                          <ShieldAlert size={15} className="text-cyan" />
                          <h4>Threat Fusion Intelligence Synthesis</h4>
                        </div>
                        {caseData?.pipeline_metadata?.orchestrator && (
                          <span className="assessment-engine-tag">
                            {caseData.pipeline_metadata.orchestrator}
                          </span>
                        )}
                      </div>
                      <div className="assessment-card-body">
                        {formatThreatRationale(caseData.explanation)}
                      </div>
                    </div>
                  )}

                  <div className="section-title-row">
                    <h3>Specialist Agent Detections ({uniqueSignals.length})</h3>
                    <span className="text-muted">
                      Extracted NLP markers, voice stress, typology & cross-case links
                    </span>
                  </div>

                  {uniqueSignals.length > 0 ? (
                    <div className="signals-grid signals-grid-vertical">
                      {uniqueSignals.map((sig, idx) => (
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
            </div>
          )}

          {/* 2. Investigation Playbook Tab */}
          {activeTab === 'playbook' && (
            <PlaybookPanel caseId={id} />
          )}

          {/* 3. Fraud Pattern Fingerprint Tab */}
          {activeTab === 'fingerprint' && (
            <FingerprintPanel caseId={id} onInspectCase={onInspectCase} />
          )}

          {/* 4. Evidence Provenance Tab */}
          {activeTab === 'provenance' && (
            <ProvenanceTimeline caseId={id} />
          )}

          {/* 5. Graph Tab */}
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

          {/* 6. Audit Log Tab */}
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
