import React, { useEffect, useState, useCallback, useMemo, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  RefreshCw,
  FileText,
  Mic,
  Image as ImageIcon,
  Share2,
  ShieldCheck,
  AlertTriangle,
  Zap,
  Clock,
  CheckCircle2,
  XCircle,
  ChevronDown,
  ChevronUp,
  Download,
  ExternalLink,
  Copy,
  Check,
} from 'lucide-react';
import {
  getCase,
  getCaseGraph,
  getCaseProvenance,
  analyzeCase,
  submitDecision,
  getCaseEvidenceBlob,
} from '../../api/client';
import SignalCard from './SignalCard';
import ProvenanceTimeline from '../Provenance/ProvenanceTimeline';
import PlaybookPanel from '../Playbook/PlaybookPanel';
import LoadingSkeleton from '../common/LoadingSkeleton';
import { maskIdentifier } from '../../utils/masking';

const POLL_INTERVAL_MS = 3000;
const POLL_MAX_MS = 15 * 60 * 1000;

function basename(ref) {
  if (!ref) return '';
  return String(ref).split(/[\\/]/).pop() || String(ref);
}

function getModuleStateLabel(mod, isProcessing) {
  if (mod && typeof mod === 'object') {
    if (mod.status === 'ok') return { text: 'Completed', cls: 'is-confirmed' };
    if (mod.status === 'degraded') return { text: 'Requires attention', cls: 'is-degraded' };
    if (mod.status === 'failed') return { text: 'Failed', cls: 'is-rejected' };
  }
  if (isProcessing) return { text: 'Processing', cls: 'is-processing' };
  return { text: 'Queued', cls: '' };
}

function buildProcessingStages(caseData, isProcessing) {
  const modules = caseData?.pipeline_metadata?.modules || {};
  const hasCompleted =
    caseData?.risk_score !== null && caseData?.risk_score !== undefined && !isProcessing;

  const fallbackState = (key) => {
    if (modules[key]) return getModuleStateLabel(modules[key], isProcessing);
    if (isProcessing) return { text: 'Processing', cls: 'is-processing' };
    if (hasCompleted) return { text: 'Completed', cls: 'is-confirmed' };
    return { text: 'Queued', cls: '' };
  };

  const evidenceState = () => {
    if (modules.ocr) return getModuleStateLabel(modules.ocr, isProcessing);
    if (isProcessing) return { text: 'Processing', cls: 'is-processing' };
    return { text: 'Completed', cls: 'is-confirmed' };
  };

  return [
    { key: 'evidence', label: 'Evidence processing', ...evidenceState() },
    { key: 'voice', label: 'Voice intelligence', ...fallbackState('voice_intelligence') },
    { key: 'fraud', label: 'Fraud intelligence', ...fallbackState('fraud_intelligence') },
    { key: 'graph', label: 'Entity correlation', ...fallbackState('graph_intelligence') },
    {
      key: 'score',
      label: 'Risk assessment',
      ...(isProcessing
        ? { text: 'Processing', cls: 'is-processing' }
        : hasCompleted
        ? { text: 'Completed', cls: 'is-confirmed' }
        : { text: 'Queued', cls: '' }),
    },
    {
      key: 'explain',
      label: 'Explanation generation',
      ...(caseData?.pipeline_metadata?.explanation_refresh_pending
        ? { text: 'Processing', cls: 'is-processing' }
        : fallbackState('threat_fusion')),
    },
  ];
}

