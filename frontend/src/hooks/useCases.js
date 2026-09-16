import { useState, useCallback } from 'react';
import {
  getCases,
  getCase,
  getCaseGraph,
  analyzeCase as apiAnalyzeCase,
  submitDecision as apiSubmitDecision,
  seedDemoCases,
} from '../api/client';

export function useCases() {
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [selectedCase, setSelectedCase] = useState(null);
  const [caseGraph, setCaseGraph] = useState(null);
  const [analyzingId, setAnalyzingId] = useState(null);
  const [actionLoading, setActionLoading] = useState(false);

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
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to fetch case details');
    } finally {
      setLoading(false);
    }
  }, []);

  const runAnalysis = useCallback(async (caseId) => {
    setAnalyzingId(caseId);
    try {
      const resp = await apiAnalyzeCase(caseId);
      const updated = resp.data;
      setCases((prev) => prev.map((c) => (c.id === caseId ? updated : c)));
      if (selectedCase?.id === caseId) {
        setSelectedCase(updated);
        try {
          const gResp = await getCaseGraph(caseId);
          setCaseGraph(gResp.data);
        } catch {
          // Ignore graph fetch error
        }
      }
      return updated;
    } catch (err) {
      setError(err.response?.data?.detail || 'Analysis failed');
      throw err;
    } finally {
      setAnalyzingId(null);
    }
  }, [selectedCase]);

  const recordDecision = useCallback(async (caseId, action) => {
    setActionLoading(true);
    try {
      const resp = await apiSubmitDecision(caseId, action);
      const updated = resp.data;
      setCases((prev) => prev.map((c) => (c.id === caseId ? updated : c)));
      if (selectedCase?.id === caseId) {
        setSelectedCase(updated);
      }
      return updated;
    } catch (err) {
      setError(err.response?.data?.detail || 'Decision submission failed');
      throw err;
    } finally {
      setActionLoading(false);
    }
  }, [selectedCase]);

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
    selectedCase,
    caseGraph,
    analyzingId,
    actionLoading,
    fetchCases,
    selectCaseById,
    runAnalysis,
    recordDecision,
    seedDemo,
    setSelectedCase,
  };
}
