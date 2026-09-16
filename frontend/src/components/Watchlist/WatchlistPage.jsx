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

  useEffect(() => {
    fetchWatchlist(typeFilter === 'all' ? null : typeFilter);
  }, [fetchWatchlist, typeFilter]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setActionError(null);
    if (!newValue.trim()) return;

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
      setActionError(err.response?.data?.detail || 'Failed to add entity to watchlist');
    }
  };

  const handleRemove = async (entityId) => {
    if (window.confirm('Are you sure you want to remove this entity from the active fraud watchlist?')) {
      try {
        await removeEntry(entityId);
      } catch (err) {
        alert(err.response?.data?.detail || 'Failed to remove entry');
      }
    }
  };

  const getEntityIcon = (type) => {
    switch (type) {
      case 'phone':
        return <Phone size={14} className="text-emerald" />;
      case 'upi':
        return <CreditCard size={14} className="text-amber" />;
      case 'bank_account':
        return <Building2 size={14} className="text-purple" />;
      default:
        return <ShieldAlert size={14} className="text-danger" />;
    }
  };

  return (
    <div className="page-container watchlist-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Confirmed Fraud Registry (Watchlist)</h1>
          <p className="page-subtitle">
            Cross-cutting registry of verified syndicates, mule accounts, and extortion numbers backed by analyst confirmation
          </p>
        </div>
        <div className="header-actions">
          <button
            className="btn btn-primary"
            onClick={() => setShowAddModal(true)}
          >
            <Plus size={16} />
            <span>Register Fraud Target</span>
          </button>
        </div>
      </div>

      {(error || actionError) && (
        <div className="alert alert-danger">
          <span>{error || actionError}</span>
        </div>
      )}

      {/* Type Filter Tabs */}
      <div className="watchlist-filter-tabs">
        {['all', 'phone', 'upi', 'bank_account'].map((type) => (
          <button
            key={type}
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
      <div className="watchlist-table-card">
        {loading && entries.length === 0 ? (
          <LoadingSkeleton rows={5} type="table" />
        ) : entries.length > 0 ? (
          <div className="table-responsive">
            <table className="watchlist-table">
              <thead>
                <tr>
                  <th>Entity Type</th>
                  <th>Identifier / Value</th>
                  <th>Confirmed Origin Incident</th>
                  <th>Registry Date</th>
                  <th className="th-actions">Action</th>
                </tr>
              </thead>
              <tbody>
                {entries.map((entry) => {
                  const ent = entry.entity || entry;
                  const originCaseId = entry.confirmed_by_case_id;
                  const entityId = ent.id || entry.entity_id;

                  return (
                    <tr key={entityId} className="watchlist-row">
                      <td className="cell-type">
                        <div className="type-badge-wrap">
                          {getEntityIcon(ent.type)}
                          <span>{(ent.type || 'entity').toUpperCase()}</span>
                        </div>
                      </td>
                      <td className="cell-val">
                        <span className="code-value">{ent.value}</span>
                      </td>
                      <td className="cell-origin">
                        {originCaseId ? (
                          <button
                            className="btn-link"
                            onClick={() => navigate(`/queue?caseId=${originCaseId}`)}
                            title="Inspect origin case"
                          >
                            <span>Case #{String(originCaseId).slice(0, 8)}</span>
                            <ExternalLink size={12} />
                          </button>
                        ) : (
                          <span className="text-muted">Direct Registry / Analyst</span>
                        )}
                      </td>
                      <td className="cell-date">
                        {entry.added_at
                          ? new Date(entry.added_at).toLocaleString()
                          : '—'}
                      </td>
                      <td className="cell-actions">
                        <button
                          className="btn btn-xs btn-danger-ghost"
                          onClick={() => handleRemove(entityId)}
                          title="Remove from watchlist"
                        >
                          <Trash2 size={13} />
                          <span>Remove</span>
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="queue-empty-box">
            <ShieldAlert size={36} />
            <h3>No fraud targets registered</h3>
            <p>
              Confirm incidents from the triage queue or click &apos;Register Fraud Target&apos; to seed watchlists.
            </p>
          </div>
        )}
      </div>

      {/* Add Entity Modal */}
      {showAddModal && (
        <div className="modal-backdrop" onClick={() => setShowAddModal(false)}>
          <div className="modal-dialog-sm" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 className="modal-title">Register Known Fraud Target</h3>
              <button
                className="btn-modal-close"
                onClick={() => setShowAddModal(false)}
              >
                ×
              </button>
            </div>

            <form onSubmit={handleCreate} className="modal-form">
              <div className="form-group">
                <label>Entity Category</label>
                <select
                  value={newType}
                  onChange={(e) => setNewType(e.target.value)}
                  className="form-select"
                >
                  <option value="phone">Phone Number</option>
                  <option value="upi">UPI Virtual Payment Address</option>
                  <option value="bank_account">Bank Account Number</option>
                </select>
              </div>

              <div className="form-group">
                <label>Identifier Value</label>
                <input
                  type="text"
                  required
                  placeholder={
                    newType === 'phone'
                      ? '+91 9876543210'
                      : newType === 'upi'
                      ? 'suspect@okhdfcbank'
                      : '918273645012'
                  }
                  value={newValue}
                  onChange={(e) => setNewValue(e.target.value)}
                  className="form-input"
                />
              </div>

              <div className="form-group">
                <label>Reason / Intelligence Citation</label>
                <input
                  type="text"
                  placeholder="e.g. Reported Digital Arrest Syndicate Mule"
                  value={newReason}
                  onChange={(e) => setNewReason(e.target.value)}
                  className="form-input"
                />
              </div>

              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-outline"
                  onClick={() => setShowAddModal(false)}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Confirm Registration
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