export function CaseDetailPage() {
  const { caseId } = useParams();
  const navigate = useNavigate();

  const [caseData, setCaseData] = useState(null);
  const [graphData, setGraphData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [polling, setPolling] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [analysisError, setAnalysisError] = useState(null);
  const [analysisNotice, setAnalysisNotice] = useState(null);

  const [breakdownOpen, setBreakdownOpen] = useState(false);
  const [provenanceData, setProvenanceData] = useState(null);
  const [breakdownLoading, setBreakdownLoading] = useState(false);
  const [showAuditTools, setShowAuditTools] = useState(false);

  const [pendingDecision, setPendingDecision] = useState(null);
  const [decisionLoading, setDecisionLoading] = useState(false);
  const [decisionError, setDecisionError] = useState(null);
  const [decisionFeedback, setDecisionFeedback] = useState(null);

  const [audioUrl, setAudioUrl] = useState(null);
  const [audioError, setAudioError] = useState(false);
  const [imageUrl, setImageUrl] = useState(null);
  const [imageError, setImageError] = useState(false);
  const [copiedId, setCopiedId] = useState(false);

  const pollTimerRef = useRef(null);
  const elapsedTimerRef = useRef(null);
  const mountedRef = useRef(true);

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current) {
      clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
    if (elapsedTimerRef.current) {
      clearInterval(elapsedTimerRef.current);
      elapsedTimerRef.current = null;
    }
  }, []);

  const fetchFullCase = useCallback(async () => {
    const [caseResp, graphResp] = await Promise.all([
      getCase(caseId),
      getCaseGraph(caseId).catch(() => ({ data: null })),
    ]);
    return {
      c: caseResp.data,
      g: graphResp?.data || null,
    };
  }, [caseId]);

  const startPolling = useCallback(() => {
    stopPolling();
    setPolling(true);
    setElapsedSeconds(0);
    const startedAt = Date.now();

    elapsedTimerRef.current = setInterval(() => {
      if (mountedRef.current) {
        setElapsedSeconds(Math.floor((Date.now() - startedAt) / 1000));
      }
    }, 1000);

    const tick = async () => {
      if (!mountedRef.current) return;
      if (Date.now() - startedAt >= POLL_MAX_MS) {
        stopPolling();
        setPolling(false);
        setAnalysisNotice(
          'Local analysis is taking longer than expected. Check back shortly or refresh.'
        );
        return;
      }
      try {
        const { c, g } = await fetchFullCase();
        if (!mountedRef.current) return;
        setCaseData(c);
        setGraphData(g);

        const waitingPeerRefresh = Boolean(
          c?.pipeline_metadata?.explanation_refresh_pending
        );
        if (c.status !== 'processing' && !waitingPeerRefresh) {
          stopPolling();
          setPolling(false);
          return;
        }
      } catch {
        // Keep polling on transient read glitch
      }
      if (mountedRef.current) {
        pollTimerRef.current = setTimeout(tick, POLL_INTERVAL_MS);
      }
    };

    pollTimerRef.current = setTimeout(tick, POLL_INTERVAL_MS);
  }, [fetchFullCase, stopPolling]);

  const loadInitial = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const { c, g } = await fetchFullCase();
      if (!mountedRef.current) return;
      setCaseData(c);
      setGraphData(g);
      if (c.status === 'processing' || c.pipeline_metadata?.explanation_refresh_pending) {
        startPolling();
      }
    } catch (err) {
      if (!mountedRef.current) return;
      setError(
        err.response?.data?.detail ||
          'Unable to load case details. Confirm the case exists and retry.'
      );
    } finally {
      if (mountedRef.current) setLoading(false);
    }
  }, [fetchFullCase, startPolling]);

  useEffect(() => {
    mountedRef.current = true;
    loadInitial();
    return () => {
      mountedRef.current = false;
      stopPolling();
    };
  }, [loadInitial, stopPolling]);

  // Fetch authenticated audio / screenshot previews when attachments exist
  useEffect(() => {
    let active = true;
    let createdAudioUrl = null;
    let createdImageUrl = null;

    if (caseData?.audio_file_ref) {
      getCaseEvidenceBlob(caseId, 'audio')
        .then((resp) => {
          if (!active) return;
          createdAudioUrl = URL.createObjectURL(resp.data);
          setAudioUrl(createdAudioUrl);
          setAudioError(false);
        })
        .catch(() => {
          if (active) {
            setAudioUrl(null);
            setAudioError(true);
          }
        });
    }

    if (caseData?.screenshot_file_ref) {
      getCaseEvidenceBlob(caseId, 'screenshot')
        .then((resp) => {
          if (!active) return;
          createdImageUrl = URL.createObjectURL(resp.data);
          setImageUrl(createdImageUrl);
          setImageError(false);
        })
        .catch(() => {
          if (active) {
            setImageUrl(null);
            setImageError(true);
          }
        });
    }

    return () => {
      active = false;
      if (createdAudioUrl) URL.revokeObjectURL(createdAudioUrl);
      if (createdImageUrl) URL.revokeObjectURL(createdImageUrl);
    };
  }, [caseId, caseData?.audio_file_ref, caseData?.screenshot_file_ref]);

  const uniqueSignals = useMemo(() => {
    const raw = caseData?.signals;
    if (!Array.isArray(raw)) return [];
    const seen = new Set();
    const out = [];
    for (const sig of raw) {
      if (!sig || typeof sig !== 'object') continue;
      const type = String(sig.type || '').trim().toLowerCase();
      const meta = sig.metadata || {};
      const entVal = String(meta.entity_value || meta.entity_id || '').trim().toLowerCase();
      const typoVal = String(meta.typology_label || meta.typology || '').trim().toLowerCase();
      const excerpt = String(sig.excerpt || '').trim().toLowerCase();
      let key = `${type}:${excerpt}`;
      if (type === 'typology') key = `typology:${typoVal}`;
      else if (['watchlist_match', 'entity_link', 'cross_case_link', 'graph_link'].includes(type) && entVal) {
        key = `${type}:${meta.entity_type || ''}:${entVal}`;
      }
      if (!seen.has(key)) {
        seen.add(key);
        out.push(sig);
      }
    }
    return out;
  }, [caseData?.signals]);

  const connectedCases = useMemo(() => {
    const nodes = graphData?.nodes || [];
    const edges = graphData?.links || graphData?.edges || [];
    const nodesMap = new Map(nodes.map((n) => [n.id, n]));
    const peers = new Map();

    // Map each entity to its connected cases
    const entityMap = new Map();
    for (const e of edges) {
      const s = typeof e.source === 'object' ? e.source.id : e.source;
      const t = typeof e.target === 'object' ? e.target.id : e.target;
      const sNode = nodesMap.get(s);
      const tNode = nodesMap.get(t);
      if (sNode?.type === 'case' && tNode && tNode.type !== 'case') {
        if (!entityMap.has(t)) entityMap.set(t, []);
        entityMap.get(t).push(sNode);
      } else if (tNode?.type === 'case' && sNode && sNode.type !== 'case') {
        if (!entityMap.has(s)) entityMap.set(s, []);
        entityMap.get(s).push(tNode);
      }
    }

    for (const [entId, caseNodes] of entityMap.entries()) {
      const entNode = nodesMap.get(entId);
      const hasCurrent = caseNodes.some((cn) => cn.id === caseId);
      if (!hasCurrent) continue;
      for (const cn of caseNodes) {
        if (cn.id === caseId) continue;
        if (!peers.has(cn.id)) {
          peers.set(cn.id, {
            id: cn.id,
            label: cn.label || `Case #${cn.id.slice(0, 8)}`,
            status: cn.status,
            priority_tier: cn.priority_tier,
            risk_score: cn.risk_score,
            via: [],
          });
        }
        if (entNode) {
          peers.get(cn.id).via.push({
            type: entNode.entity_type || entNode.type,
            value: entNode.value || entNode.label,
            on_watchlist: entNode.on_watchlist,
          });
        }
      }
    }
    return Array.from(peers.values());
  }, [graphData, caseId]);

  const handleStartAnalysis = async () => {
    setAnalysisError(null);
    setAnalysisNotice(null);
    try {
      const resp = await analyzeCase(caseId, { background: true });
      setCaseData((prev) => (prev ? { ...prev, status: resp.data?.status || 'processing' } : prev));
      startPolling();
    } catch (err) {
      if (err?.response?.status === 409) {
        setCaseData((prev) => (prev ? { ...prev, status: 'processing' } : prev));
        startPolling();
        return;
      }
      setAnalysisError(
        err.response?.data?.detail ||
          'The analysis service is currently unavailable. Check that the local AI service is running, then retry.'
      );
    }
  };

  const handleToggleBreakdown = async () => {
    const next = !breakdownOpen;
    setBreakdownOpen(next);
    if (next && !provenanceData) {
      setBreakdownLoading(true);
      try {
        const resp = await getCaseProvenance(caseId);
        setProvenanceData(resp.data);
      } catch {
        setProvenanceData({ error: 'Unable to load score breakdown.' });
      } finally {
        setBreakdownLoading(false);
      }
    }
  };

  const handleExecuteDecision = async (action) => {
    setDecisionError(null);
    setDecisionFeedback(null);
    setDecisionLoading(true);
    try {
      const resp = await submitDecision(caseId, action);
      setPendingDecision(null);
      const { c, g } = await fetchFullCase();
      setCaseData(c);
      setGraphData(g);
      const rescored = resp.data?.rescored_case_ids?.length || 0;
      const pendingRefresh = resp.data?.explanation_refresh_pending_case_ids || [];
      if (action === 'confirm') {
        setDecisionFeedback(
          `Confirmed and recorded. Watchlist updated${rescored > 0 ? `; ${rescored} connected peer case(s) deterministically re-scored` : ''}.`
        );
      } else {
        setDecisionFeedback('Complaint dismissed as non-fraud / false positive and audit logged.');
      }
      if (pendingRefresh.length > 0) {
        startPolling();
      }
    } catch (err) {
      const detail = err?.response?.data?.detail;
      if (detail && typeof detail === 'object') {
        setDecisionError(
          `Already ${detail.existing_outcome || 'decided'} by ${detail.decided_by || 'an analyst'}.`
        );
      } else {
        setDecisionError(detail || 'Unable to save analyst decision. Please retry.');
      }
    } finally {
      setDecisionLoading(false);
    }
  };

  const handleCopyId = () => {
    navigator.clipboard?.writeText(caseId);
    setCopiedId(true);
    setTimeout(() => setCopiedId(false), 1500);
  };

  if (loading && !caseData) {
    return (
      <div className="page-container">
        <LoadingSkeleton rows={5} type="card" />
      </div>
    );
  }

  if (error && !caseData) {
    return (
      <div className="page-container">
        <div className="ws-card ws-empty-state">
          <AlertTriangle size={28} style={{ color: 'var(--risk-high)' }} />
          <h3>Unable to open case</h3>
          <p>{error}</p>
          <div style={{ display: 'flex', gap: 10 }}>
            <button type="button" className="btn btn-secondary" onClick={loadInitial}>
              Retry
            </button>
            <button type="button" className="btn btn-primary" onClick={() => navigate('/queue')}>
              Back to Complaints
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (!caseData) return null;

  const isProcessing = polling || caseData.status === 'processing';
  const hasScore = caseData.risk_score !== null && caseData.risk_score !== undefined;
  const riskScore = hasScore ? Number(caseData.risk_score) : null;
  const riskTier = caseData.priority_tier ? String(caseData.priority_tier).toUpperCase() : null;
  const tierCls =
    riskTier === 'HIGH' || riskTier === 'CRITICAL'
      ? 'tier-high'
      : riskTier === 'MEDIUM'
      ? 'tier-medium'
      : riskTier === 'LOW'
      ? 'tier-low'
      : 'tier-pending';
  const markerColor =
    riskTier === 'HIGH' || riskTier === 'CRITICAL'
      ? 'var(--risk-high)'
      : riskTier === 'MEDIUM'
      ? 'var(--risk-medium)'
      : 'var(--risk-low)';

  const typologySignal = uniqueSignals.find((s) => s.type === 'typology');
  const detectedCategory =
    typologySignal?.metadata?.typology_label || typologySignal?.metadata?.typology || null;
  const formattedCategory = detectedCategory
    ? String(detectedCategory).replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
    : 'Not yet classified';

  const latestAction =
    caseData.actions?.length > 0 ? caseData.actions[caseData.actions.length - 1] : null;
  const modulesMeta = caseData.pipeline_metadata?.modules || {};
  const ocrMeta = modulesMeta.ocr || null;
  const stages = buildProcessingStages(caseData, isProcessing);
  const canModifyDecision =
    caseData.status !== 'confirmed' && caseData.status !== 'rejected' && !isProcessing;

  const shortTitle =
    (caseData.complaint_text || '').split('\n')[0]?.trim().slice(0, 72) ||
    `Case #${caseData.id.slice(0, 8)}`;

  const hasAnyAiRun = Boolean(
    modulesMeta.voice_intelligence ||
      modulesMeta.fraud_intelligence ||
      modulesMeta.graph_intelligence ||
      hasScore
  );
  const analysisStatusText = isProcessing
    ? `Processing (${elapsedSeconds}s)`
    : !hasAnyAiRun && ocrMeta?.status === 'failed'
    ? 'Not analyzed (OCR unavailable)'
    : caseData.degraded || caseData.partial_analysis
    ? 'Requires attention (Heuristic fallback / partial)'
    : hasScore
    ? 'Completed'
    : 'Not analyzed';

  const reviewStatusText =
    caseData.status === 'confirmed'
      ? `Confirmed Fraud${latestAction?.analyst_name ? ` by ${latestAction.analyst_name}` : ''}`
      : caseData.status === 'rejected'
      ? `Rejected${latestAction?.analyst_name ? ` by ${latestAction.analyst_name}` : ''}`
      : 'Pending Analyst Review';

  return (
    <div className="page-container case-detail-page">
      {/* 8.1 Case Header */}
      <div className="ws-case-header">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, minWidth: 0, flex: 1 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn btn-xs btn-secondary"
              onClick={() => navigate('/queue')}
            >
              <ArrowLeft size={13} />
              <span>Complaints</span>
            </button>
            <span className="ws-case-id">Case #{caseData.id.slice(0, 8)}</span>
            <button
              type="button"
              className="btn btn-xs btn-secondary"
              onClick={handleCopyId}
              title={caseData.id}
            >
              {copiedId ? <Check size={12} /> : <Copy size={12} />}
              <span>{copiedId ? 'Copied UUID' : 'Copy UUID'}</span>
            </button>
            <span className={`ws-status-pill ${caseData.status === 'confirmed' ? 'is-confirmed' : caseData.status === 'rejected' ? 'is-rejected' : isProcessing ? 'is-processing' : ''}`}>
              {caseData.status.toUpperCase()}
            </span>
            <span className={`badge-tier ${tierCls}`}>
              {riskTier || 'UNASSESSED'}
            </span>
            {(caseData.degraded || caseData.partial_analysis) && hasAnyAiRun && (
              <span className="ws-status-pill is-degraded">Degraded: heuristic fallback</span>
            )}
            {!hasAnyAiRun && ocrMeta?.status === 'failed' && (
              <span className="ws-status-pill is-degraded">OCR unavailable (host)</span>
            )}
          </div>

          <h1 className="page-title" style={{ fontSize: 22 }}>
            {shortTitle}
            {(caseData.complaint_text || '').split('\n')[0]?.length > 72 ? '...' : ''}
          </h1>

          <div className="ws-mono" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            Submitted: {new Date(caseData.submitted_at).toLocaleString()}
            {caseData.pipeline_metadata?.completed_at &&
              ` · Last updated: ${new Date(caseData.pipeline_metadata.completed_at).toLocaleString()}`}
          </div>
        </div>

        <div className="header-actions">
          <button
            type="button"
            className="btn btn-sm btn-secondary"
            onClick={loadInitial}
            disabled={loading}
          >
            <RefreshCw size={14} className={loading ? 'spin' : ''} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* 8.2 Two-Column Layout (68% Main / 32% Sticky Summary) */}
      <div className="ws-case-layout">
        {/* Main Region (68%) */}
        <div className="ws-case-main">
          {/* A. Complaint Summary */}
          <section className="ws-card" aria-label="Complaint Summary">
            <div className="ws-card-header">
              <h2 className="ws-card-title">
                <FileText size={16} />
                <span>A. Complaint Summary</span>
              </h2>
            </div>

            {caseData.complaint_text ? (
              <p
                style={{
                  fontSize: 14,
                  lineHeight: 1.6,
                  color: 'var(--text-primary)',
                  whiteSpace: 'pre-wrap',
                }}
              >
                {caseData.complaint_text}
              </p>
            ) : (
              <p style={{ fontSize: 13, color: 'var(--text-muted)' }}>
                No written complaint description was entered; evidence was submitted via attached files or transaction telemetry.
              </p>
            )}

            {caseData.transaction_data && (
              <div style={{ marginTop: 16, paddingTop: 14, borderTop: '1px solid var(--border-default)' }}>
                <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 8 }}>
                  Recorded Transaction Telemetry
                </div>
                <pre
                  className="ws-mono"
                  style={{
                    background: 'var(--bg-input)',
                    border: '1px solid var(--border-default)',
                    borderRadius: 'var(--radius-input)',
                    padding: 12,
                    fontSize: 12,
                    color: 'var(--text-secondary)',
                    overflowX: 'auto',
                  }}
                >
                  {JSON.stringify(caseData.transaction_data, null, 2)}
                </pre>
              </div>
            )}
          </section>

          {/* B. Evidence */}
          <section className="ws-card" aria-label="Submitted Evidence">
            <div className="ws-card-header">
              <h2 className="ws-card-title">
                <Mic size={16} />
                <span>B. Evidence</span>
              </h2>
            </div>

            {!caseData.audio_file_ref && !caseData.screenshot_file_ref && !caseData.transcript ? (
              <p style={{ fontSize: 13, color: 'var(--text-muted)' }}>
                No audio or document files were attached to this complaint.
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                {(caseData.audio_file_ref || caseData.transcript) && (
                  <div
                    style={{
                      background: 'var(--bg-input)',
                      border: '1px solid var(--border-default)',
                      borderRadius: 'var(--radius-card)',
                      padding: 14,
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginBottom: 10 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <Mic size={15} style={{ color: 'var(--state-info)' }} />
                        <span className="ws-mono" style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                          {basename(caseData.audio_file_ref) || 'Speech Transcript'}
                        </span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span className="ws-status-pill">
                          ASR: {modulesMeta.voice_intelligence?.reason || (caseData.transcript ? 'Transcribed' : isProcessing ? 'Processing' : 'Pending analysis')}
                        </span>
                        {audioUrl && (
                          <a
                            href={audioUrl}
                            download={basename(caseData.audio_file_ref) || 'evidence-audio.wav'}
                            className="btn btn-xs btn-secondary"
                          >
                            <Download size={12} />
                            <span>Download</span>
                          </a>
                        )}
                      </div>
                    </div>

                    {audioUrl ? (
                      <audio controls src={audioUrl} style={{ width: '100%', height: 36, marginBottom: 10 }} />
                    ) : caseData.audio_file_ref && audioError ? (
                      <p style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 8 }}>
                        Audio playback preview unavailable for this file path.
                      </p>
                    ) : null}

                    {caseData.transcript ? (
                      <div style={{ marginTop: 8 }}>
                        <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 4 }}>
                          Speech Transcript (Whisper ASR)
                        </div>
                        <p style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5, whiteSpace: 'pre-wrap' }}>
                          {caseData.transcript}
                        </p>
                      </div>
                    ) : (
                      <p style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                        No transcript produced yet.
                      </p>
                    )}
                  </div>
                )}

                {caseData.screenshot_file_ref && (
                  <div
                    style={{
                      background: 'var(--bg-input)',
                      border: '1px solid var(--border-default)',
                      borderRadius: 'var(--radius-card)',
                      padding: 14,
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginBottom: 10 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <ImageIcon size={15} style={{ color: 'var(--risk-medium)' }} />
                        <span className="ws-mono" style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                          {basename(caseData.screenshot_file_ref)}
                        </span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span className={`ws-status-pill ${ocrMeta?.status === 'failed' ? 'is-degraded' : ocrMeta?.status === 'ok' ? 'is-confirmed' : ''}`}>
                          OCR: {ocrMeta?.status === 'ok' ? 'Completed' : ocrMeta?.reason || 'Pending'}
                        </span>
                        {imageUrl && (
                          <a
                            href={imageUrl}
                            download={basename(caseData.screenshot_file_ref)}
                            className="btn btn-xs btn-secondary"
                          >
                            <Download size={12} />
                            <span>Open / Download</span>
                          </a>
                        )}
                      </div>
                    </div>

                    {imageUrl ? (
                      <img
                        src={imageUrl}
                        alt={`Uploaded evidence ${basename(caseData.screenshot_file_ref)}`}
                        style={{
                          maxWidth: '100%',
                          maxHeight: 320,
                          borderRadius: 'var(--radius-input)',
                          border: '1px solid var(--border-default)',
                          display: 'block',
                        }}
                      />
                    ) : imageError ? (
                      <p style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                        Inline image preview unavailable for this file path.
                      </p>
                    ) : null}
                  </div>
                )}
              </div>
            )}
          </section>

          {/* C. AI Findings */}
          <section className="ws-card" aria-label="AI Findings">
            <div className="ws-card-header">
              <h2 className="ws-card-title">
                <Zap size={16} />
                <span>C. AI Findings</span>
              </h2>
              <span className="ws-mono" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                Typology: {formattedCategory}
              </span>
            </div>

            {uniqueSignals.length > 0 ? (
              <div className="signals-grid signals-grid-vertical">
                {uniqueSignals.map((sig, idx) => (
                  <SignalCard key={idx} signal={sig} />
                ))}
              </div>
            ) : (
              <div className="ws-empty-state" style={{ padding: '24px 12px' }}>
                <p>
                  {isProcessing
                    ? 'AI modules are currently analyzing evidence and extracting signals...'
                    : 'No AI signals have been produced yet. Use Start Analysis in the summary panel.'}
                </p>
              </div>
            )}

            {Object.keys(modulesMeta).length > 0 && (
              <div style={{ marginTop: 16, paddingTop: 14, borderTop: '1px solid var(--border-default)' }}>
                <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 8 }}>
                  Module Processing Status
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                  {Object.entries(modulesMeta).map(([modName, meta]) => {
                    const st = getModuleStateLabel(meta, false);
                    return (
                      <span key={modName} className={`ws-status-pill ${st.cls}`}>
                        {modName.replace(/_/g, ' ')}: {meta?.status || 'unknown'}
                        {meta?.reason ? ` (${meta.reason})` : ''}
                      </span>
                    );
                  })}
                </div>
              </div>
            )}
          </section>

          {/* D. Explainability */}
          <section className="ws-card" aria-label="Why this case was prioritised">
            <div className="ws-card-header">
              <h2 className="ws-card-title">Why this case was prioritised</h2>
              <button
                type="button"
                className="btn btn-xs btn-secondary score-breakdown-toggle"
                aria-expanded={breakdownOpen}
                onClick={handleToggleBreakdown}
              >
                <span>Score breakdown</span>
                {breakdownOpen ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
              </button>
            </div>

            {caseData.explanation ? (
              <p style={{ fontSize: 14, lineHeight: 1.6, color: 'var(--text-primary)', whiteSpace: 'pre-wrap' }}>
                {caseData.explanation}
              </p>
            ) : (
              <p style={{ fontSize: 13, color: 'var(--text-muted)' }}>
                Run intelligence analysis to generate an evidence-grounded rationale.
              </p>
            )}

            {breakdownOpen && (
              <div
                className="score-breakdown-panel"
                style={{
                  marginTop: 14,
                  padding: 14,
                  background: 'var(--bg-input)',
                  border: '1px solid var(--border-default)',
                  borderRadius: 'var(--radius-input)',
                }}
              >
                {breakdownLoading ? (
                  <span style={{ fontSize: 13, color: 'var(--text-muted)' }}>Loading score breakdown...</span>
                ) : provenanceData?.score_waterfall?.length > 0 ? (
                  <ul className="score-waterfall-list">
                    {provenanceData.score_waterfall.map((item, i) => (
                      <li key={i} className="score-waterfall-row">
                        <span className="waterfall-step-label">{item.step}</span>
                        <span className="waterfall-step-delta">
                          {item.delta > 0 ? `+${item.delta}` : item.delta}
                        </span>
                        <span className="waterfall-step-total">Total: {item.total}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <span style={{ fontSize: 13, color: 'var(--text-muted)' }}>
                    {provenanceData?.error || 'No deterministic waterfall breakdown available yet.'}
                  </span>
                )}
              </div>
            )}

            {/* Separation of Evidence, AI Interpretation, Score, Analyst Review */}
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
                gap: 10,
                marginTop: 16,
                paddingTop: 14,
                borderTop: '1px solid var(--border-default)',
              }}
            >
              <div style={{ background: 'var(--bg-input)', border: '1px solid var(--border-default)', borderRadius: 'var(--radius-input)', padding: 10 }}>
                <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                  Source Evidence
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4 }}>
                  Complaint text, uploaded audio/image, and transaction fields.
                </div>
              </div>
              <div style={{ background: 'var(--bg-input)', border: '1px solid var(--border-default)', borderRadius: 'var(--radius-input)', padding: 10 }}>
                <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                  AI Interpretation
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4 }}>
                  Typology &amp; linguistic cues only; subject to false positives.
                </div>
              </div>
              <div style={{ background: 'var(--bg-input)', border: '1px solid var(--border-default)', borderRadius: 'var(--radius-input)', padding: 10 }}>
                <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                  Deterministic Score
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4 }}>
                  Auditable rule-weighted 0–100 priority index (never probability of guilt).
                </div>
              </div>
              <div style={{ background: 'var(--bg-input)', border: '1px solid var(--border-default)', borderRadius: 'var(--radius-input)', padding: 10 }}>
                <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                  Analyst Decision
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4 }}>
                  {reviewStatusText}.
                </div>
              </div>
            </div>

            <div style={{ marginTop: 14 }}>
              <button
                type="button"
                className="btn btn-xs btn-secondary"
                onClick={() => setShowAuditTools((prev) => !prev)}
              >
                {showAuditTools ? 'Hide Provenance & Playbook' : 'Show Provenance Timeline & Playbook'}
              </button>
              {showAuditTools && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 16, marginTop: 14 }}>
                  <ProvenanceTimeline caseId={caseData.id} />
                  <PlaybookPanel caseId={caseData.id} />
                </div>
              )}
            </div>
          </section>

          {/* E. Connected Intelligence */}
          <section className="ws-card" aria-label="Connected Intelligence">
            <div className="ws-card-header">
              <h2 className="ws-card-title">
                <Share2 size={16} />
                <span>E. Connected Intelligence</span>
              </h2>
              <button
                type="button"
                className="btn btn-xs btn-secondary"
                onClick={() => navigate(`/graph?caseId=${caseData.id}`)}
              >
                <span>Open in Network Graph</span>
                <ExternalLink size={12} />
              </button>
            </div>

            {caseData.entities?.length > 0 && (
              <div style={{ marginBottom: 16 }}>
                <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 8 }}>
                  Extracted Identifiers ({caseData.entities.length})
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                  {caseData.entities.map((ent) => (
                    <span
                      key={ent.id}
                      className={`ws-status-pill ${ent.on_watchlist ? 'is-rejected' : ''}`}
                    >
                      <span style={{ fontWeight: 600 }}>{String(ent.type).toUpperCase()}:</span>
                      <span className="ws-mono">{maskIdentifier(ent.type, ent.value)}</span>
                      {ent.on_watchlist && <span>(WATCHLIST)</span>}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div>
              <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 8 }}>
                Related Complaints ({connectedCases.length})
              </div>
              {connectedCases.length > 0 ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {connectedCases.map((peer) => (
                    <button
                      key={peer.id}
                      type="button"
                      className="ws-stage-row"
                      style={{ width: '100%', cursor: 'pointer', padding: '10px 12px' }}
                      onClick={() => navigate(`/cases/${peer.id}`)}
                    >
                      <div style={{ textAlign: 'left' }}>
                        <div className="ws-case-id">{peer.label}</div>
                        <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                          Shared identifier:{' '}
                          {peer.via.map((v) => `${String(v.type).toUpperCase()} (${maskIdentifier(v.type, v.value)})`).join(', ')}
                        </div>
                      </div>
                      <span className="badge-tier tier-pending">
                        {peer.priority_tier || 'OPEN'}
                      </span>
                    </button>
                  ))}
                </div>
              ) : (
                <p style={{ fontSize: 13, color: 'var(--text-muted)' }}>
                  No cross-case connections identified for this complaint yet.
                </p>
              )}
            </div>
          </section>
        </div>

        {/* Right-Side Sticky Intelligence Summary (32%) */}
        <aside className="ws-case-aside" aria-label="Intelligence Summary and Review Actions">
          {/* Risk Assessment Card */}
          <div className="ws-card">
            <div className="ws-card-header" style={{ marginBottom: 6 }}>
              <h2 className="ws-card-title">Risk Assessment</h2>
              <span className={`badge-tier ${tierCls}`}>
                {riskTier || 'UNASSESSED'}
              </span>
            </div>
            <p style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              Evidence-based investigation priority
            </p>

            <div className="ws-risk-scale-wrap">
              <div className="ws-risk-score-row">
                <div>
                  <span className="ws-risk-number">{hasScore ? riskScore : '—'}</span>
                  <span className="ws-risk-outof">/ 100</span>
                </div>
                <span style={{ fontSize: 11, color: 'var(--text-subtle)' }}>
                  Deterministic score
                </span>
              </div>

              <div className="ws-risk-scale-bar" aria-label="Risk tier thresholds bar">
                <div className="ws-scale-seg low" title="LOW: 0-44" />
                <div className="ws-scale-seg medium" title="MEDIUM: 45-74" />
                <div className="ws-scale-seg high" title="HIGH: 75-100" />
              </div>

              {hasScore && (
                <div className="ws-scale-marker-track">
                  <div
                    className="ws-scale-marker"
                    style={{
                      left: `${Math.min(100, Math.max(0, riskScore))}%`,
                      background: markerColor,
                    }}
                  />
                </div>
              )}

              <div className="ws-scale-labels">
                <span>LOW 0–44</span>
                <span>MED 45–74</span>
                <span>HIGH 75–100</span>
              </div>
            </div>

            <dl className="ws-summary-dl">
              <div className="ws-summary-item">
                <dt>Fraud Category</dt>
                <dd>{formattedCategory}</dd>
              </div>
              <div className="ws-summary-item">
                <dt>Detected Signals</dt>
                <dd className="ws-mono">{uniqueSignals.length}</dd>
              </div>
              <div className="ws-summary-item">
                <dt>Connected Cases</dt>
                <dd className="ws-mono">{connectedCases.length}</dd>
              </div>
              <div className="ws-summary-item">
                <dt>Analysis Status</dt>
                <dd>{analysisStatusText}</dd>
              </div>
              <div className="ws-summary-item">
                <dt>Analyst Review</dt>
                <dd>{reviewStatusText}</dd>
              </div>
            </dl>

            {analysisError && (
              <div className="alert alert-danger" role="alert" style={{ marginBottom: 12, fontSize: 12 }}>
                <span>{analysisError}</span>
              </div>
            )}
            {analysisNotice && (
              <div className="alert alert-warning" style={{ marginBottom: 12, fontSize: 12 }}>
                <span>{analysisNotice}</span>
              </div>
            )}

            <button
              type="button"
              className="btn btn-primary btn-block"
              onClick={handleStartAnalysis}
              disabled={isProcessing || caseData.status === 'confirmed' || caseData.status === 'rejected'}
              title={
                caseData.status === 'confirmed' || caseData.status === 'rejected'
                  ? 'Analysis is locked after analyst confirmation/rejection'
                  : 'Run local AI and graph intelligence pipeline'
              }
            >
              <Zap size={15} className={isProcessing ? 'spin' : ''} />
              <span>
                {isProcessing
                  ? `Processing... (${elapsedSeconds}s)`
                  : !hasAnyAiRun
                  ? 'Start Analysis'
                  : caseData.degraded || caseData.partial_analysis
                  ? 'Retry Analysis'
                  : 'Re-run Analysis'}
              </span>
            </button>
          </div>

          {/* 9. Intelligence Processing Card */}
          <div className="ws-card">
            <div className="ws-card-header" style={{ marginBottom: 12 }}>
              <h2 className="ws-card-title">
                <Clock size={15} />
                <span>Intelligence Processing</span>
              </h2>
              {isProcessing && (
                <span className="ws-status-pill is-processing" data-testid="processing-indicator">
                  Running ({elapsedSeconds}s)
                </span>
              )}
            </div>
            <ul className="ws-stage-list">
              {stages.map((st) => (
                <li key={st.key} className="ws-stage-row">
                  <span className="ws-stage-name">{st.label}</span>
                  <span className={`ws-status-pill ${st.cls}`}>{st.text}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* 11. Analyst Review Panel */}
          <div className="ws-card">
            <div className="ws-card-header" style={{ marginBottom: 10 }}>
              <h2 className="ws-card-title">
                <ShieldCheck size={15} />
                <span>Analyst Review</span>
              </h2>
            </div>

            <p style={{ fontSize: 12, color: 'var(--text-muted)', lineHeight: 1.45, marginBottom: 12 }}>
              AI outputs are decision support only. Watchlist promotion and case closure require explicit human analyst confirmation.
            </p>

            {decisionFeedback && (
              <div className="ws-status-pill is-confirmed" style={{ width: '100%', whiteSpace: 'normal', padding: '8px 10px', marginBottom: 10 }}>
                {decisionFeedback}
              </div>
            )}

            {decisionError && (
              <div className="alert alert-danger" role="alert" style={{ marginBottom: 10, fontSize: 12 }}>
                <span>{decisionError}</span>
              </div>
            )}

            {caseData.status === 'confirmed' || caseData.status === 'rejected' ? (
              <div style={{ background: 'var(--bg-input)', border: '1px solid var(--border-default)', borderRadius: 'var(--radius-input)', padding: 12 }}>
                <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                  {caseData.status === 'confirmed' ? 'Confirmed Fraud' : 'Rejected / False Positive'}
                </div>
                {latestAction && (
                  <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 4 }}>
                    Recorded by {latestAction.analyst_name || 'Analyst'} on{' '}
                    {new Date(latestAction.created_at).toLocaleString()}
                  </div>
                )}
              </div>
            ) : pendingDecision ? (
              <div style={{ background: 'var(--bg-input)', border: '1px solid var(--border-emphasis)', borderRadius: 'var(--radius-input)', padding: 12 }}>
                <p style={{ fontSize: 13, color: 'var(--text-primary)', marginBottom: 10 }}>
                  {pendingDecision === 'confirm'
                    ? 'Confirm verified fraud finding and promote linked identifiers to the active watchlist?'
                    : 'Dismiss this complaint as non-fraudulent / false positive?'}
                </p>
                <div style={{ display: 'flex', gap: 8 }}>
                  <button
                    type="button"
                    className={`btn btn-sm ${pendingDecision === 'confirm' ? 'btn-success' : 'btn-danger'}`}
                    onClick={() => handleExecuteDecision(pendingDecision)}
                    disabled={decisionLoading}
                    style={{ flex: 1 }}
                  >
                    {decisionLoading
                      ? 'Saving...'
                      : pendingDecision === 'confirm'
                      ? 'Confirm Decision'
                      : 'Confirm Reject'}
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm btn-secondary"
                    onClick={() => setPendingDecision(null)}
                    disabled={decisionLoading}
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <button
                  type="button"
                  className="btn btn-success btn-block"
                  disabled={!canModifyDecision || decisionLoading}
                  onClick={() => setPendingDecision('confirm')}
                >
                  <CheckCircle2 size={15} />
                  <span>Confirm Finding</span>
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-block"
                  disabled={!canModifyDecision || decisionLoading}
                  onClick={() => setPendingDecision('reject')}
                >
                  <XCircle size={15} />
                  <span>Dismiss as False Positive</span>
                </button>
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}

export default CaseDetailPage;
