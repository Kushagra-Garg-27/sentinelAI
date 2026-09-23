import React, { useEffect, useState, useCallback } from 'react';
import {
  GitCommit,
  ShieldCheck,
  ShieldAlert,
  Clock,
  Zap,
  CheckCircle2,
  FileCheck,
  Scale,
  Cpu,
  ChevronDown,
  ChevronUp,
  Award,
} from 'lucide-react';
import { getCaseProvenance } from '../../api/client';
import LoadingSkeleton from '../common/LoadingSkeleton';

export function ProvenanceTimeline({ caseId }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [expandedNodes, setExpandedNodes] = useState({});

  const loadProvenance = useCallback(async () => {
    if (!caseId) return;
    setLoading(true);
    setError(null);
    try {
      const resp = await getCaseProvenance(caseId);
      setData(resp.data);
      // Expand all nodes by default
      const initialExpanded = {};
      resp.data?.events?.forEach((ev) => {
        initialExpanded[ev.id] = true;
      });
      setExpandedNodes(initialExpanded);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load evidence provenance');
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    loadProvenance();
  }, [loadProvenance]);

  const toggleNode = (nodeId) => {
    setExpandedNodes((prev) => ({
      ...prev,
      [nodeId]: !prev[nodeId],
    }));
  };

  if (loading && !data) {
    return (
      <div className="tab-pane-loading">
        <LoadingSkeleton rows={4} type="card" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="empty-signals-box">
        <ShieldAlert size={24} color="var(--accent-danger)" />
        <p>{error || 'No provenance timeline available for this case.'}</p>
        <button className="btn btn-sm btn-secondary" onClick={loadProvenance}>
          Retry
        </button>
      </div>
    );
  }

  const {
    final_risk_score = 0,
    priority_tier = 'UNASSESSED',
    total_pipeline_time_ms = 0,
    events = [],
    score_waterfall = [],
  } = data;

  return (
    <div className="tab-pane provenance-tab-pane">
      {/* Lineage Header Summary */}
      <div className="provenance-header-card">
        <div className="provenance-header-left">
          <div className="provenance-score-gauge">
            <span className="score-num">{final_risk_score}</span>
            <span className="score-denom">/ 100</span>
          </div>
          <div className="provenance-meta">
            <div className="provenance-badge-row">
              <span className={`priority-pill priority-${priority_tier.toLowerCase()}`}>
                {priority_tier} PRIORITY
              </span>
              <span className="provenance-time-badge">
                <Clock size={12} />
                Pipeline Execution: {total_pipeline_time_ms} ms
              </span>
            </div>
            <h3 className="provenance-title">Court-Admissible Evidence Provenance</h3>
            <p className="provenance-subtitle">
              Deterministic multi-agent audit trail tracing raw evidence ingestion to fused threat score
            </p>
          </div>
        </div>

        <div className="provenance-header-right">
          <div className="statutory-compliance-badge">
            <Scale size={16} />
            <div>
              <span className="comp-title">BSA 2023 Sec 63 Compliant</span>
              <span className="comp-sub">Cryptographic Chain of Custody</span>
            </div>
          </div>
        </div>
      </div>

      {/* Score Accumulation Waterfall Progression */}
      {score_waterfall.length > 0 && (
        <div className="provenance-waterfall-card">
          <div className="waterfall-header">
            <h4>Risk Score Progression Curve</h4>
            <span className="text-muted">
              Mathematical build-up as specialist agent signals were fused
            </span>
          </div>

          <div className="waterfall-steps-row">
            {score_waterfall.map((step, idx) => (
              <div key={idx} className="waterfall-step-item">
                <div className="step-bar-wrap">
                  <div
                    className="step-bar-fill"
                    style={{ height: `${Math.max(12, step.total)}%` }}
                  />
                </div>
                <div className="step-total-val">{step.total}</div>
                <div className="step-name">{step.step}</div>
                {step.delta > 0 && (
                  <span className="step-delta-badge">+{step.delta}</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Vertical Timeline */}
      <div className="provenance-timeline-container">
        <div className="timeline-spine" />

        {events.map((ev, index) => {
          const isExpanded = !!expandedNodes[ev.id];
          const hasDelta = ev.score_delta > 0;

          return (
            <div key={ev.id} className={`timeline-node-card stage-${ev.stage_key}`}>
              {/* Timeline Marker */}
              <div className="node-marker">
                <div className="marker-dot">
                  <span className="marker-index">{index + 1}</span>
                </div>
              </div>

              {/* Node Content */}
              <div className="node-content-card">
                {/* Node Top Header */}
                <div className="node-header" onClick={() => toggleNode(ev.id)}>
                  <div className="node-title-col">
                    <div className="node-phase-row">
                      <span className="phase-name">{ev.phase}</span>
                      <span className="agent-badge">
                        <Cpu size={12} />
                        {ev.agent}
                      </span>
                    </div>
                    <h4 className="node-title">{ev.title}</h4>
                  </div>

                  <div className="node-metrics-col">
                    {hasDelta && (
                      <span className="metric-delta-chip">+{ev.score_delta} PTS</span>
                    )}
                    <span className="metric-cumul-chip">
                      Score: <strong>{ev.cumulative_score}</strong>
                    </span>
                    {ev.execution_time_ms > 0 && (
                      <span className="metric-time-chip">
                        {ev.execution_time_ms} ms
                      </span>
                    )}
                    <button className="btn-toggle-node" title={isExpanded ? 'Collapse' : 'Expand'}>
                      {isExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                    </button>
                  </div>
                </div>

                {/* Node Description */}
                <p className="node-desc">{ev.description}</p>

                {/* Collapsible Artifacts Body */}
                {isExpanded && (
                  <div className="node-details-wrap">
                    {/* Artifacts / Signals list */}
                    {ev.artifacts && ev.artifacts.length > 0 && (
                      <div className="node-artifacts-list">
                        <span className="artifacts-heading">Extracted Intelligence & Evidence Tokens:</span>
                        <div className="artifacts-grid">
                          {ev.artifacts.map((art, aIdx) => (
                            <div key={aIdx} className="artifact-pill-card">
                              <div className="art-type-line">
                                <span className="art-type">{art.type}</span>
                                {art.detail && <span className="art-detail">{art.detail}</span>}
                              </div>
                              {art.snippet && (
                                <div className="art-snippet">{art.snippet}</div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Statutory Note */}
                    {ev.statutory_note && (
                      <div className="node-statutory-note">
                        <Scale size={13} />
                        <span>{ev.statutory_note}</span>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default ProvenanceTimeline;
