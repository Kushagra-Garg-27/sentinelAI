import React, { useEffect, useState, useMemo } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Inbox,
  Search,
  Sparkles,
  PlusCircle,
  Zap,
} from 'lucide-react';
import { useCases } from '../../hooks/useCases';
import CaseDetailModal from './CaseDetailModal';
import LoadingSkeleton from '../common/LoadingSkeleton';

export function QueuePage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const {
    cases,
    loading,
    error,
    pollNotice,
    selectedCase,
    caseGraph,
    analyzingId,
    analyzingElapsed,
    actionLoading,
    fetchCases,
    selectCaseById,
    runAnalysis,
    recordDecision,
    seedDemo,
  } = useCases();

  const [statusFilter, setStatusFilter] = useState('all');
  const [tierFilter, setTierFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [seeding, setSeeding] = useState(false);

  // Initial load
  useEffect(() => {
    fetchCases();
  }, [fetchCases]);

  // Open modal if ?caseId is in URL
  useEffect(() => {
    const caseIdParam = searchParams.get('caseId');
    if (caseIdParam) {
      selectCaseById(caseIdParam);
    }
  }, [searchParams, selectCaseById]);

  const handleSelectCase = (caseId) => {
    setSearchParams({ caseId });
    selectCaseById(caseId);
  };

  const handleCloseModal = () => {
    setSearchParams({});
    selectCaseById(null);
  };

  const handleSeedDemo = async () => {
    setSeeding(true);
    try {
      await seedDemo();
    } finally {
      setSeeding(false);
    }
  };

  // Filter cases client-side
  const filteredCases = useMemo(() => {
    return cases.filter((c) => {
      // Status filter
      if (statusFilter !== 'all' && c.status !== statusFilter) {
        return false;
      }
      // Tier filter
      if (tierFilter !== 'all') {
        if (tierFilter === 'UNASSESSED' && c.priority_tier !== null && c.priority_tier !== undefined) {
          return false;
        }
        if (tierFilter !== 'UNASSESSED' && c.priority_tier?.toUpperCase() !== tierFilter) {
          return false;
        }
      }
      // Search query
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchesId = c.id.toLowerCase().includes(q);
        const matchesText = c.complaint_text?.toLowerCase().includes(q);
        return matchesId || matchesText;
      }
      return true;
    });
  }, [cases, statusFilter, tierFilter, searchQuery]);

  return (
    <div className="page-container queue-page">
      {/* Page Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Operational Incident Queue</h1>
          <p className="page-subtitle">
            Triage submitted cybercrime evidence, execute 4-agent threat fusion, and govern watchlist promotions
          </p>
        </div>
        <div className="header-actions">
          <button
            className="btn btn-secondary"
            onClick={handleSeedDemo}
            disabled={seeding || loading}
          >
            <Sparkles size={16} />
            <span>{seeding ? 'Seeding Demo Cases...' : 'Seed Demo Data'}</span>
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

      {/* Filter and Search Bar */}
      <div className="queue-filter-bar">
        <div className="search-box">
          <Search size={16} className="search-icon" />
          <input
            type="text"
            placeholder="Search by case ID or complaint text..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="search-input"
          />
        </div>

        <div className="filter-group">
          <div className="select-wrap">
            <span className="filter-label">Status:</span>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="filter-select"
            >
              <option value="all">All Statuses</option>
              <option value="submitted">Submitted</option>
              <option value="confirmed">Confirmed Fraud</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>

          <div className="select-wrap">
            <span className="filter-label">Priority Tier:</span>
            <select
              value={tierFilter}
              onChange={(e) => setTierFilter(e.target.value)}
              className="filter-select"
            >
              <option value="all">All Tiers</option>
              <option value="HIGH">High Priority</option>
              <option value="MEDIUM">Medium Priority</option>
              <option value="LOW">Low Priority</option>
              <option value="UNASSESSED">Unassessed</option>
            </select>
          </div>
        </div>
      </div>

      {/* Case Table / List */}
      <div className="queue-table-card">
        {loading && cases.length === 0 ? (
          <LoadingSkeleton rows={6} type="table" />
        ) : filteredCases.length > 0 ? (
          <div className="table-responsive">
            <table className="queue-table">
              <thead>
                <tr>
                  <th>Case Identifier</th>
                  <th>Submitted At</th>
                  <th>Evidence Narrative</th>
                  <th>Priority Tier</th>
                  <th>Threat Score</th>
                  <th>Status</th>
                  <th className="th-actions">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredCases.map((c) => {
                  const isAnalyzing = analyzingId === c.id;
                  return (
                    <tr
                      key={c.id}
                      className="queue-row"
                      onClick={() => handleSelectCase(c.id)}
                    >
                      <td className="cell-id">
                        <span className="code-id">#{c.id.slice(0, 8)}</span>
                      </td>
                      <td className="cell-date">
                        {new Date(c.submitted_at).toLocaleString([], {
                          month: 'short',
                          day: 'numeric',
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </td>
                      <td className="cell-preview">
                        <div className="complaint-snippet">
                          {c.complaint_text ||
                            (c.audio_file_ref
                              ? '🎙️ Audio Recording Evidence'
                              : '📸 Screenshot Evidence')}
                        </div>
                      </td>
                      <td className="cell-tier">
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
                      <td className="cell-score">
                        {c.risk_score !== null && c.risk_score !== undefined ? (
                          <span className="risk-score-pill">
                            <strong>{c.risk_score}</strong> / 100
                          </span>
                        ) : (
                          <span className="text-muted">—</span>
                        )}
                      </td>
                      <td className="cell-status">
                        <span className={`status-badge status-${c.status}`}>
                          {c.status === 'confirmed'
                            ? 'ANALYST CONFIRMED'
                            : c.status === 'rejected'
                            ? 'ANALYST REJECTED'
                            : 'AI PENDING REVIEW'}
                        </span>
                        {isAnalyzing && (
                          <span className="processing-row-badge" data-testid="processing-indicator">
                            Analyzing... {analyzingElapsed}s
                          </span>
                        )}
                        {c.pipeline_metadata?.explanation_refresh_pending && (
                          <span className="processing-row-badge" data-testid="explanation-refresh-indicator">
                            Explanation refreshing…
                          </span>
                        )}
                        {(c.degraded ||
                          c.partial_analysis ||
                          c.pipeline_metadata?.degraded ||
                          c.pipeline_metadata?.partial_analysis) && (
                          <span
                            className="degraded-badge"
                            title="Degraded: heuristic fallback or partial analysis"
                          >
                            Degraded: heuristic fallback
                          </span>
                        )}
                      </td>
                      <td
                        className="cell-actions"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="row-actions-group">
                          <button
                            className="btn btn-xs btn-outline"
                            onClick={() => handleSelectCase(c.id)}
                          >
                            Inspect
                          </button>
                          <button
                            className="btn btn-xs btn-primary"
                            onClick={() => runAnalysis(c.id)}
                            disabled={isAnalyzing}
                            title="Execute LangGraph 4-Agent Pipeline"
                          >
                            <Zap size={12} className={isAnalyzing ? 'spin' : ''} />
                            <span>{isAnalyzing ? `Running... ${analyzingElapsed}s` : 'Analyze'}</span>
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="queue-empty-box">
            <Inbox size={36} />
            <h3>No matching incident cases found</h3>
            <p>Adjust your search filters or seed demo incidents to begin triaging.</p>
            <button
              className="btn btn-primary"
              onClick={handleSeedDemo}
              disabled={seeding}
            >
              <Sparkles size={16} />
              <span>Seed Synthetic Demo Scenarios</span>
            </button>
          </div>
        )}
      </div>

      {pollNotice && (
        <div className="alert alert-info" role="status">
          <span>{pollNotice}</span>
        </div>
      )}

      {/* Case Detail Modal */}
      {selectedCase && (
        <CaseDetailModal
          caseData={selectedCase}
          graphData={caseGraph}
          onClose={handleCloseModal}
          onAnalyze={runAnalysis}
          onDecision={recordDecision}
          analyzing={analyzingId === selectedCase.id}
          analyzingElapsed={analyzingId === selectedCase.id ? analyzingElapsed : 0}
          actionLoading={actionLoading}
        />
      )}
    </div>
  );
}

export default QueuePage;
