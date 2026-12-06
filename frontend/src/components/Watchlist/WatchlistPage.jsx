import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ShieldAlert,
  Plus,
  Trash2,
  Phone,
  CreditCard,
  Building2,
  ExternalLink,
} from 'lucide-react';
import { useWatchlist } from '../../hooks/useWatchlist';
import LoadingSkeleton from '../common/LoadingSkeleton';

export function WatchlistPage() {
  const navigate = useNavigate();
  const { entries, loading, error, fetchWatchlist, addEntry, removeEntry } = useWatchlist();

  const [typeFilter, setTypeFilter] = useState('all');
  const [showAddModal, setShowAddModal] = useState(false);
  const [newType, setNewType] = useState('phone');
  const [newValue, setNewValue] = useState('');
  const [newReason, setNewReason] = useState('');
  const [actionError, setActionError] = useState(null);
  const [confirmRemoveId, setConfirmRemoveId] = useState(null);

  useEffect(() => {
    fetchWatchlist(typeFilter === 'all' ? null : typeFilter);
  }, [fetchWatchlist, typeFilter]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setActionError(null);
    if (!newValue.trim()) {
      setActionError('Enter an identifier value before saving.');
      return;
    }

    try {
      await addEntry({
        entity_type: newType,
        value: newValue.trim(),
        reason: newReason.trim() || 'Manual analyst registry',
      });
      setShowAddModal(false);
      setNewValue('');
      setNewReason('');
    } catch (err) {
      setActionError(err.response?.data?.detail || 'Failed to add entity to watchlist.');
    }
  };

  const handleRemove = async (entityId) => {
    setActionError(null);
    try {
      await removeEntry(entityId);
      setConfirmRemoveId(null);
    } catch (err) {
      setActionError(err.response?.data?.detail || 'Failed to remove entry from watchlist.');
    }
  };

  const getEntityIcon = (type) => {
    switch (type) {
      case 'phone':
        return <Phone size={14} style={{ color: 'var(--state-info)' }} />;
      case 'upi':
        return <CreditCard size={14} style={{ color: 'var(--risk-medium)' }} />;
      case 'bank_account':
        return <Building2 size={14} style={{ color: 'var(--risk-medium)' }} />;
      default:
        return <ShieldAlert size={14} style={{ color: 'var(--risk-high)' }} />;
    }
  };

  return (
    <div className="page-container watchlist-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Fraud Watchlist</h1>
          <p className="page-subtitle">
            Confirmed syndicate phone numbers, UPI handles, and bank accounts backed by analyst decisions
          </p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => setShowAddModal(true)}
          >
            <Plus size={15} />
            <span>Register Fraud Target</span>
          </button>
        </div>
      </div>

      {(error || actionError) && (
        <div className="alert alert-danger" role="alert" style={{ marginBottom: 16 }}>
          <span>{error || actionError}</span>
        </div>
      )}

      {/* Type Filter Tabs */}
      <div className="watchlist-filter-tabs" style={{ marginBottom: 16 }}>
        {['all', 'phone', 'upi', 'bank_account'].map((type) => (
          <button
            key={type}
            type="button"
            className={`filter-tab-chip ${typeFilter === type ? 'active' : ''}`}
            onClick={() => setTypeFilter(type)}
          >
            {type === 'all'
              ? 'All Registered Targets'
              : type === 'phone'
              ? 'Phone Numbers'
              : type === 'upi'
              ? 'UPI Handles'
              : 'Bank Accounts'}
          </button>
        ))}
      </div>

      {/* Watchlist Table */}
      <div className="ws-card" style={{ padding: 0 }}>
        {loading && entries.length === 0 ? (
          <div style={{ padding: 20 }}>
            <LoadingSkeleton rows={5} type="table" />
          </div>
        ) : entries.length > 0 ? (
          <div className="ws-table-wrap">
            <table className="ws-table watchlist-table">
              <thead>
                <tr>
                  <th>Entity Type</th>
                  <th>Identifier / Value</th>
                  <th>Confirmed Origin Case</th>
                  <th>Registry Date</th>
                  <th style={{ textAlign: 'right' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {entries.map((entry) => {
                  const ent = entry.entity || entry;
                  const originCaseId = entry.confirmed_by_case_id;
                  const entityId = ent.id || entry.entity_id;
                  const confirming = confirmRemoveId === entityId;

                  return (
                    <tr key={entityId} className="watchlist-row">
                      <td>
                        <div style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
                          {getEntityIcon(ent.type)}
                          <span className="ws-status-pill">
                            {(ent.type || 'entity').toUpperCase()}
                          </span>
                        </div>
                      </td>
                      <td>
                        <span className="code-value ws-mono" style={{ color: 'var(--text-primary)' }}>
                          {ent.value}
                        </span>
                      </td>
                      <td>
                        {originCaseId ? (
                          <button
                            type="button"
                            className="ws-id-link"
                            onClick={() => navigate(`/cases/${originCaseId}`)}
                          >
                            Case #{String(originCaseId).slice(0, 8)}{' '}
                            <ExternalLink size={11} style={{ display: 'inline' }} />
                          </button>
                        ) : (
                          <span style={{ color: 'var(--text-muted)' }}>Direct Analyst Registry</span>
                        )}
                      </td>
                      <td className="ws-mono" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                        {entry.added_at
                          ? new Date(entry.added_at).toLocaleString()
                          : '—'}
                      </td>
                      <td style={{ textAlign: 'right' }}>
                        {confirming ? (
                          <div style={{ display: 'inline-flex', gap: 6 }}>
                            <button
                              type="button"
                              className="btn btn-xs btn-danger"
                              onClick={() => handleRemove(entityId)}
                            >
                              Confirm Remove
                            </button>
                            <button
                              type="button"
                              className="btn btn-xs btn-secondary"
                              onClick={() => setConfirmRemoveId(null)}
                            >
                              Cancel
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            className="btn btn-xs btn-secondary"
                            onClick={() => setConfirmRemoveId(entityId)}
                          >
                            <Trash2 size={12} />
                            <span>Remove</span>
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="ws-empty-state">
            <ShieldAlert size={28} />
            <h3>No fraud targets registered</h3>
            <p>
              Confirm findings on a complaint record or register a verified identifier target manually.
            </p>
          </div>
        )}
      </div>

      {/* Add Entity Modal */}
      {showAddModal && (
        <div className="modal-backdrop" onClick={() => setShowAddModal(false)}>
          <div className="modal-dialog-sm ws-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 440 }}>
            <div className="ws-card-header">
              <h2 className="ws-card-title">Register Fraud Target</h2>
              <button type="button" className="btn btn-xs btn-secondary" onClick={() => setShowAddModal(false)}>
                Close
              </button>
            </div>
            <form onSubmit={handleCreate} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div className="form-group">
                <label htmlFor="wl-type">Entity Type</label>
                <select
                  id="wl-type"
                  value={newType}
                  onChange={(e) => setNewType(e.target.value)}
                  className="ws-filter-select"
                >
                  <option value="phone">Phone Number</option>
                  <option value="upi">UPI Handle</option>
                  <option value="bank_account">Bank Account</option>
                </select>
              </div>
              <div className="form-group">
                <label htmlFor="wl-val">Identifier Value</label>
                <input
                  id="wl-val"
                  type="text"
                  required
                  value={newValue}
                  onChange={(e) => setNewValue(e.target.value)}
                  placeholder="e.g. demo.ring01@okaxis"
                  className="form-input ws-input ws-mono"
                  style={{ paddingLeft: 12 }}
                />
              </div>
              <div className="form-group">
                <label htmlFor="wl-reason">Rationale / Context</label>
                <input
                  id="wl-reason"
                  type="text"
                  value={newReason}
                  onChange={(e) => setNewReason(e.target.value)}
                  placeholder="Confirmed fraud reference"
                  className="form-input ws-input"
                  style={{ paddingLeft: 12 }}
                />
              </div>
              <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end', marginTop: 4 }}>
                <button type="button" className="btn btn-sm btn-secondary" onClick={() => setShowAddModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-sm btn-primary">
                  Save Target
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default WatchlistPage;
