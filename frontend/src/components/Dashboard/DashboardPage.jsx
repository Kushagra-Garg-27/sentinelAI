import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Files,
  AlertTriangle,
  Clock,
  Network,
  RefreshCw,
  FilePlus2,
  ArrowRight,
  ShieldCheck,
} from 'lucide-react';
import { getCommandCenter, getStats, getCases } from '../../api/client';
import LoadingSkeleton from '../common/LoadingSkeleton';

function extractCaseTitle(c) {
  if (!c) return 'Untitled complaint';
  const typologySig = Array.isArray(c.signals)
    ? c.signals.find((s) => s?.type === 'typology')
    : null;
  const typoLabel =
    typologySig?.metadata?.typology_label || typologySig?.metadata?.typology;
  if (typoLabel && typoLabel !== 'legitimate') {
    return String(typoLabel).replace(/_/g, ' ').replace(/\b\w/g, (ch) => ch.toUpperCase());
  }
  if (typoLabel === 'legitimate') {
    return 'Routine / Legitimate Inquiry';
  }
  const text = (c.complaint_text || '').trim();
  if (text) {
    const firstLine = text.split('\n')[0].trim();
    return firstLine.length > 64 ? `${firstLine.slice(0, 64)}...` : firstLine;
  }
  if (c.audio_file_ref) return 'Audio Evidence Submission';
  if (c.screenshot_file_ref) return 'Document / Screenshot Evidence';
  return 'Registered Complaint';
}

function formatStatusLabel(c) {
  if (c.status === 'confirmed') return { text: 'Confirmed Fraud', cls: 'is-confirmed' };
  if (c.status === 'rejected') return { text: 'Rejected', cls: 'is-rejected' };
  if (c.status === 'processing') return { text: 'Processing', cls: 'is-processing' };
  if (c.degraded || c.partial_analysis) return { text: 'Requires Attention', cls: 'is-degraded' };
  if (c.risk_score !== null && c.risk_score !== undefined) {
    return { text: 'Pending Review', cls: '' };
  }
  return { text: 'Awaiting Analysis', cls: 'is-info' };
}

