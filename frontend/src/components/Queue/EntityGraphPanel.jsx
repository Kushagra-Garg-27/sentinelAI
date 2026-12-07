import React, { useRef, useState, useEffect, useMemo } from 'react';
import ForceGraph2D from 'react-force-graph-2d';
import { forceCollide } from 'd3-force-3d';
import { Share2, ZoomIn, ZoomOut, Maximize2, RotateCcw } from 'lucide-react';
import { getMaskedNodeLabel } from '../../utils/masking';

const GRAPH_NODE_COLORS = {
  case: '#F0EFEA',
  phone: '#8FC9ED',
  upi: '#F6C56B',
  bank_account: '#F6C56B',
  entity: '#A2A19D',
  watchlist: '#FF7272',
};

export function EntityGraphPanel({
  graphData,
  currentCaseId,
  onSelectCase,
  onSelectNode,
  selectedNodeId = null,
  height = 460,
}) {
  const containerRef = useRef(null);
  const fgRef = useRef(null);
  const hasFittedRef = useRef(false);
  const [dimensions, setDimensions] = useState({ width: 640, height });
  const [hoveredNode, setHoveredNode] = useState(null);

  useEffect(() => {
    const updateDimensions = () => {
      if (containerRef.current) {
        const { clientWidth } = containerRef.current;
        setDimensions({
          width: Math.max(320, clientWidth),
          height,
        });
      }
    };
    updateDimensions();
    window.addEventListener('resize', updateDimensions);
    return () => window.removeEventListener('resize', updateDimensions);
  }, [height]);

  const { nodes, links } = useMemo(() => {
    const rawNodes = graphData?.nodes || [];
    const rawEdges = graphData?.links || graphData?.edges || [];

    const mappedNodes = rawNodes.map((n) => {
      const isCurrent = n.id === currentCaseId || Boolean(n.is_current);
      const isWatchlist = Boolean(n.on_watchlist || n.watchlist);
      const entType = (n.entity_type || n.type || 'entity').toLowerCase();

      let color = GRAPH_NODE_COLORS.entity;
      if (n.type === 'case') color = GRAPH_NODE_COLORS.case;
      else if (isWatchlist) color = GRAPH_NODE_COLORS.watchlist;
      else if (entType === 'phone') color = GRAPH_NODE_COLORS.phone;
      else if (entType === 'upi' || entType === 'bank_account') {
        color = GRAPH_NODE_COLORS.upi;
      }

      return {
        ...n,
        color,
        _isCurrent: isCurrent,
        _isWatchlist: isWatchlist,
        size: n.type === 'case' ? (isCurrent ? 11 : 9) : isWatchlist ? 9 : 7,
      };
    });

    const mappedLinks = rawEdges.map((e) => ({
      source: typeof e.source === 'object' ? e.source.id : e.source,
      target: typeof e.target === 'object' ? e.target.id : e.target,
      relation: e.relation || e.label || e.type || 'shared_identifier',
    }));

    return { nodes: mappedNodes, links: mappedLinks };
  }, [graphData, currentCaseId]);

  const data = useMemo(() => ({ nodes, links }), [nodes, links]);

  useEffect(() => {
    hasFittedRef.current = false;
    if (fgRef.current && nodes.length > 0) {
      fgRef.current.d3Force('charge')?.strength(-220);
      fgRef.current.d3Force('link')?.distance(85);
      fgRef.current.d3Force('collide', forceCollide((node) => (node.size || 8) + 18));
      fgRef.current.d3ReheatSimulation();
    }
  }, [nodes.length, links.length]);

  const handleZoomIn = () => {
    if (fgRef.current) {
      fgRef.current.zoom((fgRef.current.zoom() || 1) * 1.25, 250);
    }
  };

  const handleZoomOut = () => {
    if (fgRef.current) {
      fgRef.current.zoom((fgRef.current.zoom() || 1) * 0.8, 250);
    }
  };

  const handleFitView = () => {
    if (fgRef.current) {
      fgRef.current.zoomToFit(250, 68);
    }
  };

  if (!graphData || nodes.length === 0) {
    return (
      <div className="ws-empty-state" style={{ minHeight: 280 }}>
        <Share2 size={28} />
        <h3>No entity relationships mapped</h3>
        <p>Run analysis on complaints containing phone, UPI, or bank identifiers to build entity links.</p>
      </div>
    );
  }

  return (
    <div className="entity-graph-panel" ref={containerRef} style={{ border: 'none', background: 'transparent' }}>
      {/* Graph Toolbar */}
      <div
        className="graph-toolbar"
        style={{
          background: 'var(--bg-surface)',
          borderBottom: '1px solid var(--border-default)',
          padding: '10px 14px',
        }}
      >
        <div className="graph-stats">
          <Share2 size={14} />
          <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
            <strong>{nodes.length}</strong> nodes · <strong>{links.length}</strong> edges
          </span>
        </div>

        <div className="graph-legend" aria-label="Graph Node Color Legend">
          <span className="legend-item">
            <span className="legend-dot" style={{ background: GRAPH_NODE_COLORS.case }} />
            Complaint
          </span>
          <span className="legend-item">
            <span className="legend-dot" style={{ background: GRAPH_NODE_COLORS.upi }} />
            Payment / UPI / Bank
          </span>
          <span className="legend-item">
            <span className="legend-dot" style={{ background: GRAPH_NODE_COLORS.phone }} />
            Phone
          </span>
          <span className="legend-item">
            <span className="legend-dot" style={{ background: GRAPH_NODE_COLORS.entity }} />
            Other
          </span>
          <span className="legend-item">
            <span className="legend-dot" style={{ background: GRAPH_NODE_COLORS.watchlist }} />
            Confirmed Watchlist
          </span>
        </div>

        <div className="graph-controls" style={{ display: 'inline-flex', gap: 6 }}>
          <button type="button" className="graph-btn" onClick={handleZoomIn} title="Zoom in" aria-label="Zoom in">
            <ZoomIn size={14} />
          </button>
          <button type="button" className="graph-btn" onClick={handleZoomOut} title="Zoom out" aria-label="Zoom out">
            <ZoomOut size={14} />
          </button>
          <button type="button" className="graph-btn" onClick={handleFitView} title="Fit to view" aria-label="Fit to view">
            <Maximize2 size={14} />
          </button>
          {onSelectNode && selectedNodeId && (
            <button
              type="button"
              className="graph-btn"
              onClick={() => onSelectNode(null)}
              title="Clear selection"
              aria-label="Clear selection"
            >
              <RotateCcw size={14} />
            </button>
          )}
        </div>
      </div>

      {/* Canvas (#101013 charcoal ground) */}
      <div className="ws-graph-canvas-wrap" style={{ border: 'none', borderRadius: 0 }}>
        <ForceGraph2D
          ref={fgRef}
          width={dimensions.width}
          height={dimensions.height}
          graphData={data}
          backgroundColor="transparent"
          enablePanInteraction={true}
          enableZoomInteraction={true}
          cooldownTicks={90}
          warmupTicks={20}
          d3VelocityDecay={0.35}
          onEngineStop={() => {
            if (!hasFittedRef.current && fgRef.current) {
              hasFittedRef.current = true;
              fgRef.current.zoomToFit(200, 68);
            }
          }}
          nodeLabel={(node) =>
            `${getMaskedNodeLabel(node)}${node._isWatchlist ? ' [WATCHLIST]' : ''}`
          }
          linkColor={(link) => {
            const activeId = hoveredNode?.id || selectedNodeId;
            if (!activeId) return '#505057';
            const s = typeof link.source === 'object' ? link.source.id : link.source;
            const t = typeof link.target === 'object' ? link.target.id : link.target;
            return s === activeId || t === activeId ? '#F0EFEA' : '#38383E';
          }}
          linkWidth={(link) => {
            const activeId = hoveredNode?.id || selectedNodeId;
            if (!activeId) return 1.4;
            const s = typeof link.source === 'object' ? link.source.id : link.source;
            const t = typeof link.target === 'object' ? link.target.id : link.target;
            return s === activeId || t === activeId ? 2.2 : 1.1;
          }}
          linkDirectionalParticles={0}
          onNodeClick={(node) => {
            if (onSelectNode) {
              onSelectNode(node);
            } else if (node.type === 'case' && onSelectCase) {
              onSelectCase(node.id);
            }
          }}
          onNodeHover={(node) => {
            setHoveredNode(node || null);
            if (containerRef.current) {
              const canvas = containerRef.current.querySelector('canvas');
              if (canvas) canvas.style.cursor = node ? 'pointer' : 'grab';
            }
          }}
          nodeCanvasObject={(node, ctx, globalScale) => {
            const label = getMaskedNodeLabel(node);
            const fontSize = Math.max(10 / globalScale, 3);
            const radius = node.size || 7;
            const isSelected = selectedNodeId === node.id;
            const isHovered = node === hoveredNode;

            if (isSelected || isHovered || node._isCurrent) {
              ctx.beginPath();
              ctx.arc(node.x, node.y, radius + 4, 0, 2 * Math.PI, false);
              ctx.strokeStyle = isSelected ? '#F5F4F0' : node._isCurrent ? '#DAD8CF' : '#85847F';
              ctx.lineWidth = (isSelected ? 2.2 : 1.4) / globalScale;
              ctx.stroke();
            }

            ctx.beginPath();
            ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI, false);
            ctx.fillStyle = node.type === 'case' ? '#202025' : node.color;
            ctx.fill();

            ctx.strokeStyle = node.type === 'case' ? '#F0EFEA' : '#101013';
            ctx.lineWidth = (node.type === 'case' ? 1.8 : 1.2) / globalScale;
            ctx.stroke();

            ctx.font = `500 ${fontSize}px "Manrope", Inter, sans-serif`;
            ctx.textAlign = 'center';
            ctx.textBaseline = 'top';
            ctx.fillStyle = isSelected || isHovered ? '#F5F4F0' : '#D1D0CB';
            ctx.fillText(label, node.x, node.y + radius + 4);
          }}
        />
      </div>
    </div>
  );
}

export default EntityGraphPanel;
