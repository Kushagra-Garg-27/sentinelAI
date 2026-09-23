import React, { useRef, useState, useEffect } from 'react';
import ForceGraph2D from 'react-force-graph-2d';
import { forceCollide } from 'd3-force-3d';
import { Share2, ZoomIn, ZoomOut, Maximize2, ShieldAlert } from 'lucide-react';

const NODE_COLORS = {
  case: '#2b8aed', // radar blue
  phone: '#0fa878', // teal-shifted emerald
  upi: '#d4910a', // advisory gold
  bank_account: '#7c6bbf', // slate-violet
  cluster: '#d946ef', // cluster magenta
  watchlist: '#d93636', // forensic red
};

export function EntityGraphPanel({ graphData, currentCaseId, onSelectCase }) {
  const containerRef = useRef(null);
  const fgRef = useRef(null);
  const [dimensions, setDimensions] = useState({ width: 600, height: 350 });
  const [hoveredNode, setHoveredNode] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);

  useEffect(() => {
    const updateDimensions = () => {
      if (containerRef.current) {
        const { clientWidth, clientHeight } = containerRef.current;
        setDimensions({
          width: Math.max(300, clientWidth),
          height: clientHeight && clientHeight > 100 ? clientHeight : 350,
        });
      }
    };
    updateDimensions();
    window.addEventListener('resize', updateDimensions);
    return () => window.removeEventListener('resize', updateDimensions);
  }, []);

  // Format nodes & links safely
  const nodes = (graphData?.nodes || []).map((n) => {
    const isCurrent = n.id === currentCaseId;
    const isWatchlist = n.on_watchlist || n.watchlist;
    let color = NODE_COLORS[n.type] || '#94a3b8';
    if (isWatchlist) color = NODE_COLORS.watchlist;
    if (isCurrent) color = '#60a5fa';

    return {
      ...n,
      color,
      size: n.type === 'case' ? (isCurrent ? 12 : 9) : (isWatchlist ? 10 : 7),
    };
  });

  const links = (graphData?.links || graphData?.edges || []).map((l) => ({
    source: typeof l.source === 'object' ? l.source.id : l.source,
    target: typeof l.target === 'object' ? l.target.id : l.target,
    label: l.label || l.type || 'linked',
  }));

  const data = { nodes, links };

  // ── Configure d3 forces for clean spatial layout ──
  useEffect(() => {
    if (fgRef.current && nodes.length > 0) {
      fgRef.current.d3Force('charge')?.strength(-220);
      fgRef.current.d3Force('link')?.distance(75);
      fgRef.current.d3Force('collide', forceCollide((node) => (node.size || 8) + 16));
      fgRef.current.d3ReheatSimulation();
    }
  }, [nodes.length]);

  // ── Touchpad gesture interaction (smooth pan & pinch-zoom) ──
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const handleWheel = (e) => {
      e.preventDefault();
      e.stopPropagation();

      if (!fgRef.current) return;

      if (e.ctrlKey) {
        const currentZoom = fgRef.current.zoom() || 1;
        const zoomDelta = -e.deltaY * 0.005;
        const factor = Math.min(1.2, Math.max(0.8, 1 + zoomDelta));
        const newZoom = Math.min(10, Math.max(0.1, currentZoom * factor));
        fgRef.current.zoom(newZoom);
      } else {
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
  }, [nodes.length]);

  const handleZoomIn = () => {
    if (fgRef.current) {
      fgRef.current.zoom(fgRef.current.zoom() * 1.3, 400);
    }
  };

  const handleZoomOut = () => {
    if (fgRef.current) {
      fgRef.current.zoom(fgRef.current.zoom() * 0.7, 400);
    }
  };

  const handleResetZoom = () => {
    if (fgRef.current) {
      fgRef.current.zoomToFit(400, 40);
    }
  };

  if (!graphData || nodes.length === 0) {
    return (
      <div className="entity-graph-empty">
        <Share2 size={32} />
        <p>No entity relationships mapped yet for this case.</p>
        <span className="text-muted">
          Run intelligence pipeline to extract entities and discover cross-case linkages.
        </span>
      </div>
    );
  }

  return (
    <div className="entity-graph-panel" ref={containerRef}>
      {/* Graph Toolbar */}
      <div className="graph-toolbar">
        <div className="graph-stats">
          <Share2 size={15} />
          <span>
            <strong>{nodes.length}</strong> Entities / Cases •{' '}
            <strong>{links.length}</strong> Cross-Links
          </span>
        </div>

        <div className="graph-legend">
          <span className="legend-item">
            <span className="legend-dot" style={{ background: NODE_COLORS.case }} />
            Case
          </span>
          <span className="legend-item">
            <span className="legend-dot" style={{ background: NODE_COLORS.phone }} />
            Phone
          </span>
          <span className="legend-item">
            <span className="legend-dot" style={{ background: NODE_COLORS.upi }} />
            UPI
          </span>
          <span className="legend-item">
            <span className="legend-dot" style={{ background: NODE_COLORS.bank_account }} />
            Bank
          </span>
          <span className="legend-item">
            <span className="legend-dot" style={{ background: NODE_COLORS.watchlist }} />
            Watchlist Target
          </span>
        </div>

        <div className="graph-controls">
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
      </div>

      {/* Force-directed Canvas */}
      <div className="graph-canvas-container">
        <ForceGraph2D
          ref={fgRef}
          width={dimensions.width}
          height={dimensions.height}
          graphData={data}
          backgroundColor="#090d16"
          enablePanInteraction={true}
          enableZoomInteraction={false}
          cooldownTicks={120}
          warmupTicks={20}
          d3VelocityDecay={0.3}
          nodeLabel={(node) =>
            `${node.type?.toUpperCase() || 'NODE'}: ${node.label || node.value || node.id}${
              node.on_watchlist ? ' ⚠️ [WATCHLIST HIT]' : ''
            }`
          }
          nodeColor={(node) => node.color}
          nodeVal={(node) => node.size}
          linkColor={() => '#334155'}
          linkWidth={1.5}
          linkDirectionalParticles={2}
          linkDirectionalParticleSpeed={0.005}
          linkDirectionalParticleColor={() => '#60a5fa'}
          onNodeClick={(node) => {
            setSelectedNode(node);
            if (node.type === 'case' && onSelectCase) {
              onSelectCase(node.id);
            }
          }}
          onNodeHover={(node) => {
            setHoveredNode(node);
            if (containerRef.current) {
              const canvas = containerRef.current.querySelector('canvas');
              if (canvas) canvas.style.cursor = node ? 'pointer' : 'grab';
            }
          }}
          nodeCanvasObject={(node, ctx, globalScale) => {
            const label = node.label || node.value || (node.id ? String(node.id).slice(0, 8) : '');
            const fontSize = Math.max(10 / globalScale, 3);
            const radius = node.size || 6;
            const isHovered = node === hoveredNode || node === selectedNode;

            // Hover ring
            if (isHovered) {
              ctx.beginPath();
              ctx.arc(node.x, node.y, radius + 4, 0, 2 * Math.PI, false);
              ctx.strokeStyle = 'rgba(93, 168, 242, 0.9)';
              ctx.lineWidth = 2 / globalScale;
              ctx.stroke();
            }

            // Draw circular node
            ctx.beginPath();
            ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI, false);
            ctx.fillStyle = node.color;
            ctx.fill();

            // Highlight ring for watchlist
            if (node.on_watchlist) {
              ctx.strokeStyle = '#d93636';
              ctx.lineWidth = 3 / globalScale;
              ctx.stroke();
            }

            // Draw text label
            if (globalScale > 0.8 || isHovered) {
              ctx.font = `${fontSize}px 'DM Sans', sans-serif`;
              ctx.textAlign = 'center';
              ctx.textBaseline = 'middle';
              ctx.fillStyle = isHovered ? '#ffffff' : '#cbd5e1';
              ctx.fillText(label, node.x, node.y + radius + fontSize);
            }
          }}
        />
      </div>

      {/* Selected Node Details Drawer */}
      {selectedNode && (
        <div className="graph-node-inspect-bar">
          <div className="inspect-left">
            <span className="inspect-type-badge">{selectedNode.type?.toUpperCase()}</span>
            <span className="inspect-value">{selectedNode.value || selectedNode.label || selectedNode.id}</span>
            {selectedNode.on_watchlist && (
              <span className="inspect-watchlist-alert">
                <ShieldAlert size={12} />
                <span>CONFIRMED FRAUD ENTITY</span>
              </span>
            )}
            {selectedNode.type === 'case' && onSelectCase && (
              <button
                className="inspect-case-btn"
                onClick={() => onSelectCase(selectedNode.id)}
              >
                View Case #{String(selectedNode.id).slice(0, 8)}
              </button>
            )}
          </div>
          <button className="btn-close-inspect" onClick={() => setSelectedNode(null)}>
            ×
          </button>
        </div>
      )}
    </div>
  );
}

export default EntityGraphPanel;
