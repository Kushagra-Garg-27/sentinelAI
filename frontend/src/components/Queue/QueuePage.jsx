import React, { useEffect, useState, useMemo } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Files,
  Search,
  FilePlus2,
  RotateCcw,
  RefreshCw,
} from 'lucide-react';
import { useCases } from '../../hooks/useCases';
import CaseDetailModal from './CaseDetailModal';
import LoadingSkeleton from '../common/LoadingSkeleton';

const PAGE_SIZE = 15;

function getComplaintTitle(c) {
  const typologySig = Array.isArray(c.signals)
    ? c.signals.find((s) => s?.type === 'typology')
    : null;
  const label = typologySig?.metadata?.typology_label || typologySig?.metadata?.typology;
  const text = (c.complaint_text || '').trim();
  const preview = text
    ? text.split('\n')[0].trim()
    : c.audio_file_ref
    ? 'Audio evidence recording'
    : c.screenshot_file_ref
    ? 'Uploaded document / screenshot'
    : 'Registered complaint';

  return {
    category: label ? String(label).replace(/_/g, ' ').replace(/\b\w/g, (ch) => ch.toUpperCase()) : null,
    preview,
  };
}

function getAnalysisState(c, isActivePolling) {
  if (isActivePolling || c.status === 'processing') {
    return { key: 'processing', label: 'Processing', cls: 'is-processing' };
  }
  if (c.degraded || c.partial_analysis) {
    return { key: 'degraded', label: 'Degraded: heuristic fallback', cls: 'is-degraded' };
  }
  if (c.risk_score !== null && c.risk_score !== undefined) {
    return { key: 'completed', label: 'Completed', cls: 'is-confirmed' };
  }
  return { key: 'pending', label: 'Not Analyzed', cls: 'is-info' };
}

function getAnalystState(c) {
  if (c.status === 'confirmed') {
    return { label: 'Confirmed', cls: 'is-confirmed' };
  }
  if (c.status === 'rejected') {
    return { label: 'Rejected', cls: 'is-rejected' };
  }
  return { label: 'Pending Review', cls: '' };
}

