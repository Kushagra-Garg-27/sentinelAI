import React from 'react';
import { Inbox, CheckCircle, XCircle, ArrowRight, ArrowDownRight } from 'lucide-react';

export function TriagePipeline({ pipeline }) {
  if (!pipeline) return null;

  const { submitted = 0, confirmed = 0, rejected = 0, total = 0 } = pipeline;

  const confirmedPct = total > 0 ? Math.round((confirmed / total) * 100) : 0;
  const rejectedPct = total > 0 ? Math.round((rejected / total) * 100) : 0;
  const pendingPct = total > 0 ? Math.round((submitted / total) * 100) : 0;

  return (
    <div className="triage-pipeline-panel">
      <div className="pipeline-header">
        <Inbox size={16} />
        <h3>Triage Pipeline</h3>
        {total > 0 && (
          <span className="pipeline-total">{total} total cases</span>
        )}
      </div>

      {total === 0 ? (
        <div className="pipeline-empty">
          <Inbox size={24} />
          <p>No cases in the pipeline yet.</p>
        </div>
      ) : (
        <div className="pipeline-flow">
          {/* Submitted stage */}
          <div className="pipeline-stage stage-submitted">
            <div className="stage-icon-wrap stage-icon-blue">
              <Inbox size={18} />
            </div>
            <div className="stage-info">
              <span className="stage-count">{submitted}</span>
              <span className="stage-label">Awaiting Review</span>
            </div>
            {pendingPct > 0 && (
              <div className="stage-bar-track">
                <div
                  className="stage-bar-fill stage-bar-blue"
                  style={{ width: `${pendingPct}%` }}
                />
              </div>
            )}
          </div>

          {/* Arrow connector */}
          <div className="pipeline-connector">
            <div className="connector-line" />
            <div className="connector-arrows">
              <ArrowRight size={14} className="connector-arrow-right" />
              <ArrowDownRight size={14} className="connector-arrow-down" />
            </div>
          </div>

          {/* Confirmed + Rejected outcomes */}
          <div className="pipeline-outcomes">
            <div className="pipeline-stage stage-confirmed">
              <div className="stage-icon-wrap stage-icon-green">
                <CheckCircle size={18} />
              </div>
              <div className="stage-info">
                <span className="stage-count">{confirmed}</span>
                <span className="stage-label">Confirmed</span>
              </div>
              {confirmedPct > 0 && (
                <div className="stage-bar-track">
                  <div
                    className="stage-bar-fill stage-bar-green"
                    style={{ width: `${confirmedPct}%` }}
                  />
                </div>
              )}
            </div>

            <div className="pipeline-stage stage-rejected">
              <div className="stage-icon-wrap stage-icon-red">
                <XCircle size={18} />
              </div>
              <div className="stage-info">
                <span className="stage-count">{rejected}</span>
                <span className="stage-label">Rejected</span>
              </div>
              {rejectedPct > 0 && (
                <div className="stage-bar-track">
                  <div
                    className="stage-bar-fill stage-bar-red"
                    style={{ width: `${rejectedPct}%` }}
                  />
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default TriagePipeline;
