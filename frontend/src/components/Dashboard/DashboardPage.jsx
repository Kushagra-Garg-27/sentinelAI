import React, { useEffect, useState, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import ForceGraph2D from 'react-force-graph-2d';
import { forceCollide } from 'd3-force-3d';
import {
  ShieldAlert,
  PlusCircle,
  Sparkles,
  Share2,
  ZoomIn,
  ZoomOut,
  Maximize2,
  Crosshair,
} from 'lucide-react';
import {
  getCommandCenter,
  seedDemoCases,
  getCase,
  getCaseGraph,
  submitDecision,
  analyzeCase,
} from '../../api/client';
import PriorityCaseCard from './PriorityCaseCard';
import IntelligenceFeed from './IntelligenceFeed';
import SinceLastVisit from './SinceLastVisit';
import EntityHotspots from './EntityHotspots';
import TriagePipeline from './TriagePipeline';
import LoadingSkeleton from '../common/LoadingSkeleton';
import CaseDetailModal from '../Queue/CaseDetailModal';

// ── Node colors matching the existing EntityGraphPanel palette ──
const NODE_COLORS = {
  case: '#2b8aed',
  phone: '#0fa878',
  upi: '#d4910a',
  bank_account: '#7c6bbf',
  entity: '#94a3b8',
  watchlist: '#d93636',
};

const LAST_VISIT_KEY = 'sentinel_last_visit';

export function DashboardPage() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [seeding, setSeeding] = useState(false);

  // Graph refs
  const graphContainerRef = useRef(null);
  const fgRef = useRef(null);
  const [graphDimensions, setGraphDimensions] = useState({ width: 600, height: 420 });
  const [hoveredNode, setHoveredNode] = useState(null);

  // Case Detail Modal state
  const [selectedCaseId, setSelectedCaseId] = useState(null);
  const [selectedCaseData, setSelectedCaseData] = useState(null);
  const [selectedCaseGraph, setSelectedCaseGraph] = useState(null);
  const [caseModalLoading, setCaseModalLoading] = useState(false);
  const [analyzingCaseId, setAnalyzingCaseId] = useState(null);
  const [caseActionLoading, setCaseActionLoading] = useState(false);

  // Selected entity inspector (for non-case nodes)
  const [selectedEntity, setSelectedEntity] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const lastVisit = localStorage.getItem(LAST_VISIT_KEY);
      const resp = await getCommandCenter(lastVisit);
      setData(resp.data);
      // Update last visit timestamp
      localStorage.setItem(LAST_VISIT_KEY, new Date().toISOString());
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load command center data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Track graph container dimensions
  useEffect(() => {
    const updateDimensions = () => {
      if (graphContainerRef.current) {
        const { clientWidth, clientHeight } = graphContainerRef.current;
        setGraphDimensions({
          width: Math.max(300, clientWidth),
          height: Math.max(300, clientHeight || 420),
        });
      }
    };
    updateDimensions();
    window.addEventListener('resize', updateDimensions);
    return () => window.removeEventListener('resize', updateDimensions);
  }, [data]);

  const handleSeedDemo = async () => {
    setSeeding(true);
    try {
      await seedDemoCases();
      await loadData();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to seed demo data');
    } finally {
      setSeeding(false);
    }
  };

  const handleCaseAction = (caseId, action) => {
    loadData();
  };

  const openCaseDetails = useCallback(async (caseId) => {
    if (!caseId) return;
    setSelectedCaseId(caseId);
    setCaseModalLoading(true);
    try {
      const [caseResp, graphResp] = await Promise.all([
        getCase(caseId),
        getCaseGraph(caseId).catch(() => ({ data: null })),
      ]);
      setSelectedCaseData(caseResp.data);
      setSelectedCaseGraph(graphResp?.data || null);
    } catch (err) {
      console.error('Failed to load case details:', err);
    } finally {
      setCaseModalLoading(false);
    }
  }, []);

  const handleCloseCaseModal = () => {
    setSelectedCaseId(null);
    setSelectedCaseData(null);
    setSelectedCaseGraph(null);
  };

  const handleCaseAnalyze = async (caseId) => {
    setAnalyzingCaseId(caseId);
    try {
      const resp = await analyzeCase(caseId);
      setSelectedCaseData(resp.data);
      const graphResp = await getCaseGraph(caseId).catch(() => ({ data: null }));
      setSelectedCaseGraph(graphResp?.data || null);
      loadData();
    } catch (err) {
      console.error('Analysis failed:', err);
    } finally {
      setAnalyzingCaseId(null);
    }
  };

  const handleCaseDecision = async (caseId, action) => {
    setCaseActionLoading(true);
    try {
      const resp = await submitDecision(caseId, action);
      setSelectedCaseData(resp.data);
      loadData();
    } catch (err) {
      console.error('Decision failed:', err);
    } finally {
      setCaseActionLoading(false);
    }
  };

  // ── Graph data processing ──
  const graphData = React.useMemo(() => {
    if (!data?.network) return { nodes: [], links: [] };

    const nodes = (data.network.nodes || []).map((n) => {
      const isWatchlist = n.on_watchlist;
      const isCluster = n.cluster_id;
      let color = NODE_COLORS[n.type] || NODE_COLORS[n.entity_type] || NODE_COLORS.entity;
      if (isWatchlist) color = NODE_COLORS.watchlist;

      const isCase = n.type === 'case';
      const isCritical = isCase && (n.priority_tier === 'CRITICAL' || n.priority_tier === 'HIGH');

      return {
        ...n,
        color,
        size: isCase ? (isCritical ? 14 : 10) : (isWatchlist ? 10 : 6),
        _isCase: isCase,
        _isCritical: isCritical,
        _isCluster: isCluster,
      };
    });

    const links = (data.network.edges || []).map((e) => ({
      source: typeof e.source === 'object' ? e.source.id : e.source,
      target: typeof e.target === 'object' ? e.target.id : e.target,
      relation: e.relation || 'linked',
    }));

    return { nodes, links };
  }, [data?.network]);

  const hasGraphData = graphData.nodes.length > 0;

  // ── Configure D3 forces for clean spatial layout ──
  useEffect(() => {
    if (fgRef.current && hasGraphData) {
      fgRef.current.d3Force('charge')?.strength(-260);
      fgRef.current.d3Force('link')?.distance(85);
      fgRef.current.d3Force('collide', forceCollide((node) => (node.size || 8) + 18));
      fgRef.current.d3ReheatSimulation();
    }
  }, [hasGraphData, data?.network]);

  // ── Touchpad gesture interaction (smooth pan & pinch-zoom) ──
  useEffect(() => {
    const container = graphContainerRef.current;
    if (!container) return;

    const handleWheel = (e) => {
      // Prevent browser page from scrolling while interacting with the graph
      e.preventDefault();
      e.stopPropagation();

      if (!fgRef.current) return;

      if (e.ctrlKey) {
        // Touchpad pinch-to-zoom (or Ctrl+wheel)
        const currentZoom = fgRef.current.zoom() || 1;
        const zoomDelta = -e.deltaY * 0.005;
        const factor = Math.min(1.2, Math.max(0.8, 1 + zoomDelta));
        const newZoom = Math.min(10, Math.max(0.1, currentZoom * factor));
        fgRef.current.zoom(newZoom);
      } else {
        // Touchpad two-finger movement (screen moves with touchpad motion)
        const currentZoom = fgRef.current.zoom() || 1;
        const currentCenter = fgRef.current.centerAt();
        if (!currentCenter) return;

        const multiplier = e.deltaMode === 1 ? 24 : 1;
        const dx = (e.deltaX * multiplier) / currentZoom;
        const dy = (e.deltaY * multiplier) / currentZoom;

        fgRef.current.centerAt(currentCenter.x + dx, currentCenter.y + dy);
      }
    };

    container.addEventListener('wheel', handleWheel, { passive: false, capture: true });
    return () => {
      container.removeEventListener('wheel', handleWheel, { capture: true });
    };
  }, [hasGraphData]);

  // ── Handle node clicks (Case or Entity) ──
  const handleNodeClick = useCallback(
    (node) => {
      if (!node) return;

      // If clicked node is a case: show its details!
      if (node._isCase || node.type === 'case') {
        setSelectedEntity(null);
        openCaseDetails(node.id);
        return;
      }

      // If clicked node is an entity (phone, upi, bank_account, etc.)
      const connectedLinks = graphData.links.filter(
        (l) =>
          (typeof l.source === 'object' ? l.source.id : l.source) === node.id ||
          (typeof l.target === 'object' ? l.target.id : l.target) === node.id
      );

      const connectedCaseIds = connectedLinks
        .map((l) => {
          const sourceId = typeof l.source === 'object' ? l.source.id : l.source;
          const targetId = typeof l.target === 'object' ? l.target.id : l.target;
          return sourceId === node.id ? targetId : sourceId;
        })
        .filter((id) => {
          const targetNode = graphData.nodes.find((n) => n.id === id);
          return targetNode && (targetNode._isCase || targetNode.type === 'case');
        });

      if (connectedCaseIds.length === 1) {
        setSelectedEntity(null);
        openCaseDetails(connectedCaseIds[0]);
      } else {
        setSelectedEntity({
          ...node,
          connectedCaseIds,
        });
      }
    },
    [graphData, openCaseDetails]
  );

  // ── Graph controls ──
  const handleZoomIn = () => fgRef.current?.zoom(fgRef.current.zoom() * 1.3, 400);
  const handleZoomOut = () => fgRef.current?.zoom(fgRef.current.zoom() * 0.7, 400);
  const handleResetZoom = () => fgRef.current?.zoomToFit(400, 40);

  // ── Loading state ──
  if (loading && !data) {
    return (
      <div className="page-container">
        <div className="page-header">
          <div>
            <h1 className="page-title">Sentinel Command Center</h1>
            <p className="page-subtitle">Loading operational intelligence...</p>
          </div>
        </div>
        <LoadingSkeleton rows={4} type="card" />
      </div>
    );
  }

  const summary = data?.summary || {};

  return (
    <div className="page-container command-center-page">
      {/* ── Header ── */}
      <div className="page-header cc-header">
        <div>
          <h1 className="page-title">
            <Crosshair size={22} className="cc-title-icon" />
            Sentinel Command Center
          </h1>
          <p className="page-subtitle">
            What needs your attention right now
            {summary.total_cases > 0 && (
              <span className="cc-header-stats">
                &nbsp;· {summary.total_cases} cases · {summary.cluster_count} clusters · {summary.high_critical_count} high-priority alerts
              </span>
            )}
          </p>
        </div>
        <div className="header-actions">
          <button
            className="btn btn-secondary"
            onClick={handleSeedDemo}
            disabled={seeding}
          >
            <Sparkles size={16} />
            <span>{seeding ? 'Seeding...' : 'Seed Demo Data'}</span>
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

      {/* ── Hero Split: Network + Priority Cases ── */}
      <div className="cc-hero-grid">
        {/* Left: Syndicate Network */}
        <div className="cc-network-panel">
          <div className="cc-panel-header">
            <div className="cc-panel-title-group">
              <Share2 size={16} />
              <h2 className="cc-panel-title">Syndicate Network</h2>
              {hasGraphData && (
                <span className="cc-panel-meta">
                  {graphData.nodes.filter(n => n._isCase).length} cases · {graphData.links.length} links
                  {data?.network?.cluster_count > 0 && ` · ${data.network.cluster_count} clusters`}
                </span>
              )}
            </div>
            {hasGraphData && (
              <div className="cc-graph-controls">
                <button className="graph-btn" onClick={handleZoomIn} title="Zoom In">
                  <ZoomIn size={14} />
                </button>
                <button className="graph-btn" onClick={handleZoomOut} title="Zoom Out">
                  <ZoomOut size={14} />
                </button>
                <button className="graph-btn" onClick={handleResetZoom} title="Fit to View">
                  <Maximize2 size={14} />
                </button>
              </div>
            )}
          </div>

          <div className="cc-graph-canvas" ref={graphContainerRef}>
            {hasGraphData ? (
              <>
                <ForceGraph2D
                  ref={fgRef}
                  width={graphDimensions.width}
                  height={graphDimensions.height}
                  graphData={graphData}
                  backgroundColor="transparent"
                  enablePanInteraction={true}
                  enableZoomInteraction={false}
                  nodeLabel={(node) =>
                    `${(node.entity_type || node.type)?.toUpperCase()}: ${node.label || node.value || node.id}${
                      node.on_watchlist ? ' ⚠️ WATCHLIST' : ''
                    }`
                  }
                  nodeColor={(node) => node.color}
                  nodeVal={(node) => node.size}
                  linkColor={() => 'rgba(100, 116, 139, 0.4)'}
                  linkWidth={1.5}
                  linkDirectionalParticles={2}
                  linkDirectionalParticleSpeed={0.004}
                  linkDirectionalParticleColor={() => 'rgba(93, 168, 242, 0.6)'}
                  onNodeHover={(node) => {
                    setHoveredNode(node);
                    if (graphContainerRef.current) {
                      const canvas = graphContainerRef.current.querySelector('canvas');
                      if (canvas) canvas.style.cursor = node ? 'pointer' : 'grab';
                    }
                  }}
                  onNodeClick={handleNodeClick}
                  cooldownTicks={120}
                  warmupTicks={25}
                  d3VelocityDecay={0.3}
                  nodeCanvasObject={(node, ctx, globalScale) => {
                    const radius = node.size || 6;
                    const isHovered = node === hoveredNode;

                    // Hover ring indicator
                    if (isHovered) {
                      ctx.beginPath();
                      ctx.arc(node.x, node.y, radius + 5, 0, 2 * Math.PI);
                      ctx.strokeStyle = 'rgba(93, 168, 242, 0.9)';
                      ctx.lineWidth = 2.5 / globalScale;
                      ctx.stroke();
                    }

                    // Glow for critical cases
                    if (node._isCritical) {
                      ctx.beginPath();
                      ctx.arc(node.x, node.y, radius + 4, 0, 2 * Math.PI);
                      ctx.fillStyle = 'rgba(217, 54, 54, 0.2)';
                      ctx.fill();
                    }

                    // Cluster highlight ring
                    if (node._isCluster && node._isCase) {
                      ctx.beginPath();
                      ctx.arc(node.x, node.y, radius + 2, 0, 2 * Math.PI);
                      ctx.strokeStyle = 'rgba(217, 54, 54, 0.5)';
                      ctx.lineWidth = 2 / globalScale;
                      ctx.stroke();
                    }

                    // Node circle
                    ctx.beginPath();
                    ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI);
                    ctx.fillStyle = node.color;
                    ctx.fill();

                    // Watchlist ring
                    if (node.on_watchlist) {
                      ctx.strokeStyle = NODE_COLORS.watchlist;
                      ctx.lineWidth = 3 / globalScale;
                      ctx.stroke();
                    }

                    // Label
                    if (globalScale > 0.7 || isHovered) {
                      const label = node.label || (node.id ? String(node.id).slice(0, 8) : '');
                      const fontSize = Math.max(10 / globalScale, 3);
                      ctx.font = `${fontSize}px 'DM Sans', sans-serif`;
                      ctx.textAlign = 'center';
                      ctx.textBaseline = 'middle';
                      ctx.fillStyle = isHovered ? '#ffffff' : '#cbd5e1';
                      ctx.fillText(label, node.x, node.y + radius + fontSize + 2);
                    }
                  }}
                />

                {/* Selected Entity Inspector Bar */}
                {selectedEntity && (
                  <div className="graph-node-inspect-bar">
                    <div className="inspect-left">
                      <span className="inspect-type-badge">
                        {(selectedEntity.entity_type || selectedEntity.type)?.toUpperCase()}
                      </span>
                      <span className="inspect-value">
                        {selectedEntity.value || selectedEntity.label || selectedEntity.id}
                      </span>
                      {selectedEntity.on_watchlist && (
                        <span className="inspect-watchlist-alert">
                          <ShieldAlert size={12} />
                          <span>CONFIRMED FRAUD ENTITY</span>
                        </span>
                      )}
                      {selectedEntity.connectedCaseIds?.length > 0 && (
                        <div className="inspect-linked-cases">
                          <span>Linked Cases:</span>
                          {selectedEntity.connectedCaseIds.map((cid) => (
                            <button
                              key={cid}
                              className="inspect-case-btn"
                              onClick={() => openCaseDetails(cid)}
                            >
                              #{cid.slice(0, 8)}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                    <button className="btn-close-inspect" onClick={() => setSelectedEntity(null)}>
                      ×
                    </button>
                  </div>
                )}

                {/* Graph Legend */}
                <div className="cc-graph-legend">
                  {Object.entries({ case: 'Case', phone: 'Phone', upi: 'UPI', bank_account: 'Bank', watchlist: 'Watchlist' }).map(([key, label]) => (
                    <span key={key} className="legend-item">
                      <span className="legend-dot" style={{ background: NODE_COLORS[key] }} />
                      {label}
                    </span>
                  ))}
                </div>
              </>
            ) : (
              <div className="cc-graph-empty">
                <Share2 size={36} />
                <p>No entity relationships mapped yet.</p>
                <span className="text-muted">
                  Seed demo data or submit evidence to build the syndicate network.
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Right: Priority Investigation */}
        <div className="cc-priority-panel">
          <div className="cc-panel-header">
            <div className="cc-panel-title-group">
              <ShieldAlert size={16} />
              <h2 className="cc-panel-title">Priority Investigation</h2>
            </div>
          </div>

          <div className="cc-priority-list">
            {data?.priority_cases?.length > 0 ? (
              data.priority_cases.map((pc) => (
                <PriorityCaseCard
                  key={pc.id}
                  caseData={pc}
                  onAction={handleCaseAction}
                  onInspect={(id) => openCaseDetails(id)}
                />
              ))
            ) : (
              <div className="cc-priority-empty">
                <ShieldAlert size={28} />
                <p>No submitted cases awaiting review.</p>
                <span className="text-muted">All cases have been triaged.</span>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* ── Intelligence Feed ── */}
      <IntelligenceFeed feedItems={data?.activity_feed} />

      {/* ── Since Your Last Visit ── */}
      <SinceLastVisit data={data?.since_last_visit} />

      {/* ── Bottom Insights Row ── */}
      <div className="cc-bottom-grid">
        <EntityHotspots hotspots={data?.entity_hotspots} />
        <TriagePipeline pipeline={data?.triage_pipeline} />
      </div>

      {/* ── Case Intelligence File Detail Modal ── */}
      {selectedCaseId && (
        caseModalLoading && !selectedCaseData ? (
          <div className="modal-backdrop" onClick={handleCloseCaseModal}>
            <div className="modal-dialog-sm" onClick={(e) => e.stopPropagation()}>
              <LoadingSkeleton rows={3} type="card" />
            </div>
          </div>
        ) : (
          <CaseDetailModal
            caseData={selectedCaseData}
            graphData={selectedCaseGraph}
            onClose={handleCloseCaseModal}
            onAnalyze={handleCaseAnalyze}
            onDecision={handleCaseDecision}
            onInspectCase={openCaseDetails}
            analyzing={analyzingCaseId === selectedCaseId}
            actionLoading={caseActionLoading}
          />
        )
      )}
    </div>
  );
}

export default DashboardPage;