export function QueuePage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const {
    cases,
    loading,
    error,
    selectedCase,
    caseGraph,
    analyzingId,
    analyzingElapsed,
    actionLoading,
    fetchCases,
    selectCaseById,
    runAnalysis,
    recordDecision,
  } = useCases();

  const [reviewFilter, setReviewFilter] = useState('all');
  const [tierFilter, setTierFilter] = useState('all');
  const [analysisFilter, setAnalysisFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState(() => searchParams.get('q') || '');
  const [currentPage, setCurrentPage] = useState(1);

  useEffect(() => {
    fetchCases();
  }, [fetchCases]);

  useEffect(() => {
    const qParam = searchParams.get('q');
    if (qParam !== null) {
      setSearchQuery(qParam);
    }
    const caseIdParam = searchParams.get('caseId');
    if (caseIdParam) {
      selectCaseById(caseIdParam);
    } else {
      selectCaseById(null);
    }
  }, [searchParams, selectCaseById]);

  const handleCloseModal = () => {
    const next = new URLSearchParams(searchParams);
    next.delete('caseId');
    setSearchParams(next);
    selectCaseById(null);
  };

  const handleQuickInspect = (e, caseId) => {
    e.stopPropagation();
    const next = new URLSearchParams(searchParams);
    next.set('caseId', caseId);
    setSearchParams(next);
    selectCaseById(caseId);
  };

  const handleResetFilters = () => {
    setSearchQuery('');
    setTierFilter('all');
    setAnalysisFilter('all');
    setReviewFilter('all');
    setCurrentPage(1);
    const next = new URLSearchParams(searchParams);
    next.delete('q');
    setSearchParams(next);
  };

  const filteredCases = useMemo(() => {
    return cases.filter((c) => {
      if (reviewFilter !== 'all' && c.status !== reviewFilter) {
        return false;
      }
      if (tierFilter !== 'all') {
        if (tierFilter === 'UNASSESSED' && c.priority_tier !== null && c.priority_tier !== undefined) {
          return false;
        }
        if (tierFilter !== 'UNASSESSED' && c.priority_tier?.toUpperCase() !== tierFilter) {
          return false;
        }
      }
      if (analysisFilter !== 'all') {
        const st = getAnalysisState(c, analyzingId === c.id).key;
        if (st !== analysisFilter) return false;
      }
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const txText = c.transaction_data ? JSON.stringify(c.transaction_data).toLowerCase() : '';
        const matchesId = c.id.toLowerCase().includes(q);
        const matchesComplaint = (c.complaint_text || '').toLowerCase().includes(q);
        const matchesTranscript = (c.transcript || '').toLowerCase().includes(q);
        const matchesIdentifier = txText.includes(q);
        return matchesId || matchesComplaint || matchesTranscript || matchesIdentifier;
      }
      return true;
    });
  }, [cases, reviewFilter, tierFilter, analysisFilter, searchQuery, analyzingId]);

  const totalPages = Math.max(1, Math.ceil(filteredCases.length / PAGE_SIZE));
  const safePage = Math.min(currentPage, totalPages);
  const pagedCases = useMemo(() => {
    const start = (safePage - 1) * PAGE_SIZE;
    return filteredCases.slice(start, start + PAGE_SIZE);
  }, [filteredCases, safePage]);

  const hasActiveFilter =
    searchQuery.trim() !== '' ||
    tierFilter !== 'all' ||
    analysisFilter !== 'all' ||
    reviewFilter !== 'all';

  return (
    <div className="page-container queue-page">
      {/* Page Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Complaints</h1>
          <p className="page-subtitle">
            Review, search and manage reported cybercrime incidents
          </p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => fetchCases()}
            disabled={loading}
          >
            <RefreshCw size={15} className={loading ? 'spin' : ''} />
            <span>Refresh</span>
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
        <div className="alert alert-danger" role="alert" style={{ marginBottom: 16 }}>
          <span>{error}</span>
          <button
            type="button"
            className="btn btn-xs btn-secondary"
            onClick={() => fetchCases()}
          >
            Retry
          </button>
        </div>
      )}

      {/* Search & Filters */}
      <div className="ws-filter-bar">
        <div className="search-box">
          <Search size={16} className="search-icon" aria-hidden="true" />
          <input
            type="search"
            placeholder="Search case ID, complaint text or identifier..."
            aria-label="Search case ID, complaint text or identifier"
            value={searchQuery}
            onChange={(e) => {
              setSearchQuery(e.target.value);
              setCurrentPage(1);
            }}
            className="search-input"
          />
        </div>

        <div className="filter-group" style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
          <select
            aria-label="Filter by Risk Tier"
            value={tierFilter}
            onChange={(e) => {
              setTierFilter(e.target.value);
              setCurrentPage(1);
            }}
            className="ws-filter-select"
          >
            <option value="all">Risk: All</option>
            <option value="HIGH">High</option>
            <option value="MEDIUM">Medium</option>
            <option value="LOW">Low</option>
            <option value="UNASSESSED">Unassessed</option>
          </select>

          <select
            aria-label="Filter by Analysis Status"
            value={analysisFilter}
            onChange={(e) => {
              setAnalysisFilter(e.target.value);
              setCurrentPage(1);
            }}
            className="ws-filter-select"
          >
            <option value="all">Analysis: All</option>
            <option value="completed">Completed</option>
            <option value="degraded">Degraded (Heuristic)</option>
            <option value="processing">Processing</option>
            <option value="pending">Not Analyzed</option>
          </select>

          <select
            aria-label="Filter by Analyst Review Status"
            value={reviewFilter}
            onChange={(e) => {
              setReviewFilter(e.target.value);
              setCurrentPage(1);
            }}
            className="ws-filter-select"
          >
            <option value="all">Review: All</option>
            <option value="submitted">Pending Review</option>
            <option value="confirmed">Confirmed</option>
            <option value="rejected">Rejected</option>
          </select>

          {hasActiveFilter && (
            <button
              type="button"
              className="btn btn-sm btn-secondary"
              onClick={handleResetFilters}
            >
              <RotateCcw size={14} />
              <span>Reset</span>
            </button>
          )}
        </div>
      </div>

      {/* Scope Caption */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10, fontSize: 12, color: 'var(--text-muted)' }}>
        <span>
          Showing {filteredCases.length} of {cases.length} loaded complaints (client-side filter)
        </span>
        {totalPages > 1 && (
          <span>
            Page {safePage} of {totalPages}
          </span>
        )}
      </div>

      {/* Main Complaints Table */}
      <div className="ws-card" style={{ padding: 0 }}>
        {loading && cases.length === 0 ? (
          <div style={{ padding: 20 }}>
            <LoadingSkeleton rows={6} type="table" />
          </div>
        ) : pagedCases.length > 0 ? (
          <div className="ws-table-wrap">
            <table className="ws-table queue-table">
              <thead>
                <tr>
                  <th>Case ID</th>
                  <th>Complaint Title / Category</th>
                  <th>Date Submitted</th>
                  <th>Risk Tier</th>
                  <th>Analysis Status</th>
                  <th>Analyst Status</th>
                  <th style={{ textAlign: 'right' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {pagedCases.map((c) => {
                  const isAnalyzing = analyzingId === c.id;
                  const titleInfo = getComplaintTitle(c);
                  const analysisMeta = getAnalysisState(c, isAnalyzing);
                  const analystMeta = getAnalystState(c);

                  return (
                    <tr
                      key={c.id}
                      className="queue-row ws-clickable-row"
                      onClick={() => navigate(`/cases/${c.id}`)}
                    >
                      <td>
                        <button
                          type="button"
                          className="ws-id-link code-id"
                          onClick={(e) => {
                            e.stopPropagation();
                            navigate(`/cases/${c.id}`);
                          }}
                        >
                          #{c.id.slice(0, 8)}
                        </button>
                      </td>
                      <td>
                        <div className="ws-cell-clamp" title={c.complaint_text || ''}>
                          {titleInfo.category ? (
                            <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                              {titleInfo.category} —{' '}
                            </span>
                          ) : null}
                          <span style={{ color: 'var(--text-secondary)' }}>{titleInfo.preview}</span>
                        </div>
                      </td>
                      <td className="ws-mono" style={{ fontSize: 12, color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
                        {new Date(c.submitted_at).toLocaleString([], {
                          month: 'short',
                          day: 'numeric',
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </td>
                      <td>
                        {c.priority_tier ? (
                          <span className={`badge-tier tier-${c.priority_tier.toLowerCase()}`}>
                            {c.priority_tier}
                            {c.risk_score !== null && c.risk_score !== undefined ? ` (${c.risk_score})` : ''}
                          </span>
                        ) : (
                          <span className="badge-tier tier-pending">UNASSESSED</span>
                        )}
                      </td>
                      <td>
                        <span className={`ws-status-pill ${analysisMeta.cls}`}>
                          {isAnalyzing ? `Processing (${analyzingElapsed}s)` : analysisMeta.label}
                        </span>
                      </td>
                      <td>
                        <span className={`ws-status-pill ${analystMeta.cls}`}>
                          {analystMeta.label}
                        </span>
                      </td>
                      <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                        <div style={{ display: 'inline-flex', gap: 8 }}>
                          <button
                            type="button"
                            className="btn btn-xs btn-secondary"
                            onClick={(e) => {
                              e.stopPropagation();
                              navigate(`/cases/${c.id}`);
                            }}
                          >
                            Open
                          </button>
                          <button
                            type="button"
                            className="btn btn-xs btn-outline"
                            onClick={(e) => handleQuickInspect(e, c.id)}
                          >
                            Inspect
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
          <div className="ws-empty-state">
            <Files size={32} />
            <h3>{cases.length === 0 ? 'No complaints registered' : 'No matching complaints'}</h3>
            <p>
              {cases.length === 0
                ? 'Create a complaint to begin an investigation.'
                : 'No loaded complaints match your current search or filter criteria.'}
            </p>
            {cases.length === 0 ? (
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={() => navigate('/intake')}
              >
                New Complaint
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-sm btn-secondary"
                onClick={handleResetFilters}
              >
                Reset Filters
              </button>
            )}
          </div>
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 14 }}>
          <button
            type="button"
            className="btn btn-sm btn-secondary"
            disabled={safePage <= 1}
            onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
          >
            Previous
          </button>
          <button
            type="button"
            className="btn btn-sm btn-secondary"
            disabled={safePage >= totalPages}
            onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
          >
            Next
          </button>
        </div>
      )}

      {/* Quick Inspection Modal (preserves ?caseId= workflow & E2E checks) */}
      {selectedCase && (
        <CaseDetailModal
          caseData={selectedCase}
          graphData={caseGraph}
          onClose={handleCloseModal}
          onAnalyze={runAnalysis}
          onDecision={recordDecision}
          analyzing={analyzingId === selectedCase.id}
          analyzingElapsed={analyzingElapsed}
          actionLoading={actionLoading}
        />
      )}
    </div>
  );
}

export default QueuePage;