export function DashboardPage() {
  const navigate = useNavigate();
  const [stats, setStats] = useState(null);
  const [commandCenter, setCommandCenter] = useState(null);
  const [recentCases, setRecentCases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  const loadData = useCallback(async (isManualRefresh = false) => {
    if (isManualRefresh) setRefreshing(true);
    else setLoading(true);
    setError(null);
    try {
      const [statsResp, ccResp, casesResp] = await Promise.all([
        getStats(),
        getCommandCenter(),
        getCases(),
      ]);
      setStats(statsResp.data);
      setCommandCenter(ccResp.data);
      setRecentCases(casesResp.data?.cases || []);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          'Unable to load overview metrics from the backend service. Retry in a moment.'
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadData(false);
  }, [loadData]);

  // Compute connected cases accurately from network links & cluster assignments
  const connectedCount = useMemo(() => {
    const connectedIds = new Set();
    const nodes = commandCenter?.network?.nodes || [];
    const edges = commandCenter?.network?.edges || [];
    const caseNodes = new Set(nodes.filter((n) => n.type === 'case').map((n) => n.id));
    const entityToCases = new Map();

    for (const edge of edges) {
      const s = typeof edge.source === 'object' ? edge.source.id : edge.source;
      const t = typeof edge.target === 'object' ? edge.target.id : edge.target;
      if (caseNodes.has(s) && !caseNodes.has(t)) {
        if (!entityToCases.has(t)) entityToCases.set(t, new Set());
        entityToCases.get(t).add(s);
      } else if (caseNodes.has(t) && !caseNodes.has(s)) {
        if (!entityToCases.has(s)) entityToCases.set(s, new Set());
        entityToCases.get(s).add(t);
      }
    }
    for (const linkedSet of entityToCases.values()) {
      if (linkedSet.size > 1) {
        for (const cid of linkedSet) connectedIds.add(cid);
      }
    }
    for (const c of recentCases) {
      if (c.cluster_id) connectedIds.add(c.id);
    }
    return connectedIds.size;
  }, [commandCenter, recentCases]);

  const totalComplaints = stats?.total_cases ?? 0;
  const highRiskCount =
    (stats?.by_priority?.HIGH ?? 0) + (stats?.by_priority?.CRITICAL ?? 0);
  const mediumRiskCount = stats?.by_priority?.MEDIUM ?? 0;
  const lowRiskCount = stats?.by_priority?.LOW ?? 0;
  const pendingReviewCount = stats?.by_status?.submitted ?? 0;
  const clusterCount = stats?.cluster_count ?? commandCenter?.summary?.cluster_count ?? 0;

  const assessedTotal = highRiskCount + mediumRiskCount + lowRiskCount;
  const highPct = assessedTotal > 0 ? (highRiskCount / assessedTotal) * 100 : 0;
  const mediumPct = assessedTotal > 0 ? (mediumRiskCount / assessedTotal) * 100 : 0;
  const lowPct = assessedTotal > 0 ? (lowRiskCount / assessedTotal) * 100 : 0;

  const recentRows = useMemo(() => {
    return [...recentCases]
      .sort((a, b) => new Date(b.submitted_at) - new Date(a.submitted_at))
      .slice(0, 7);
  }, [recentCases]);

  const attentionCases = useMemo(() => {
    const fromApi = commandCenter?.priority_cases || [];
    if (fromApi.length > 0) return fromApi;
    return recentCases
      .filter((c) => c.status === 'submitted' || c.status === 'processing')
      .slice(0, 4)
      .map((c) => ({
        id: c.id,
        risk_score: c.risk_score,
        priority_tier: c.priority_tier,
        status: c.status,
        complaint_preview: c.complaint_text,
        signal_reasons: [],
      }));
  }, [commandCenter, recentCases]);

  if (loading && !stats) {
    return (
      <div className="page-container">
        <div className="page-header">
          <div>
            <h1 className="page-title">Investigation Overview</h1>
            <p className="page-subtitle">
              Complaint monitoring, risk assessment and connected intelligence
            </p>
          </div>
        </div>
        <LoadingSkeleton rows={4} type="card" />
      </div>
    );
  }

  return (
    <div className="page-container overview-page">
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Investigation Overview</h1>
          <p className="page-subtitle">
            Complaint monitoring, risk assessment and connected intelligence
          </p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => loadData(true)}
            disabled={refreshing}
          >
            <RefreshCw size={15} className={refreshing ? 'spin' : ''} />
            <span>{refreshing ? 'Refreshing...' : 'Refresh'}</span>
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => navigate('/intake')}
          >
            <FilePlus2 size={15} />
            <span>New Complaint</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="alert alert-danger" role="alert" style={{ marginBottom: 20 }}>
          <span>{error}</span>
          <button
            type="button"
            className="btn btn-xs btn-secondary"
            onClick={() => loadData(true)}
          >
            Retry
          </button>
        </div>
      )}

      {/* Row 1 — Four Primary Summary Cards */}
      <section className="ws-kpi-grid" aria-label="Workspace Summary Metrics">
        <div className="ws-kpi-card">
          <div className="ws-kpi-top">
            <span>Total Complaints</span>
            <Files size={16} strokeWidth={1.85} />
          </div>
          <div className="ws-kpi-value">{totalComplaints}</div>
          <p className="ws-kpi-desc">
            Registered synthetic complaints persisted in PostgreSQL
          </p>
        </div>

        <div className="ws-kpi-card">
          <div className="ws-kpi-top">
            <span>High-Risk Cases</span>
            <AlertTriangle size={16} strokeWidth={1.85} style={{ color: 'var(--risk-high)' }} />
          </div>
          <div className="ws-kpi-value">{highRiskCount}</div>
          <p className="ws-kpi-desc">
            Deterministic priority score 75–100 (HIGH tier)
          </p>
        </div>

        <div className="ws-kpi-card">
          <div className="ws-kpi-top">
            <span>Pending Review</span>
            <Clock size={16} strokeWidth={1.85} style={{ color: 'var(--risk-medium)' }} />
          </div>
          <div className="ws-kpi-value">{pendingReviewCount}</div>
          <p className="ws-kpi-desc">
            Awaiting analyst confirmation or rejection
          </p>
        </div>

        <div className="ws-kpi-card">
          <div className="ws-kpi-top">
            <span>Connected Cases</span>
            <Network size={16} strokeWidth={1.85} style={{ color: 'var(--state-info)' }} />
          </div>
          <div className="ws-kpi-value">{connectedCount}</div>
          <p className="ws-kpi-desc">
            Cases sharing normalized identifiers ({clusterCount} cluster{clusterCount === 1 ? '' : 's'})
          </p>
        </div>
      </section>

      {/* Row 2 — Risk Distribution (40%) + Recent Complaints (60%) */}
      <section className="ws-overview-row2" aria-label="Risk Distribution and Recent Complaints">
        <div className="ws-card">
          <div className="ws-card-header">
            <h2 className="ws-card-title">Risk Distribution</h2>
            <span className="ws-case-id">{assessedTotal} assessed</span>
          </div>

          <div className="ws-stacked-bar" aria-label="Risk tier proportion bar">
            {assessedTotal > 0 ? (
              <>
                {lowPct > 0 && (
                  <div
                    className="ws-bar-fill is-low"
                    style={{ width: `${lowPct}%` }}
                    title={`LOW: ${lowRiskCount}`}
                  />
                )}
                {mediumPct > 0 && (
                  <div
                    className="ws-bar-fill is-medium"
                    style={{ width: `${mediumPct}%` }}
                    title={`MEDIUM: ${mediumRiskCount}`}
                  />
                )}
                {highPct > 0 && (
                  <div
                    className="ws-bar-fill is-high"
                    style={{ width: `${highPct}%` }}
                    title={`HIGH: ${highRiskCount}`}
                  />
                )}
              </>
            ) : null}
          </div>

          <div className="ws-risk-dist-list">
            <div className="ws-risk-dist-row">
              <div className="ws-risk-dist-meta">
                <span className="badge-tier tier-high">HIGH (75–100)</span>
                <span className="ws-risk-dist-count">{highRiskCount}</span>
              </div>
              <div className="ws-bar-track">
                <div className="ws-bar-fill is-high" style={{ width: `${highPct}%` }} />
              </div>
            </div>

            <div className="ws-risk-dist-row">
              <div className="ws-risk-dist-meta">
                <span className="badge-tier tier-medium">MEDIUM (45–74)</span>
                <span className="ws-risk-dist-count">{mediumRiskCount}</span>
              </div>
              <div className="ws-bar-track">
                <div className="ws-bar-fill is-medium" style={{ width: `${mediumPct}%` }} />
              </div>
            </div>

            <div className="ws-risk-dist-row">
              <div className="ws-risk-dist-meta">
                <span className="badge-tier tier-low">LOW (0–44)</span>
                <span className="ws-risk-dist-count">{lowRiskCount}</span>
              </div>
              <div className="ws-bar-track">
                <div className="ws-bar-fill is-low" style={{ width: `${lowPct}%` }} />
              </div>
            </div>
          </div>

          {totalComplaints > assessedTotal && (
            <p className="ws-kpi-desc" style={{ marginTop: 16 }}>
              {totalComplaints - assessedTotal} complaint(s) have not completed risk assessment yet.
            </p>
          )}
        </div>

        <div className="ws-card">
          <div className="ws-card-header">
            <h2 className="ws-card-title">Recent Complaints</h2>
            <button
              type="button"
              className="btn btn-xs btn-secondary"
              onClick={() => navigate('/queue')}
            >
              <span>View all</span>
              <ArrowRight size={13} />
            </button>
          </div>

          {recentRows.length > 0 ? (
            <div className="ws-table-wrap">
              <table className="ws-table">
                <thead>
                  <tr>
                    <th>Case ID</th>
                    <th>Complaint / Category</th>
                    <th>Risk Level</th>
                    <th>Status</th>
                    <th>Updated</th>
                  </tr>
                </thead>
                <tbody>
                  {recentRows.map((c) => {
                    const statusMeta = formatStatusLabel(c);
                    return (
                      <tr
                        key={c.id}
                        className="ws-clickable-row"
                        onClick={() => navigate(`/cases/${c.id}`)}
                      >
                        <td>
                          <button
                            type="button"
                            className="ws-id-link"
                            onClick={(e) => {
                              e.stopPropagation();
                              navigate(`/cases/${c.id}`);
                            }}
                          >
                            #{c.id.slice(0, 8)}
                          </button>
                        </td>
                        <td>
                          <div className="ws-cell-clamp">{extractCaseTitle(c)}</div>
                        </td>
                        <td>
                          {c.priority_tier ? (
                            <span
                              className={`badge-tier tier-${c.priority_tier.toLowerCase()}`}
                            >
                              {c.priority_tier}
                            </span>
                          ) : (
                            <span className="badge-tier tier-pending">UNASSESSED</span>
                          )}
                        </td>
                        <td>
                          <span className={`ws-status-pill ${statusMeta.cls}`}>
                            {statusMeta.text}
                          </span>
                        </td>
                        <td className="ws-mono" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                          {new Date(c.submitted_at).toLocaleDateString()}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="ws-empty-state">
              <Files size={28} />
              <h3>No complaints registered</h3>
              <p>Create a complaint to begin an investigation.</p>
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={() => navigate('/intake')}
              >
                New Complaint
              </button>
            </div>
          )}
        </div>
      </section>

      {/* Row 3 — Needs Attention */}
      <section className="ws-card" aria-label="Cases Needing Analyst Attention">
        <div className="ws-card-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <h2 className="ws-card-title">Needs Attention</h2>
            <span className="ws-kpi-desc" style={{ margin: 0 }}>
              Submitted cases requiring human review
            </span>
          </div>
          <button
            type="button"
            className="btn btn-xs btn-secondary"
            onClick={() => navigate('/graph')}
          >
            <Network size={13} />
            <span>Open Network Graph</span>
          </button>
        </div>

        {attentionCases.length > 0 ? (
          <div className="ws-attention-grid">
            {attentionCases.map((item) => {
              const tier = (item.priority_tier || 'PENDING').toUpperCase();
              const tierCls =
                tier === 'HIGH' || tier === 'CRITICAL'
                  ? 'tier-high'
                  : tier === 'MEDIUM'
                  ? 'tier-medium'
                  : tier === 'LOW'
                  ? 'tier-low'
                  : 'tier-pending';
              const topReason =
                item.signal_reasons?.[0]?.label ||
                (item.status === 'processing'
                  ? 'Local intelligence pipeline processing'
                  : 'Awaiting analyst confirmation');

              return (
                <div key={item.id} className="ws-attention-card">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <span className="ws-case-id">Case #{item.id.slice(0, 8)}</span>
                    <span className={`badge-tier ${tierCls}`}>
                      {tier} {item.risk_score !== null && item.risk_score !== undefined ? `(${item.risk_score})` : ''}
                    </span>
                  </div>
                  <div style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-primary)' }}>
                    {(item.complaint_preview || 'Registered cybercrime complaint').slice(0, 95)}
                    {(item.complaint_preview || '').length > 95 ? '...' : ''}
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                    {topReason}
                  </div>
                  <div style={{ marginTop: 'auto', paddingTop: 6 }}>
                    <button
                      type="button"
                      className="btn btn-sm btn-secondary btn-block"
                      onClick={() => navigate(`/cases/${item.id}`)}
                    >
                      <span>Open Case</span>
                      <ArrowRight size={14} />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="ws-empty-state">
            <ShieldCheck size={28} />
            <h3>No cases awaiting attention</h3>
            <p>All currently assessed complaints have been reviewed by an analyst.</p>
          </div>
        )}
      </section>
    </div>
  );
}

export default DashboardPage;
