import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Network, RefreshCw, ArrowRight, ShieldAlert } from 'lucide-react';
import { getCommandCenter, getCaseGraph, getCases } from '../../api/client';
import { maskIdentifier, extractNodeRawValue } from '../../utils/masking';
import EntityGraphPanel from '../Queue/EntityGraphPanel';
import LoadingSkeleton from '../common/LoadingSkeleton';

export function NetworkGraphPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const focusedCaseId = searchParams.get('caseId') || '';

  const [graphData, setGraphData] = useState(null);
  const [casesList, setCasesList] = useState([]);
  const [selectedNode, setSelectedNode] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadGraph = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [casesResp, graphResp] = await Promise.all([
        getCases(),
        focusedCaseId ? getCaseGraph(focusedCaseId) : getCommandCenter(),
      ]);
      setCasesList(casesResp.data?.cases || []);
      const g = focusedCaseId ? graphResp.data : graphResp.data?.network;
      const normalized = g || { nodes: [], edges: [] };
      setGraphData(normalized);
      if (focusedCaseId) {
        const focusedNode = (normalized.nodes || []).find((n) => n.id === focusedCaseId);
        setSelectedNode(focusedNode || null);
      }
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          'Unable to load entity network graph. Retry in a moment.'
      );
    } finally {
      setLoading(false);
    }
  }, [focusedCaseId]);

  useEffect(() => {
    loadGraph();
  }, [loadGraph]);

  const casesById = useMemo(() => {
    const map = new Map();
    for (const c of casesList) {
      map.set(c.id, c);
    }
    return map;
  }, [casesList]);

  const connectedCasesForSelected = useMemo(() => {
    if (!selectedNode || !graphData) return [];
    const edges = graphData.links || graphData.edges || [];
    const nodes = graphData.nodes || [];
    const nodesMap = new Map(nodes.map((n) => [n.id, n]));

    if (selectedNode.type === 'case') {
      return [{ id: selectedNode.id, relation: 'selected complaint' }];
    }

    const out = [];
    const seen = new Set();
    for (const e of edges) {
      const s = typeof e.source === 'object' ? e.source.id : e.source;
      const t = typeof e.target === 'object' ? e.target.id : e.target;
      const neighborId = s === selectedNode.id ? t : t === selectedNode.id ? s : null;
      if (!neighborId || seen.has(neighborId)) continue;
      const neighbor = nodesMap.get(neighborId);
      if (neighbor?.type === 'case') {
        seen.add(neighborId);
        out.push({
          id: neighborId,
          relation: e.relation || 'shared_identifier',
          caseInfo: casesById.get(neighborId),
        });
      }
    }
    return out;
  }, [selectedNode, graphData, casesById]);

  const connectedEntitiesForCaseNode = useMemo(() => {
    if (!selectedNode || selectedNode.type !== 'case' || !graphData) return [];
    const edges = graphData.links || graphData.edges || [];
    const nodes = graphData.nodes || [];
    const nodesMap = new Map(nodes.map((n) => [n.id, n]));
    const out = [];
    const seen = new Set();
    for (const e of edges) {
      const s = typeof e.source === 'object' ? e.source.id : e.source;
      const t = typeof e.target === 'object' ? e.target.id : e.target;
      const neighborId = s === selectedNode.id ? t : t === selectedNode.id ? s : null;
      if (!neighborId || seen.has(neighborId)) continue;
      const neighbor = nodesMap.get(neighborId);
      if (neighbor && neighbor.type !== 'case') {
        seen.add(neighborId);
        out.push(neighbor);
      }
    }
    return out;
  }, [selectedNode, graphData]);

  const handleScopeChange = (e) => {
    const val = e.target.value;
    setSelectedNode(null);
    if (val) {
      setSearchParams({ caseId: val });
    } else {
      setSearchParams({});
    }
  };

  return (
    <div className="page-container graph-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Entity &amp; Network Graph</h1>
          <p className="page-subtitle">
            Cross-case linkages computed from extracted phone, UPI, and bank account identifiers
          </p>
        </div>
        <div className="header-actions">
          <select
            aria-label="Graph scope selector"
            value={focusedCaseId}
            onChange={handleScopeChange}
            className="ws-filter-select"
          >
            <option value="">All Connected Clusters</option>
            {casesList.map((c) => (
              <option key={c.id} value={c.id}>
                Case #{c.id.slice(0, 8)} ({c.priority_tier || 'UNASSESSED'})
              </option>
            ))}
          </select>
          <button type="button" className="btn btn-secondary" onClick={loadGraph} disabled={loading}>
            <RefreshCw size={15} className={loading ? 'spin' : ''} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="alert alert-danger" role="alert" style={{ marginBottom: 16 }}>
          <span>{error}</span>
          <button type="button" className="btn btn-xs btn-secondary" onClick={loadGraph}>
            Retry
          </button>
        </div>
      )}

      {loading && !graphData ? (
        <LoadingSkeleton rows={4} type="card" />
      ) : (
        <div className="ws-graph-page-grid">
          {/* 72% Main Graph Canvas */}
          <div className="ws-card" style={{ padding: 0, overflow: 'hidden' }}>
            <EntityGraphPanel
              graphData={graphData}
              currentCaseId={focusedCaseId || null}
              selectedNodeId={selectedNode?.id || null}
              onSelectNode={setSelectedNode}
              onSelectCase={(cid) => navigate(`/cases/${cid}`)}
              height={540}
            />
          </div>

          {/* 28% Context Sidebar */}
          <aside className="ws-card" aria-label="Selected Node Details">
            <div className="ws-card-header">
              <h2 className="ws-card-title">
                <Network size={16} />
                <span>Node Details</span>
              </h2>
            </div>

            {!selectedNode ? (
              <div className="ws-empty-state" style={{ padding: '24px 8px' }}>
                <Network size={26} />
                <h3>Select a node</h3>
                <p>
                  Click any complaint or identifier node on the canvas to inspect linked cases and watchlist state.
                </p>
              </div>
            ) : selectedNode.type === 'case' ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span className="ws-status-pill is-info">COMPLAINT NODE</span>
                  <span className="ws-case-id">#{selectedNode.id.slice(0, 8)}</span>
                </div>

                {casesById.get(selectedNode.id) && (
                  <>
                    <div className="ws-summary-dl" style={{ margin: 0 }}>
                      <div className="ws-summary-item">
                        <dt>Risk Tier</dt>
                        <dd>{casesById.get(selectedNode.id).priority_tier || 'Unassessed'}</dd>
                      </div>
                      <div className="ws-summary-item">
                        <dt>Risk Score</dt>
                        <dd className="ws-mono">
                          {casesById.get(selectedNode.id).risk_score !== null &&
                          casesById.get(selectedNode.id).risk_score !== undefined
                            ? `${casesById.get(selectedNode.id).risk_score} / 100`
                            : '—'}
                        </dd>
                      </div>
                      <div className="ws-summary-item">
                        <dt>Status</dt>
                        <dd>{casesById.get(selectedNode.id).status}</dd>
                      </div>
                      <div className="ws-summary-item">
                        <dt>Linked Entities</dt>
                        <dd className="ws-mono">{connectedEntitiesForCaseNode.length}</dd>
                      </div>
                    </div>

                    <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.45 }}>
                      {(casesById.get(selectedNode.id).complaint_text || '').slice(0, 140)}
                      {(casesById.get(selectedNode.id).complaint_text || '').length > 140 ? '...' : ''}
                    </p>
                  </>
                )}

                {connectedEntitiesForCaseNode.length > 0 && (
                  <div>
                    <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 6 }}>
                      Connected Identifiers
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                      {connectedEntitiesForCaseNode.map((ent) => {
                        const entType = ent.entity_type || ent.type;
                        const rawVal = extractNodeRawValue(ent);
                        return (
                          <button
                            key={ent.id}
                            type="button"
                            className="ws-stage-row"
                            style={{ cursor: 'pointer', textAlign: 'left', width: '100%' }}
                            onClick={() => setSelectedNode(ent)}
                          >
                            <span className="ws-mono" style={{ fontSize: 12, color: 'var(--text-primary)' }}>
                              {String(entType).toUpperCase()}: {maskIdentifier(entType, rawVal)}
                            </span>
                            {ent.on_watchlist && (
                              <span className="badge-tier tier-high" style={{ padding: '2px 6px' }}>
                                WATCHLIST
                              </span>
                            )}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                <button
                  type="button"
                  className="btn btn-primary btn-block"
                  onClick={() => navigate(`/cases/${selectedNode.id}`)}
                >
                  <span>Open Case Investigation</span>
                  <ArrowRight size={15} />
                </button>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span className="ws-status-pill is-info">
                    {(selectedNode.entity_type || selectedNode.type || 'entity').toUpperCase()}
                  </span>
                  {selectedNode.on_watchlist ? (
                    <span className="badge-tier tier-high">
                      <ShieldAlert size={11} />
                      WATCHLISTED
                    </span>
                  ) : (
                    <span className="ws-status-pill">Not Watchlisted</span>
                  )}
                </div>

                <div className="ws-summary-dl" style={{ margin: 0 }}>
                  <div className="ws-summary-item">
                    <dt>Masked Identifier</dt>
                    <dd className="ws-mono">
                      {maskIdentifier(
                        selectedNode.entity_type || selectedNode.type,
                        extractNodeRawValue(selectedNode)
                      )}
                    </dd>
                  </div>
                  <div className="ws-summary-item">
                    <dt>Connected Cases</dt>
                    <dd className="ws-mono">{connectedCasesForSelected.length}</dd>
                  </div>
                  <div className="ws-summary-item">
                    <dt>Relationship</dt>
                    <dd>Shared extracted identifier</dd>
                  </div>
                </div>

                <div>
                  <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 8 }}>
                    Linked Complaints ({connectedCasesForSelected.length})
                  </div>
                  {connectedCasesForSelected.length > 0 ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                      {connectedCasesForSelected.map((item) => (
                        <button
                          key={item.id}
                          type="button"
                          className="ws-stage-row"
                          style={{ cursor: 'pointer', width: '100%' }}
                          onClick={() => navigate(`/cases/${item.id}`)}
                        >
                          <div style={{ textAlign: 'left' }}>
                            <div className="ws-case-id">Case #{item.id.slice(0, 8)}</div>
                            <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                              {item.caseInfo?.priority_tier || 'UNASSESSED'} · {item.relation}
                            </div>
                          </div>
                          <ArrowRight size={14} style={{ color: 'var(--text-muted)' }} />
                        </button>
                      ))}
                    </div>
                  ) : (
                    <p style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                      No connected cases found in this graph view.
                    </p>
                  )}
                </div>
              </div>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}

export default NetworkGraphPage;
