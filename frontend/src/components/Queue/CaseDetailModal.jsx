import React, { useState, useMemo, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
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
  Maximize2,
  Minimize2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
} from 'lucide-react';
import { getCaseProvenance } from '../../api/client';
import SignalCard from './SignalCard';
import EntityGraphPanel from './EntityGraphPanel';

export function CaseDetailModal({
  caseData,
  graphData,
  onClose,
  onAnalyze,
  onDecision,
  analyzing,
  analyzingElapsed = 0,
  actionLoading,
}) {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('evidence'); // 'evidence' | 'graph' | 'audit'
  const [isFullscreen, setIsFullscreen] = useState(true);
  const [pendingDecision, setPendingDecision] = useState(null); // 'confirm' | 'reject' | null
  const [decisionError, setDecisionError] = useState(null);
  const [breakdownOpenByCase, setBreakdownOpenByCase] = useState({});
  const [provenanceByCase, setProvenanceByCase] = useState({});
  const [breakdownLoading, setBreakdownLoading] = useState(false);
  const [breakdownError, setBreakdownError] = useState(null);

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

  const rawSignals = caseData?.signals;
  const uniqueSignals = useMemo(() => {
    if (!rawSignals || !Array.isArray(rawSignals)) return [];
    const seen = new Set();
    const result = [];
    for (const sig of rawSignals) {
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
  }, [rawSignals]);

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
    explanation,
    actions = [],
    entities = [],
  } = caseData;
  const signals = rawSignals || [];
  const breakdownOpen = Boolean(breakdownOpenByCase[id]);
  const scoreWaterfall = provenanceByCase[id]?.score_waterfall || [];

  const latestAnalystAction = actions.length > 0 ? actions[actions.length - 1] : null;
  const reviewerName = latestAnalystAction?.analyst_name;

  const formatDecisionError = (err) => {
    const detail = err?.response?.data?.detail;
    if (detail && typeof detail === 'object') {
      const outcome = detail.existing_outcome || 'decided';
      const by = detail.decided_by || 'an analyst';
      const at = detail.decided_at ? ` at ${new Date(detail.decided_at).toLocaleString()}` : '';
      return `Already ${outcome} by ${by}${at}.`;
    }
    return detail || err?.message || 'Decision request failed. Please retry.';
  };

  const executeDecision = async (action) => {
    setDecisionError(null);
    try {
      await onDecision(id, action);
      setPendingDecision(null);
    } catch (err) {
      setDecisionError({ action, message: formatDecisionError(err) });
    }
  };

  const handleConfirm = () => {
    setDecisionError(null);
    setPendingDecision('confirm');
  };

  const handleReject = () => {
    setDecisionError(null);
    setPendingDecision('reject');
  };

  const handleToggleBreakdown = async () => {
    const nextOpen = !breakdownOpen;
    setBreakdownOpenByCase((prev) => ({ ...prev, [id]: nextOpen }));
    if (nextOpen && !provenanceByCase[id]) {
      setBreakdownLoading(true);
      setBreakdownError(null);
      try {
        const resp = await getCaseProvenance(id);
        setProvenanceByCase((prev) => ({ ...prev, [id]: resp.data }));
      } catch (err) {
        setBreakdownError(err?.response?.data?.detail || 'Failed to load score breakdown.');
      } finally {
        setBreakdownLoading(false);
      }
    }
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
              {status === 'confirmed' ? (
                <span className="review-state-badge review-confirmed">
                  {reviewerName ? `Analyst confirmed by ${reviewerName}` : 'Analyst confirmed'}
                </span>
              ) : status === 'rejected' ? (
                <span className="review-state-badge review-rejected">
                  {reviewerName ? `Analyst rejected by ${reviewerName}` : 'Analyst rejected'}
                </span>
              ) : (
                <span className="review-state-badge review-pending">
                  AI assessment — pending review
                </span>
              )}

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

              {/* Degraded / Partial Analysis Badge */}
              {(caseData?.degraded ||
                caseData?.partial_analysis ||
                caseData?.pipeline_metadata?.degraded ||
                caseData?.pipeline_metadata?.partial_analysis) && (
                <span
                  className="degraded-badge"
                  title="One or more analysis modules used heuristic fallback or failed"
                >
                  Degraded: heuristic fallback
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
              type="button"
              className="btn btn-sm btn-secondary"
              onClick={() => {
                onClose();
                navigate(`/cases/${id}`);
              }}
              title="Open dedicated full case investigation page"
            >
              <ExternalLink size={14} />
              <span>Full Investigation View</span>
            </button>
            <button
              className="btn btn-sm btn-pipeline-action"
              onClick={() => onAnalyze(id)}
              disabled={analyzing}
              title="Re-run 4-Agent LangGraph Intelligence Pipeline"
            >
              <Zap size={14} className={analyzing ? 'spin' : ''} />
              <span>{analyzing ? `Analyzing... ${analyzingElapsed}s` : signals.length > 0 ? 'Re-run Pipeline' : 'Run Pipeline'}</span>
            </button>

            <button
              className="btn btn-sm btn-success"
              onClick={handleConfirm}
              disabled={actionLoading || status === 'confirmed' || status === 'rejected'}
              title="Confirm verified fraud incident and push linked entities to Watchlist"
            >
              <CheckCircle size={14} />
              <span>{actionLoading && pendingDecision === 'confirm' ? 'Confirming...' : status === 'confirmed' ? 'Confirmed Fraud' : 'Confirm Fraud'}</span>
            </button>

            <button
              className="btn btn-sm btn-ghost-danger"
              onClick={handleReject}
              disabled={actionLoading || status === 'rejected' || status === 'confirmed'}
              title="Dismiss / reject false positive"
            >
              <XCircle size={14} />
              <span>{actionLoading && pendingDecision === 'reject' ? 'Rejecting...' : status === 'rejected' ? 'Rejected' : 'Dismiss / Reject'}</span>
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

        {/* Inline One-Step Confirmation Banner (Checks c & d) */}
        {pendingDecision && (
          <div className="modal-decision-confirm-bar" role="alertdialog" aria-label="Confirm analyst decision">
            <span>
              {pendingDecision === 'confirm'
                ? 'Confirm verified fraud and promote linked entities to the active watchlist?'
                : 'Reject / dismiss this case as false positive?'}
            </span>
            <div className="confirm-bar-actions">
              <button
                type="button"
                className={`btn btn-sm ${pendingDecision === 'confirm' ? 'btn-success' : 'btn-ghost-danger'}`}
                onClick={() => executeDecision(pendingDecision)}
                disabled={actionLoading}
              >
                {actionLoading
                  ? 'Saving...'
                  : pendingDecision === 'confirm'
                  ? 'Yes, Confirm Fraud'
                  : 'Yes, Reject Case'}
              </button>
              <button
                type="button"
                className="btn btn-sm btn-outline"
                onClick={() => setPendingDecision(null)}
                disabled={actionLoading}
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {/* Inline Decision Error & Retry Banner (Check d) */}
        {decisionError && (
          <div className="modal-decision-error-bar" role="alert">
            <span>{decisionError.message}</span>
            <div className="confirm-bar-actions">
              <button
                type="button"
                className="btn btn-xs btn-primary"
                onClick={() => executeDecision(decisionError.action)}
                disabled={actionLoading}
              >
                {actionLoading ? 'Retrying...' : 'Retry'}
              </button>
              <button
                type="button"
                className="btn btn-xs btn-outline"
                onClick={() => setDecisionError(null)}
                disabled={actionLoading}
              >
                Dismiss
              </button>
            </div>
          </div>
        )}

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
              {/* Threat Fusion Explanation (same screen as score & tier) + Collapsed Score Breakdown */}
              <div className="evidence-explanation-card">
                <div className="explanation-card-header">
                  <h3>Threat Fusion Assessment</h3>
                  {caseData?.pipeline_metadata?.explanation_refresh_pending && (
                    <span className="processing-row-badge" data-testid="modal-explanation-refresh-indicator">
                      Explanation refreshing…
                    </span>
                  )}
                  <button
                    type="button"
                    className="btn btn-xs btn-outline score-breakdown-toggle"
                    aria-expanded={breakdownOpen}
                    onClick={handleToggleBreakdown}
                  >
                    <span>Score breakdown</span>
                    {breakdownOpen ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                  </button>
                </div>

                {explanation ? (
                  <div className="explanation-body-text">{explanation}</div>
                ) : (
                  <p className="text-muted">
                    Run the analysis pipeline to generate a signal-grounded Threat Fusion explanation.
                  </p>
                )}

                {breakdownOpen && (
                  <div className="score-breakdown-panel">
                    {breakdownLoading ? (
                      <span className="text-muted">Loading score breakdown...</span>
                    ) : breakdownError ? (
                      <span className="text-danger">{breakdownError}</span>
                    ) : scoreWaterfall.length > 0 ? (
                      <ul className="score-waterfall-list">
                        {scoreWaterfall.map((item, idx) => (
                          <li key={idx} className="score-waterfall-row">
                            <span className="waterfall-step-label">{item.step}</span>
                            <span className="waterfall-step-delta">
                              {item.delta > 0 ? `+${item.delta}` : item.delta}
                            </span>
                            <span className="waterfall-step-total">Total: {item.total}</span>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <span className="text-muted">No score breakdown available yet.</span>
                    )}
                  </div>
                )}
              </div>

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
