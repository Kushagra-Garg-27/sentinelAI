import { useState, useCallback, useRef, useEffect } from 'react';
import {
  getCases,
  getCase,
  getCaseGraph,
  analyzeCase as apiAnalyzeCase,
  submitDecision as apiSubmitDecision,
  seedDemoCases,
} from '../api/client';

const POLL_INTERVAL_MS = 3000;
const POLL_MAX_MS = 15 * 60 * 1000;

export function useCases() {
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [pollNotice, setPollNotice] = useState(null);
  const [selectedCase, setSelectedCase] = useState(null);
  const [caseGraph, setCaseGraph] = useState(null);
  const [analyzingId, setAnalyzingId] = useState(null);
  const [analyzingElapsed, setAnalyzingElapsed] = useState(0);
  const [actionLoading, setActionLoading] = useState(false);

  const pollTimeoutRef = useRef(null);
  const elapsedIntervalRef = useRef(null);
  const refreshPollRef = useRef(null);
  const mountedRef = useRef(true);

  const clearPollTimers = useCallback(() => {
    if (pollTimeoutRef.current) {
      clearTimeout(pollTimeoutRef.current);
      pollTimeoutRef.current = null;
    }
    if (elapsedIntervalRef.current) {
      clearInterval(elapsedIntervalRef.current);
      elapsedIntervalRef.current = null;
    }
    if (refreshPollRef.current) {
      clearTimeout(refreshPollRef.current);
      refreshPollRef.current = null;
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      clearPollTimers();
    };
  }, [clearPollTimers]);

  const fetchCases = useCallback(async (statusFilter) => {
    setLoading(true);
    setError(null);
    try {
      const resp = await getCases(statusFilter || undefined);
      setCases(resp.data?.cases || []);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to fetch cases');
    } finally {
      setLoading(false);
    }
  }, []);

  const pollPeerRefreshes = useCallback((pendingIds) => {
    if (!Array.isArray(pendingIds) || pendingIds.length === 0) return;
    if (refreshPollRef.current) {
      clearTimeout(refreshPollRef.current);
      refreshPollRef.current = null;
    }
    let remaining = [...pendingIds];
    let attempts = 0;

    const tick = async () => {
      if (!mountedRef.current || remaining.length === 0 || attempts >= 60) {
        return;
      }
      attempts += 1;
      const results = await Promise.all(
        remaining.map((id) => getCase(id).then((r) => r.data).catch(() => null))
      );
      if (!mountedRef.current) return;
      const byId = new Map();
      for (const item of results) {
        if (item?.id) byId.set(item.id, item);
      }
      if (byId.size > 0) {
        setCases((prev) => prev.map((c) => byId.get(c.id) || c));
        setSelectedCase((prev) => (prev && byId.get(prev.id) ? byId.get(prev.id) : prev));
      }
      remaining = remaining.filter((id) => {
        const latest = byId.get(id);
        return !latest || Boolean(latest.pipeline_metadata?.explanation_refresh_pending);
      });
      if (remaining.length > 0 && mountedRef.current) {
        refreshPollRef.current = setTimeout(tick, POLL_INTERVAL_MS);
      }
    };

    refreshPollRef.current = setTimeout(tick, POLL_INTERVAL_MS);
  }, []);

  const selectCaseById = useCallback(async (caseId) => {
    if (!caseId) {
      setSelectedCase(null);
      setCaseGraph(null);
      return;
    }
    setLoading(true);
    try {
      const [caseResp, graphResp] = await Promise.all([
        getCase(caseId),
        getCaseGraph(caseId).catch(() => ({ data: null })),
      ]);
      setSelectedCase(caseResp.data);
      setCaseGraph(graphResp?.data || null);
      if (caseResp.data?.pipeline_metadata?.explanation_refresh_pending) {
        pollPeerRefreshes([caseId]);
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to fetch case details');
    } finally {
      setLoading(false);
    }
  }, [pollPeerRefreshes]);

  const runAnalysis = useCallback(
    (caseId) => {
      clearPollTimers();
      setPollNotice(null);
      setError(null);
      setAnalyzingId(caseId);
      setAnalyzingElapsed(0);
      const startedAt = Date.now();

      elapsedIntervalRef.current = setInterval(() => {
        if (!mountedRef.current) return;
        setAnalyzingElapsed(Math.floor((Date.now() - startedAt) / 1000));
      }, 1000);

      return new Promise((resolve, reject) => {
        const pollOnce = async () => {
          if (!mountedRef.current) {
            clearPollTimers();
            resolve(null);
            return;
          }
          if (Date.now() - startedAt >= POLL_MAX_MS) {
            clearPollTimers();
            setAnalyzingId(null);
            setPollNotice('Still processing — check the queue');
            resolve(null);
            return;
          }
          try {
            const resp = await getCase(caseId);
            if (!mountedRef.current) return;
            const latest = resp.data;
            if (latest.status !== 'processing') {
              clearPollTimers();
              setCases((prev) => prev.map((c) => (c.id === caseId ? latest : c)));
              setSelectedCase((prev) => (prev?.id === caseId ? latest : prev));
              try {
                const gResp = await getCaseGraph(caseId);
                if (mountedRef.current) {
                  setCaseGraph(gResp.data);
                }
              } catch {
                // Ignore graph fetch error
              }
              if (mountedRef.current) {
                setAnalyzingId(null);
              }
              resolve(latest);
              return;
            }
          } catch {
            // Keep polling until deadline if transient read error
          }
          if (mountedRef.current) {
            pollTimeoutRef.current = setTimeout(pollOnce, POLL_INTERVAL_MS);
          }
        };

        const trigger = async () => {
          try {
            const resp = await apiAnalyzeCase(caseId, { background: true });
            const initial = resp.data;
            if (!mountedRef.current) return;
            setCases((prev) =>
              prev.map((c) => (c.id === caseId ? { ...c, status: initial.status } : c))
            );
            setSelectedCase((prev) =>
              prev?.id === caseId ? { ...prev, status: initial.status } : prev
            );
            pollTimeoutRef.current = setTimeout(pollOnce, POLL_INTERVAL_MS);
          } catch (err) {
            if (err?.response?.status === 409) {
              pollTimeoutRef.current = setTimeout(pollOnce, POLL_INTERVAL_MS);
              return;
            }
            clearPollTimers();
            if (mountedRef.current) {
              setAnalyzingId(null);
              setError(err.response?.data?.detail || 'Analysis failed');
            }
            reject(err);
          }
        };

        trigger();
      });
    },
    [clearPollTimers]
  );

  const recordDecision = useCallback(async (caseId, action) => {
    setActionLoading(true);
    try {
      const resp = await apiSubmitDecision(caseId, action);
      const updated = resp.data;
      setCases((prev) => prev.map((c) => (c.id === caseId ? updated : c)));
      if (selectedCase?.id === caseId) {
        setSelectedCase(updated);
      }
      if (Array.isArray(updated?.rescored_case_ids) && updated.rescored_case_ids.length > 0) {
        const peerResults = await Promise.all(
          updated.rescored_case_ids.map((id) => getCase(id).then((r) => r.data).catch(() => null))
        );
        const byId = new Map();
        for (const item of peerResults) {
          if (item?.id) byId.set(item.id, item);
        }
        if (byId.size > 0 && mountedRef.current) {
          setCases((prev) => prev.map((c) => byId.get(c.id) || c));
        }
      }
      if (
        Array.isArray(updated?.explanation_refresh_pending_case_ids) &&
        updated.explanation_refresh_pending_case_ids.length > 0
      ) {
        pollPeerRefreshes(updated.explanation_refresh_pending_case_ids);
      }
      return updated;
    } catch (err) {
      setError(err.response?.data?.detail || 'Decision submission failed');
      throw err;
    } finally {
      setActionLoading(false);
    }
  }, [selectedCase, pollPeerRefreshes]);

  const seedDemo = useCallback(async () => {
    setLoading(true);
    try {
      const resp = await seedDemoCases();
      await fetchCases();
      return resp.data;
    } catch (err) {
      setError(err.response?.data?.detail || 'Demo seeding failed');
      throw err;
    } finally {
      setLoading(false);
    }
  }, [fetchCases]);

  return {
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
    setSelectedCase,
  };
}
