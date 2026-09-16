import React from 'react';
import {
  AlertTriangle,
  CheckCircle,
  Share2,
  Cpu,
  Clock,
  CheckCircle2,
} from 'lucide-react';

export function ThreatFusionCard({ caseData }) {
  if (!caseData || caseData.risk_score === null || caseData.risk_score === undefined) {
    return null;
  }

  const { risk_score, priority_tier = 'LOW', explanation, cluster_id, pipeline_metadata } = caseData;

  const getTierDetails = (tier) => {
    switch (tier?.toUpperCase()) {
      case 'HIGH':
      case 'CRITICAL':
        return {
          label: 'CRITICAL / HIGH PRIORITY',
          badgeClass: 'badge-critical',
          radialClass: 'radial-critical',
          icon: AlertTriangle,
        };
      case 'MEDIUM':
        return {
          label: 'ELEVATED RISK',
          badgeClass: 'badge-elevated',
          radialClass: 'radial-medium',
          icon: AlertTriangle,
        };
      default:
        return {
          label: 'BASELINE / LOW RISK',
          badgeClass: 'badge-nominal',
          radialClass: 'radial-low',
          icon: CheckCircle,
        };
    }
  };

  const tier = getTierDetails(priority_tier);
  const TierIcon = tier.icon;

  const stageTimings = pipeline_metadata?.stage_timings_ms || {};
  const totalMs = pipeline_metadata?.total_duration_ms;

  return (
    <div className="threat-fusion-card">
      <div className="threat-header-flex">
        {/* Left: Score Badge */}
        <div className={`threat-score-radial ${tier.radialClass}`}>
          <span className="radial-score-val">{risk_score}</span>
          <span className="radial-score-sub">/ 100 RISK</span>
        </div>

        {/* Center: Threat Tier & Cluster */}
        <div className="threat-meta-col">
          <div className="threat-badges-row">
            <span className={`priority-tier-pill ${tier.badgeClass}`}>
              <TierIcon size={14} />
              <span>{tier.label} ({priority_tier})</span>
            </span>

            {cluster_id && (
              <span className="cluster-badge-pill">
                <Share2 size={13} />
                <span>Syndicate Cluster #{String(cluster_id).slice(0, 8)}</span>
              </span>
            )}

            {pipeline_metadata?.orchestrator && (
              <span className="orchestrator-pill">
                <Cpu size={13} />
                <span>{pipeline_metadata.orchestrator}</span>
              </span>
            )}
          </div>

          <p className="threat-subtitle">
            Auditable mathematical threat index fused from linguistic coercion markers,
            typology classification, and Louvain network community density.
          </p>

          {/* Pipeline stage timings if available */}
          {Object.keys(stageTimings).length > 0 && (
            <div className="pipeline-stages-tracker">
              <div className="stages-header">
                <Clock size={12} />
                <span>Execution Telemetry {totalMs ? `(${totalMs}ms total)` : ''}:</span>
              </div>
              <div className="stages-chips">
                {Object.entries(stageTimings).map(([stage, dur]) => (
                  <span key={stage} className="stage-chip">
                    <CheckCircle2 size={10} className="chip-check" />
                    {stage.replace(/_/g, ' ')}: <strong>{dur}ms</strong>
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Grounded narrative explanation */}
      {explanation && (
        <div className="threat-explanation-box">
          <div className="explanation-title">Threat Fusion Intelligence Rationale:</div>
          <p className="explanation-body">{explanation}</p>
        </div>
      )}
    </div>
  );
}

export default ThreatFusionCard;
