import React, { useEffect, useState, useCallback } from 'react';
import {
  BookOpenCheck,
  Clock,
  ShieldAlert,
  CheckSquare,
  Square,
  Copy,
  Check,
  Scale,
  Building2,
  FileText,
  AlertTriangle,
  Lightbulb,
  X,
  ExternalLink,
} from 'lucide-react';
import { getCasePlaybook, togglePlaybookStep } from '../../api/client';
import LoadingSkeleton from '../common/LoadingSkeleton';

export function PlaybookPanel({ caseId }) {
  const [playbook, setPlaybook] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [togglingId, setTogglingId] = useState(null);
  const [selectedTemplate, setSelectedTemplate] = useState(null);
  const [copied, setCopied] = useState(false);

  const loadPlaybook = useCallback(async () => {
    if (!caseId) return;
    setLoading(true);
    setError(null);
    try {
      const resp = await getCasePlaybook(caseId);
      setPlaybook(resp.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load investigation playbook');
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    loadPlaybook();
  }, [loadPlaybook]);

  const handleToggle = async (stepId) => {
    if (!caseId || togglingId) return;
    setTogglingId(stepId);
    try {
      const resp = await togglePlaybookStep(caseId, stepId);
      setPlaybook(resp.data);
    } catch (err) {
      console.error('Failed to toggle playbook step', err);
    } finally {
      setTogglingId(null);
    }
  };

  const handleCopyNotice = (text) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (loading && !playbook) {
    return (
      <div className="tab-pane-loading">
        <LoadingSkeleton rows={4} type="card" />
      </div>
    );
  }

  if (error || !playbook) {
    return (
      <div className="empty-signals-box">
        <AlertTriangle size={24} color="var(--accent-danger)" />
        <p>{error || 'No playbook available for this case.'}</p>
        <button className="btn btn-sm btn-secondary" onClick={loadPlaybook}>
          Retry
        </button>
      </div>
    );
  }

  const {
    title,
    severity,
    lead_agency_liaison,
    summary,
    statutory_provisions = [],
    immediate_actions = [],
    evidence_checklist = [],
    statutory_notice_templates = [],
    disruption_guidance,
    progress = {},
  } = playbook;

  const { completed_count = 0, total_items = 0, progress_pct = 0 } = progress;

  return (
    <div className="tab-pane playbook-tab-pane">
      {/* Playbook Header Banner */}
      <div className={`playbook-header-card severity-${severity?.toLowerCase() || 'high'}`}>
        <div className="playbook-header-top">
          <div className="playbook-title-block">
            <div className="playbook-badge-row">
              <span className={`playbook-severity-badge sev-${severity?.toLowerCase()}`}>
                {severity} SEVERITY
              </span>
              <span className="playbook-lead-agency">
                <Building2 size={13} />
                {lead_agency_liaison}
              </span>
            </div>
            <h3 className="playbook-title">{title}</h3>
            <p className="playbook-summary">{summary}</p>
          </div>

          {/* Progress Gauge */}
          <div className="playbook-progress-meter">
            <div className="progress-numbers">
              <span className="progress-pct">{progress_pct}%</span>
              <span className="progress-label">SOP Completed</span>
            </div>
            <div className="progress-track">
              <div
                className="progress-fill"
                style={{ width: `${progress_pct}%` }}
              />
            </div>
            <span className="progress-stats">
              {completed_count} of {total_items} checkpoints
            </span>
          </div>
        </div>

        {/* Statutory Legal Framework */}
        {statutory_provisions.length > 0 && (
          <div className="playbook-statutory-strip">
            <div className="statutory-strip-label">
              <Scale size={14} />
              <span>Statutory Framework:</span>
            </div>
            <div className="statutory-tags">
              {statutory_provisions.map((prov, i) => (
                <span key={i} className="statutory-tag" title={prov.act}>
                  <strong className="tag-act">{prov.act.split('(')[0].trim()}:</strong>{' '}
                  <span className="tag-sec">{prov.section}</span>
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Disruption Tip Alert */}
      {disruption_guidance && (
        <div className="playbook-disruption-card">
          <div className="disruption-header">
            <Lightbulb size={16} className="disruption-icon" />
            <strong>Tactical Disruption Strategy:</strong>
          </div>
          <p className="disruption-text">{disruption_guidance}</p>
        </div>
      )}

      {/* Section 1: Immediate Actions */}
      <div className="playbook-section">
        <div className="section-title-row">
          <div>
            <h3>Immediate Operational Checklist ({immediate_actions.length})</h3>
            <span className="text-muted">
              Standard Operating Procedures prioritized by golden-hour impact
            </span>
          </div>
        </div>

        <div className="playbook-actions-list">
          {immediate_actions.map((act) => {
            const isCompleted = !!act.completed;
            const isToggling = togglingId === act.id;

            return (
              <div
                key={act.id}
                className={`playbook-action-card priority-${act.priority.toLowerCase()} ${
                  isCompleted ? 'action-done' : ''
                }`}
              >
                <div
                  className="action-check-box"
                  onClick={() => handleToggle(act.id)}
                  title={isCompleted ? 'Mark incomplete' : 'Mark completed'}
                >
                  {isCompleted ? (
                    <CheckSquare size={20} className="check-icon-done" />
                  ) : (
                    <Square size={20} className="check-icon-empty" />
                  )}
                </div>

                <div className="action-body">
                  <div className="action-header">
                    <div className="action-title-row">
                      <span className={`action-priority-badge prio-${act.priority.toLowerCase()}`}>
                        {act.priority}
                      </span>
                      <span className="action-sla">
                        <Clock size={12} />
                        {act.sla_minutes}m SLA
                      </span>
                      <span className="action-target">
                        <Building2 size={12} />
                        {act.target_authority}
                      </span>
                    </div>
                    <h4 className={`action-title ${isCompleted ? 'strike' : ''}`}>
                      {act.title}
                    </h4>
                  </div>

                  <p className="action-description">{act.description}</p>

                  {act.guidance && (
                    <div className="action-guidance">
                      <span className="guidance-label">PROTOCOL TIP:</span> {act.guidance}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Section 2: Statutory Notices & Freeze Mandates */}
      {statutory_notice_templates.length > 0 && (
        <div className="playbook-section">
          <div className="section-title-row">
            <div>
              <h3>Fast-Action Statutory Notice Templates ({statutory_notice_templates.length})</h3>
              <span className="text-muted">
                Pre-filled Section 91 / 106 / 107 BNSS legal requisitions ready for dispatch
              </span>
            </div>
          </div>

          <div className="notice-templates-grid">
            {statutory_notice_templates.map((tpl) => (
              <div key={tpl.id} className="notice-template-card">
                <div className="notice-card-header">
                  <div className="notice-card-type">
                    <FileText size={14} />
                    <span>{tpl.recipient_type}</span>
                  </div>
                  <h4 className="notice-card-title">{tpl.title}</h4>
                </div>

                <p className="notice-snippet">
                  {tpl.template_text.slice(0, 140)}...
                </p>

                <div className="notice-card-actions">
                  <button
                    className="btn btn-sm btn-secondary"
                    onClick={() => setSelectedTemplate(tpl)}
                  >
                    <ExternalLink size={13} />
                    <span>Inspect & Edit</span>
                  </button>
                  <button
                    className="btn btn-sm btn-primary"
                    onClick={() => handleCopyNotice(tpl.template_text)}
                  >
                    {copied ? <Check size={13} /> : <Copy size={13} />}
                    <span>{copied ? 'Copied' : 'Copy Notice'}</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Section 3: Evidence Verification Checklist */}
      {evidence_checklist.length > 0 && (
        <div className="playbook-section">
          <div className="section-title-row">
            <div>
              <h3>Evidence Verification Checklist ({evidence_checklist.length})</h3>
              <span className="text-muted">
                Admissibility requirements under Indian Evidence Act / Bharatiya Sakshya Adhiniyam
              </span>
            </div>
          </div>

          <div className="evidence-checklist-grid">
            {evidence_checklist.map((item) => {
              const isCompleted = !!item.completed;
              return (
                <div
                  key={item.id}
                  className={`evidence-check-item ${isCompleted ? 'item-done' : ''}`}
                  onClick={() => handleToggle(item.id)}
                >
                  <div className="check-col">
                    {isCompleted ? (
                      <CheckSquare size={17} className="check-icon-done" />
                    ) : (
                      <Square size={17} className="check-icon-empty" />
                    )}
                  </div>
                  <div className="item-content">
                    <div className="item-meta">
                      <span className="category-pill">{item.category}</span>
                      {item.required && (
                        <span className="required-pill">MANDATORY FOR FIR</span>
                      )}
                    </div>
                    <span className={`item-text ${isCompleted ? 'strike' : ''}`}>
                      {item.item}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Notice Template Inspection Modal */}
      {selectedTemplate && (
        <div className="modal-backdrop submodal-backdrop" onClick={() => setSelectedTemplate(null)}>
          <div
            className="modal-dialog-sm submodal-dialog"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <div className="modal-header-info">
                <h3 className="modal-title">{selectedTemplate.title}</h3>
                <span className="text-muted">{selectedTemplate.recipient_type}</span>
              </div>
              <button
                className="btn-modal-close"
                onClick={() => setSelectedTemplate(null)}
              >
                <X size={18} />
              </button>
            </div>

            <div className="submodal-body">
              <textarea
                className="notice-preview-textarea"
                rows={14}
                readOnly
                value={selectedTemplate.template_text}
              />
            </div>

            <div className="submodal-footer">
              <button
                className="btn btn-secondary"
                onClick={() => setSelectedTemplate(null)}
              >
                Close
              </button>
              <button
                className="btn btn-primary"
                onClick={() => handleCopyNotice(selectedTemplate.template_text)}
              >
                {copied ? <Check size={16} /> : <Copy size={16} />}
                <span>{copied ? 'Copied to Clipboard' : 'Copy Notice Text'}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default PlaybookPanel;
