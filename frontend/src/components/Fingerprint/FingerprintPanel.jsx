import React, { useEffect, useState, useCallback } from 'react';
import {
  Fingerprint,
  ShieldAlert,
  Activity,
  Zap,
  Target,
  Share2,
  Copy,
  Check,
  ExternalLink,
  Layers,
  Sparkles,
  Info,
} from 'lucide-react';
import {
  Radar,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  ResponsiveContainer,
  Tooltip,
} from 'recharts';
import { getCaseFingerprint } from '../../api/client';
import LoadingSkeleton from '../common/LoadingSkeleton';

export function FingerprintPanel({ caseId, onInspectCase }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [copiedHash, setCopiedHash] = useState(false);

  const loadFingerprint = useCallback(async () => {
    if (!caseId) return;
    setLoading(true);
    setError(null);
    try {
      const resp = await getCaseFingerprint(caseId);
      setData(resp.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load case fingerprint');
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    loadFingerprint();
  }, [loadFingerprint]);

  const handleCopyHash = (hash) => {
    if (!hash) return;
    navigator.clipboard.writeText(hash);
    setCopiedHash(true);
    setTimeout(() => setCopiedHash(false), 2000);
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
        <p>{error || 'No fingerprint available for this case.'}</p>
        <button className="btn btn-sm btn-secondary" onClick={loadFingerprint}>
          Retry
        </button>
      </div>
    );
  }

  const {
    radar_data = [],
    feature_vector = {},
    modus_operandi = {},
    behavioral_lookalikes = [],
  } = data;

  const {
    impersonated_target = 'Unknown',
    communication_channel = 'Unknown',
    payment_channel = 'Unknown',
    psychological_trigger = 'Unknown',
    velocity_tier = 'Unknown',
    mo_pattern_hash = 'MO-UNKNOWN',
  } = modus_operandi;

  return (
    <div className="tab-pane fingerprint-tab-pane">
      {/* Modus Operandi Hash Header */}
      <div className="fingerprint-hash-banner">
        <div className="hash-left">
          <div className="hash-icon-badge">
            <Fingerprint size={24} />
          </div>
          <div className="hash-meta">
            <div className="hash-label-row">
              <span className="hash-tag">BEHAVIORAL FINGERPRINT</span>
              <span className="hash-sub">Deterministic Modus Operandi Hash</span>
            </div>
            <div className="hash-value-row">
              <code className="mo-hash-code">{mo_pattern_hash}</code>
              <button
                className="btn-copy-hash"
                onClick={() => handleCopyHash(mo_pattern_hash)}
                title="Copy pattern hash"
              >
                {copiedHash ? <Check size={14} color="#0fa878" /> : <Copy size={14} />}
              </button>
            </div>
          </div>
        </div>

        <div className="hash-right">
          <div className="hash-stat-item">
            <span className="hash-stat-label">Extraction Tempo</span>
            <span className="hash-stat-val text-warning">{velocity_tier}</span>
          </div>
        </div>
      </div>

      {/* Top Split: Radar Chart & MO Descriptor Cards */}
      <div className="fingerprint-main-grid">
        {/* Radar Chart Card */}
        <div className="fingerprint-card radar-card">
          <div className="card-header-clean">
            <div>
              <h4>Behavioral Feature Radar</h4>
              <span className="text-muted">
                Normalized 6-axis scam execution vector (0–100)
              </span>
            </div>
          </div>

          <div className="radar-chart-wrap">
            <ResponsiveContainer width="100%" height={290}>
              <RadarChart cx="50%" cy="50%" outerRadius="75%" data={radar_data}>
                <PolarGrid stroke="rgba(255, 255, 255, 0.08)" />
                <PolarAngleAxis
                  dataKey="axis"
                  stroke="#94a3b8"
                  tick={{ fill: '#cbd5e1', fontSize: 11, fontWeight: 500 }}
                />
                <PolarRadiusAxis
                  angle={30}
                  domain={[0, 100]}
                  stroke="rgba(255, 255, 255, 0.15)"
                  tick={{ fill: '#64748b', fontSize: 9 }}
                />
                <Radar
                  name="Behavioral Score"
                  dataKey="score"
                  stroke="#2b8aed"
                  fill="#2b8aed"
                  fillOpacity={0.35}
                />
                <Tooltip
                  content={({ payload }) => {
                    if (payload && payload.length > 0) {
                      const item = payload[0].payload;
                      return (
                        <div className="chart-tooltip">
                          <strong>{item.axis}</strong>
                          <div className="tooltip-score">
                            Intensity: <span>{item.score}/100</span>
                          </div>
                          <p className="tooltip-desc">{item.description}</p>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Modus Operandi Decomposition */}
        <div className="fingerprint-card mo-decomposition-card">
          <div className="card-header-clean">
            <div>
              <h4>Modus Operandi Taxonomy</h4>
              <span className="text-muted">
                Forensic classification of execution tactics
              </span>
            </div>
          </div>

          <div className="mo-attributes-list">
            <div className="mo-attribute-row">
              <div className="mo-attr-label">
                <Target size={14} />
                <span>Impersonated Entity</span>
              </div>
              <div className="mo-attr-value">{impersonated_target}</div>
            </div>

            <div className="mo-attribute-row">
              <div className="mo-attr-label">
                <Activity size={14} />
                <span>Communication Vector</span>
              </div>
              <div className="mo-attr-value">{communication_channel}</div>
            </div>

            <div className="mo-attribute-row">
              <div className="mo-attr-label">
                <Zap size={14} />
                <span>Payment Channel</span>
              </div>
              <div className="mo-attr-value">{payment_channel}</div>
            </div>

            <div className="mo-attribute-row">
              <div className="mo-attr-label">
                <ShieldAlert size={14} />
                <span>Psychological Lever</span>
              </div>
              <div className="mo-attr-value text-danger">{psychological_trigger}</div>
            </div>
          </div>

          {/* Dimension Intensity Mini-Gauges */}
          <div className="dimension-gauges-block">
            <h5 className="subhead-small">Dimension Intensities:</h5>
            <div className="gauge-grid">
              {radar_data.map((dim) => (
                <div key={dim.key} className="gauge-item">
                  <div className="gauge-item-header">
                    <span className="gauge-name">{dim.axis}</span>
                    <span className="gauge-val">{dim.score}</span>
                  </div>
                  <div className="gauge-bar-track">
                    <div
                      className={`gauge-bar-fill ${
                        dim.score >= 80 ? 'fill-danger' : dim.score >= 50 ? 'fill-warning' : 'fill-blue'
                      }`}
                      style={{ width: `${dim.score}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Behavioral Lookalikes Across Database */}
      <div className="fingerprint-lookalikes-section">
        <div className="section-title-row">
          <div>
            <div className="title-with-badge">
              <h3>Behavioral Lookalikes Across Repository</h3>
              <span className="badge-similarity-count">
                {behavioral_lookalikes.length} High-Affinity Matches
              </span>
            </div>
            <span className="text-muted">
              Detects cases with matching fraud mechanics even with zero shared phone numbers or accounts
            </span>
          </div>
        </div>

        {behavioral_lookalikes.length > 0 ? (
          <div className="lookalikes-grid">
            {behavioral_lookalikes.map((cand) => {
              const isHigh = cand.similarity_score >= 85;
              return (
                <div key={cand.case_id} className="lookalike-card">
                  <div className="lookalike-card-header">
                    <div className="lookalike-id-block">
                      <span className="lookalike-id">Case #{cand.case_id.slice(0, 8)}</span>
                      <span className={`priority-pill priority-${cand.priority_tier?.toLowerCase()}`}>
                        {cand.priority_tier}
                      </span>
                    </div>

                    <div className={`similarity-score-badge ${isHigh ? 'sim-high' : 'sim-med'}`}>
                      <Sparkles size={12} />
                      <span>{cand.similarity_score}% Match</span>
                    </div>
                  </div>

                  <div className="lookalike-target-line">
                    <span className="text-muted">Target:</span> <strong>{cand.target}</strong>
                  </div>

                  <p className="lookalike-excerpt">{cand.complaint_excerpt}</p>

                  <div className="lookalike-tactics">
                    {cand.shared_tactics.map((tac, i) => (
                      <span key={i} className="tactic-tag">
                        {tac}
                      </span>
                    ))}
                  </div>

                  <div className="lookalike-footer">
                    <code className="mini-hash">{cand.mo_pattern_hash}</code>
                    {onInspectCase && (
                      <button
                        className="btn btn-sm btn-outline"
                        onClick={() => onInspectCase(cand.case_id)}
                      >
                        <ExternalLink size={12} />
                        <span>Inspect Case</span>
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="empty-signals-box">
            <Info size={20} />
            <p>No behavioral lookalikes identified in repository yet.</p>
          </div>
        )}
      </div>
    </div>
  );
}

export default FingerprintPanel;
