import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts';
import {
  ShieldAlert,
  Inbox,
  Share2,
  ListFilter,
  PlusCircle,
  Database,
  Sparkles,
  ArrowUpRight,
  Clock,
} from 'lucide-react';
import { getStats, seedDemoCases } from '../../api/client';
import StatCard from '../common/StatCard';
import LoadingSkeleton from '../common/LoadingSkeleton';

const TYPOLOGY_COLORS = ['#3b82f6', '#ef4444', '#f59e0b', '#8b5cf6', '#10b981', '#06b6d4'];
const RISK_BAR_COLOR = '#6366f1';

export function DashboardPage() {
  const navigate = useNavigate();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [seeding, setSeeding] = useState(false);

  const loadStats = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await getStats();
      setStats(resp.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load dashboard metrics');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadStats();
  }, [loadStats]);

  const handleSeedDemo = async () => {
    setSeeding(true);
    try {
      await seedDemoCases();
      await loadStats();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to seed demo data');
    } finally {
      setSeeding(false);
    }
  };

  if (loading && !stats) {
    return (
      <div className="page-container">
        <div className="page-header">
          <div>
            <h1 className="page-title">Executive Intelligence Dashboard</h1>
            <p className="page-subtitle">Aggregated threat posture and active cybercrime syndicates</p>
          </div>
        </div>
        <LoadingSkeleton rows={4} type="card" />
      </div>
    );
  }

  const highPriorityCount =
    (stats?.by_priority?.CRITICAL || 0) + (stats?.by_priority?.HIGH || 0);

  const typologyData = (stats?.typology_distribution || [])
    .filter((t) => t.count > 0)
    .map((t) => ({
      name: t.name,
      value: t.count,
    }));

  const riskHistogramData = stats?.risk_score_histogram || [];

  return (
    <div className="page-container dashboard-page">
      {/* Top Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Executive Intelligence Dashboard</h1>
          <p className="page-subtitle">
            Real-time multi-agent triage metrics, typology trends, and watchlist tracking
          </p>
        </div>
        <div className="header-actions">
          <button
            className="btn btn-secondary"
            onClick={handleSeedDemo}
            disabled={seeding}
          >
            <Sparkles size={16} />
            <span>{seeding ? 'Seeding Scenarios...' : 'Seed Demo Data'}</span>
          </button>
          <button
            className="btn btn-primary"
            onClick={() => navigate('/intake')}
          >
            <PlusCircle size={16} />
            <span>Submit Evidence</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="alert alert-danger">
          <span>{error}</span>
        </div>
      )}

      {/* KPI Stats Grid */}
      <div className="stats-kpi-grid">
        <StatCard
          icon={Inbox}
          label="TOTAL CASES"
          value={stats?.total_cases || 0}
          subtext={`${stats?.by_status?.submitted || 0} pending triage`}
          accentColor="primary"
          onClick={() => navigate('/queue')}
        />
        <StatCard
          icon={ShieldAlert}
          label="HIGH & CRITICAL ALERTS"
          value={highPriorityCount}
          badge={highPriorityCount > 0 ? 'Action Required' : 'Nominal'}
          badgeType={highPriorityCount > 0 ? 'danger' : 'success'}
          accentColor="red"
          onClick={() => navigate('/queue')}
        />
        <StatCard
          icon={Database}
          label="CONFIRMED WATCHLIST TARGETS"
          value={stats?.watchlist_count || 0}
          subtext="Phones, UPI IDs & Bank Accounts"
          accentColor="amber"
          onClick={() => navigate('/watchlist')}
        />
        <StatCard
          icon={Share2}
          label="SYNDICATE CLUSTERS"
          value={stats?.cluster_count || 0}
          badge="Louvain Clustered"
          badgeType="info"
          accentColor="purple"
          onClick={() => navigate('/queue')}
        />
      </div>

      {/* Charts Section */}
      <div className="dashboard-charts-grid">
        {/* Risk Score Distribution */}
        <div className="dashboard-chart-card">
          <div className="chart-header">
            <div>
              <h3 className="chart-title">Risk Score Distribution</h3>
              <span className="chart-subtitle">Cases bucketed by Threat Fusion index (0-100)</span>
            </div>
          </div>
          <div className="chart-content">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart
                data={riskHistogramData}
                margin={{ top: 10, right: 20, left: -10, bottom: 0 }}
              >
                <XAxis dataKey="range" stroke="#64748b" fontSize={12} />
                <YAxis stroke="#64748b" fontSize={12} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    borderRadius: '8px',
                    color: '#f8fafc',
                  }}
                />
                <Bar
                  dataKey="count"
                  fill={RISK_BAR_COLOR}
                  radius={[6, 6, 0, 0]}
                  name="Cases"
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Fraud Typology Breakdown */}
        <div className="dashboard-chart-card">
          <div className="chart-header">
            <div>
              <h3 className="chart-title">Typology Distribution</h3>
              <span className="chart-subtitle">Extracted cybercrime categorization breakdown</span>
            </div>
          </div>
          <div className="chart-content">
            {typologyData.length > 0 ? (
              <ResponsiveContainer width="100%" height={260}>
                <PieChart>
                  <Pie
                    data={typologyData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={55}
                    outerRadius={85}
                    paddingAngle={4}
                  >
                    {typologyData.map((entry, index) => (
                      <Cell
                        key={`cell-${index}`}
                        fill={TYPOLOGY_COLORS[index % TYPOLOGY_COLORS.length]}
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      borderRadius: '8px',
                      color: '#f8fafc',
                    }}
                  />
                  <Legend
                    verticalAlign="bottom"
                    height={36}
                    wrapperStyle={{ fontSize: '12px', color: '#94a3b8' }}
                  />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="chart-empty-state">
                <ListFilter size={32} />
                <p>No analyzed typologies detected yet.</p>
                <button
                  className="btn btn-sm btn-secondary"
                  onClick={handleSeedDemo}
                >
                  Load Demo Typologies
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recent Activity Table Card */}
      <div className="dashboard-activity-card">
        <div className="activity-card-header">
          <div>
            <h3 className="chart-title">Recent Intelligence Ingestions</h3>
            <span className="chart-subtitle">Latest case reports submitted for multi-agent triage</span>
          </div>
          <button
            className="btn btn-sm btn-ghost"
            onClick={() => navigate('/queue')}
          >
            <span>View Full Queue</span>
            <ArrowUpRight size={14} />
          </button>
        </div>

        <div className="activity-table-wrap">
          {stats?.recent_cases?.length > 0 ? (
            <table className="activity-table">
              <thead>
                <tr>
                  <th>Case Identifier</th>
                  <th>Complaint Evidence Snippet</th>
                  <th>Priority Tier</th>
                  <th>Threat Score</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {stats.recent_cases.map((rc) => (
                  <tr key={rc.id}>
                    <td>
                      <span className="code-id">#{rc.id.slice(0, 8)}</span>
                    </td>
                    <td className="table-snippet-cell">
                      {rc.complaint_preview || 'Audio / Screenshot evidence item'}
                    </td>
                    <td>
                      {rc.priority_tier ? (
                        <span className={`badge-tier tier-${rc.priority_tier.toLowerCase()}`}>
                          {rc.priority_tier}
                        </span>
                      ) : (
                        <span className="badge-tier tier-pending">UNASSESSED</span>
                      )}
                    </td>
                    <td>
                      {rc.risk_score !== null ? (
                        <span className="risk-score-pill">
                          <strong>{rc.risk_score}</strong> / 100
                        </span>
                      ) : (
                        <span className="text-muted">—</span>
                      )}
                    </td>
                    <td>
                      <span className={`status-badge status-${rc.status}`}>
                        {rc.status.toUpperCase()}
                      </span>
                    </td>
                    <td>
                      <button
                        className="btn btn-xs btn-outline"
                        onClick={() => navigate(`/queue?caseId=${rc.id}`)}
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="empty-activity-box">
              <Clock size={28} />
              <p>No recent cases found in local database.</p>
              <button
                className="btn btn-sm btn-primary"
                onClick={handleSeedDemo}
              >
                Seed Demo Incidents
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default DashboardPage;
