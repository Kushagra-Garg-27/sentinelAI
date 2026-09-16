/**
 * SentinelAI — Analyst Dashboard Application
 *
 * Modern modular shell with React Router, Auth Context, and specialist views.
 */

import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuthContext } from './context/AuthContext';
import AppLayout from './components/Layout/AppLayout';
import LoginPage from './components/Auth/LoginPage';
import DashboardPage from './components/Dashboard/DashboardPage';
import QueuePage from './components/Queue/QueuePage';
import IntakePage from './components/Intake/IntakePage';
import WatchlistPage from './components/Watchlist/WatchlistPage';
import ArchitecturePage from './components/Architecture/ArchitecturePage';
import './App.css';

function AuthenticatedApp() {
  const { user, loading } = useAuthContext();

  if (loading) {
    return (
      <div className="app-loading-screen">
        <div className="spinner-large" />
        <p>Initializing SentinelAI Operational Workspace...</p>
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/queue" element={<QueuePage />} />
        <Route path="/intake" element={<IntakePage />} />
        <Route path="/watchlist" element={<WatchlistPage />} />
        <Route path="/architecture" element={<ArchitecturePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AuthenticatedApp />
    </AuthProvider>
  );
}
