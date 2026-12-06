/**
 * SentinelAI — API Client
 *
 * Centralized HTTP client for communicating with the FastAPI backend.
 * All API calls go through this module.
 */

import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// ── Request interceptor: attach auth token ───────────────
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('sentinel_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// ── Response interceptor: handle auth errors ─────────────
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('sentinel_token');
      localStorage.removeItem('sentinel_user');
    }
    return Promise.reject(error);
  }
);

// ── API Functions ─────────────────────────────────────────

// Health
export const healthCheck = () => api.get('/health');
export const healthCheckReady = () => api.get('/health/ready');

// Auth
export const login = (email, password) =>
  api.post('/auth/login', { email, password });

export const getMe = () => api.get('/auth/me');

// Cases
export const getCases = (status) =>
  api.get('/cases', { params: status ? { status } : {} });

export const getCase = (caseId) =>
  api.get(`/cases/${caseId}`);

export const getCaseGraph = (caseId) =>
  api.get(`/cases/${caseId}/graph`);

export const getCaseEvidenceBlob = (caseId, fileKind) =>
  api.get(`/cases/${caseId}/evidence/${fileKind}`, { responseType: 'blob' });

export const submitCase = (formData) =>
  api.post('/cases', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });

export const submitDecision = (caseId, action) =>
  api.post(`/cases/${caseId}/decision`, { action });

export const analyzeCase = (caseId, { background = false } = {}) =>
  api.post(`/cases/${caseId}/analyze`, null, {
    params: background ? { background: true } : {},
  });

// Playbooks
export const getCasePlaybook = (caseId) =>
  api.get(`/cases/${caseId}/playbook`);

export const togglePlaybookStep = (caseId, stepId) =>
  api.post(`/cases/${caseId}/playbook/toggle-step`, { step_id: stepId });

// Fraud Pattern Fingerprints
export const getCaseFingerprint = (caseId) =>
  api.get(`/cases/${caseId}/fingerprint`);

// Evidence Provenance Timeline
export const getCaseProvenance = (caseId) =>
  api.get(`/cases/${caseId}/provenance`);

// Watchlist
export const getWatchlist = (type) =>
  api.get('/watchlist', { params: type ? { entity_type: type } : {} });

export const addToWatchlist = (data) =>
  api.post('/watchlist', data);

export const removeFromWatchlist = (entityId) =>
  api.delete(`/watchlist/${entityId}`);

// Demo Scenarios
export const seedDemoCases = () =>
  api.post('/demo/seed');

// Dashboard & Aggregations
export const getStats = () =>
  api.get('/stats');

// Command Center
export const getCommandCenter = (since) =>
  api.get('/command-center', { params: since ? { since } : {} });

export default api;
