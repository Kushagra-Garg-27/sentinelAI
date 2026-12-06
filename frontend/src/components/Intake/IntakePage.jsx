import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  UploadCloud,
  FileText,
  Mic,
  Image,
  AlertCircle,
  X,
  CheckCircle2,
} from 'lucide-react';
import { submitCase } from '../../api/client';

const ALLOWED_AUDIO_EXTS = ['.mp3', '.wav', '.m4a', '.ogg', '.flac'];
const ALLOWED_IMAGE_EXTS = ['.png', '.jpg', '.jpeg', '.webp'];
const MAX_AUDIO_BYTES = 25 * 1024 * 1024;
const MAX_IMAGE_BYTES = 15 * 1024 * 1024;

function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function getFileExt(name) {
  const idx = (name || '').lastIndexOf('.');
  return idx >= 0 ? name.slice(idx).toLowerCase() : '';
}

export function IntakePage() {
  const navigate = useNavigate();

  // Section A — Complaint Details
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [incidentDate, setIncidentDate] = useState('');
  const [phoneIdentifier, setPhoneIdentifier] = useState('');
  const [upiIdentifier, setUpiIdentifier] = useState('');
  const [bankAccount, setBankAccount] = useState('');
  const [utrReference, setUtrReference] = useState('');
  const [amountInr, setAmountInr] = useState('');
  const [additionalDetails, setAdditionalDetails] = useState('');

  // Section B — Supporting Evidence
  const [audioFile, setAudioFile] = useState(null);
  const [screenshotFile, setScreenshotFile] = useState(null);
  const [fileValidationError, setFileValidationError] = useState(null);

  // Submission state
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [createdCase, setCreatedCase] = useState(null);

  const handleAudioChange = (e) => {
    setFileValidationError(null);
    const file = e.target.files?.[0];
    if (!file) return;
    const ext = getFileExt(file.name);
    if (!ALLOWED_AUDIO_EXTS.includes(ext)) {
      setFileValidationError(
        `Unsupported audio format "${ext || 'unknown'}". Allowed formats: ${ALLOWED_AUDIO_EXTS.join(', ')}.`
      );
      e.target.value = '';
      return;
    }
    if (file.size > MAX_AUDIO_BYTES) {
      setFileValidationError('Audio file exceeds 25 MB limit.');
      e.target.value = '';
      return;
    }
    setAudioFile(file);
  };

  const handleImageChange = (e) => {
    setFileValidationError(null);
    const file = e.target.files?.[0];
    if (!file) return;
    const ext = getFileExt(file.name);
    if (!ALLOWED_IMAGE_EXTS.includes(ext)) {
      setFileValidationError(
        `Unsupported image format "${ext || 'unknown'}". Allowed formats: ${ALLOWED_IMAGE_EXTS.join(', ')}.`
      );
      e.target.value = '';
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      setFileValidationError('Document/image file exceeds 15 MB limit.');
      e.target.value = '';
      return;
    }
    setScreenshotFile(file);
  };

  const handleFillSyntheticSample = () => {
    setTitle('Synthetic Impersonation & Verification Escrow Demand');
    setDescription(
      'Victim received a synthetic call impersonating an enforcement officer alleging a seized courier parcel and demanding immediate verification deposit to avoid digital custody.'
    );
    setIncidentDate('2026-12-05');
    setPhoneIdentifier('9810011223');
    setUpiIdentifier('demo.ring01@okaxis');
    setAmountInr('150000');
    setAdditionalDetails('Synthetic academic test fixture');
  };

  const buildTransactionPayload = () => {
    const obj = {};
    if (amountInr.trim()) {
      const parsed = Number(amountInr.trim());
      if (!Number.isNaN(parsed) && parsed >= 0) {
        obj.amount = parsed;
      }
    }
    if (upiIdentifier.trim()) obj.upi_id = upiIdentifier.trim();
    if (phoneIdentifier.trim()) obj.phone = phoneIdentifier.trim();
    if (bankAccount.trim()) obj.bank_account = bankAccount.trim();
    if (utrReference.trim()) obj.primary_utr = utrReference.trim();
    if (incidentDate.trim()) obj.incident_date = incidentDate.trim();
    if (additionalDetails.trim()) obj.notes = additionalDetails.trim();
    return Object.keys(obj).length > 0 ? JSON.stringify(obj) : null;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    if (
      !description.trim() &&
      !title.trim() &&
      !phoneIdentifier.trim() &&
      !upiIdentifier.trim() &&
      !bankAccount.trim() &&
      !audioFile &&
      !screenshotFile
    ) {
      setError(
        'Enter an incident description, identifier, or attach at least one evidence file before submitting.'
      );
      return;
    }

    if (amountInr.trim() && Number.isNaN(Number(amountInr.trim()))) {
      setError('Amount (INR) must be a valid number.');
      return;
    }

    setLoading(true);
    try {
      const formData = new FormData();
      const combinedText = [title.trim(), description.trim()]
        .filter(Boolean)
        .join('\n\n');
      if (combinedText) {
        formData.append('complaint_text', combinedText);
      }

      const txJson = buildTransactionPayload();
      if (txJson) {
        formData.append('transaction_data', txJson);
      }

      if (audioFile) {
        formData.append('audio_file', audioFile);
      }
      if (screenshotFile) {
        formData.append('screenshot_file', screenshotFile);
      }

      const resp = await submitCase(formData);
      const ingested = resp.data;
      setCreatedCase(ingested);

      // Redirect to created Case Detail page so analyst sees before-analysis state & can start analysis
      navigate(`/cases/${ingested.id}`);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          err.response?.data?.error?.message ||
          'Failed to create complaint. Review entered details and retry.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-container intake-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">New Complaint</h1>
          <p className="page-subtitle">
            Register a synthetic cybercrime incident and attach supporting evidence
          </p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleFillSyntheticSample}
            disabled={loading}
          >
            Load Synthetic Example
          </button>
        </div>
      </div>

      {createdCase && (
        <div className="intake-success-banner" style={{ marginBottom: 20 }}>
          <div className="banner-left">
            <CheckCircle2 size={20} style={{ color: 'var(--risk-low)' }} />
            <div>
              <h4>Complaint #{createdCase.id.slice(0, 8)} created</h4>
              <p>Persisted to PostgreSQL. Opening case investigation view...</p>
            </div>
          </div>
        </div>
      )}

      {(error || fileValidationError) && (
        <div className="alert alert-danger" role="alert" style={{ marginBottom: 20 }}>
          <AlertCircle size={16} />
          <span>{error || fileValidationError}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="ws-intake-form" noValidate>
        <div className="ws-case-layout">
          {/* Section A — Complaint Details */}
          <div className="ws-card">
            <div className="ws-card-header">
              <h2 className="ws-card-title">
                <FileText size={16} />
                <span>Section A — Complaint Details</span>
              </h2>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div className="form-group">
                <label htmlFor="complaint-title">Complaint Title</label>
                <input
                  id="complaint-title"
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Short incident summary (optional)"
                  className="form-input ws-input"
                  style={{ paddingLeft: 12 }}
                />
              </div>

              <div className="form-group">
                <label htmlFor="incident-description">Incident Description</label>
                <textarea
                  id="incident-description"
                  rows={5}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Describe the call or message sequence, claimed authority, demands, or financial transfer request..."
                  className="form-textarea"
                  style={{
                    background: 'var(--bg-input)',
                    border: '1px solid var(--border-default)',
                    borderRadius: 'var(--radius-input)',
                    padding: 12,
                    color: 'var(--text-primary)',
                    fontSize: 14,
                  }}
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14 }}>
                <div className="form-group">
                  <label htmlFor="incident-date">Incident Date</label>
                  <input
                    id="incident-date"
                    type="date"
                    value={incidentDate}
                    onChange={(e) => setIncidentDate(e.target.value)}
                    className="form-input ws-input"
                    style={{ paddingLeft: 12 }}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="disputed-amount">Disputed Amount (INR)</label>
                  <input
                    id="disputed-amount"
                    type="number"
                    min="0"
                    step="1"
                    value={amountInr}
                    onChange={(e) => setAmountInr(e.target.value)}
                    placeholder="e.g. 150000"
                    className="form-input ws-input ws-mono"
                    style={{ paddingLeft: 12 }}
                  />
                </div>
              </div>

              <div style={{ paddingTop: 8, borderTop: '1px solid var(--border-default)' }}>
                <h3 style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 12 }}>
                  Contact or Transaction Identifiers
                </h3>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14 }}>
                  <div className="form-group">
                    <label htmlFor="id-phone">Caller Phone Number</label>
                    <input
                      id="id-phone"
                      type="text"
                      value={phoneIdentifier}
                      onChange={(e) => setPhoneIdentifier(e.target.value)}
                      placeholder="e.g. +91-9810011223"
                      className="form-input ws-input ws-mono"
                      style={{ paddingLeft: 12 }}
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="id-upi">UPI Handle / ID</label>
                    <input
                      id="id-upi"
                      type="text"
                      value={upiIdentifier}
                      onChange={(e) => setUpiIdentifier(e.target.value)}
                      placeholder="e.g. syndicate.mule@okaxis"
                      className="form-input ws-input ws-mono"
                      style={{ paddingLeft: 12 }}
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="id-bank">Bank Account Number</label>
                    <input
                      id="id-bank"
                      type="text"
                      value={bankAccount}
                      onChange={(e) => setBankAccount(e.target.value)}
                      placeholder="e.g. 918237465012"
                      className="form-input ws-input ws-mono"
                      style={{ paddingLeft: 12 }}
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="id-utr">UTR / Transaction Reference</label>
                    <input
                      id="id-utr"
                      type="text"
                      value={utrReference}
                      onChange={(e) => setUtrReference(e.target.value)}
                      placeholder="Optional duplicate-check reference"
                      className="form-input ws-input ws-mono"
                      style={{ paddingLeft: 12 }}
                    />
                  </div>
                </div>
              </div>

              <div className="form-group">
                <label htmlFor="additional-details">Additional Details</label>
                <textarea
                  id="additional-details"
                  rows={2}
                  value={additionalDetails}
                  onChange={(e) => setAdditionalDetails(e.target.value)}
                  placeholder="Optional analyst context or source notes"
                  className="form-textarea"
                  style={{
                    background: 'var(--bg-input)',
                    border: '1px solid var(--border-default)',
                    borderRadius: 'var(--radius-input)',
                    padding: 12,
                    color: 'var(--text-primary)',
                    fontSize: 13,
                  }}
                />
              </div>
            </div>
          </div>

          {/* Section B & C — Supporting Evidence & Submission */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
            <div className="ws-card">
              <div className="ws-card-header">
                <h2 className="ws-card-title">
                  <UploadCloud size={16} />
                  <span>Section B — Supporting Evidence</span>
                </h2>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                {/* Audio Upload */}
                <div>
                  <label
                    htmlFor="audio-input"
                    style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }}
                  >
                    <Mic size={14} />
                    <span>Audio Recording</span>
                  </label>
                  {audioFile ? (
                    <div className="ws-stage-row" style={{ padding: '10px 12px' }}>
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {audioFile.name}
                        </div>
                        <div className="ws-mono" style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                          {audioFile.type || 'audio'} · {formatBytes(audioFile.size)}
                        </div>
                      </div>
                      <button
                        type="button"
                        className="btn btn-xs btn-secondary"
                        onClick={() => setAudioFile(null)}
                        aria-label="Remove audio file"
                      >
                        <X size={13} />
                        <span>Remove</span>
                      </button>
                    </div>
                  ) : (
                    <div className="file-drop-zone">
                      <input
                        type="file"
                        accept=".mp3,.wav,.m4a,.ogg,.flac"
                        onChange={handleAudioChange}
                        id="audio-input"
                        className="hidden-file-input"
                      />
                      <label htmlFor="audio-input" className="file-drop-label">
                        <UploadCloud size={22} />
                        <span>Select audio file</span>
                        <span className="file-format-hint">WAV, MP3, M4A, OGG, FLAC (Max 25 MB)</span>
                      </label>
                    </div>
                  )}
                </div>

                {/* Document / Screenshot Upload */}
                <div>
                  <label
                    htmlFor="screenshot-input"
                    style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }}
                  >
                    <Image size={14} />
                    <span>Document or Screenshot</span>
                  </label>
                  {screenshotFile ? (
                    <div className="ws-stage-row" style={{ padding: '10px 12px' }}>
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {screenshotFile.name}
                        </div>
                        <div className="ws-mono" style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                          {screenshotFile.type || 'image'} · {formatBytes(screenshotFile.size)}
                        </div>
                      </div>
                      <button
                        type="button"
                        className="btn btn-xs btn-secondary"
                        onClick={() => setScreenshotFile(null)}
                        aria-label="Remove screenshot file"
                      >
                        <X size={13} />
                        <span>Remove</span>
                      </button>
                    </div>
                  ) : (
                    <div className="file-drop-zone">
                      <input
                        type="file"
                        accept=".png,.jpg,.jpeg,.webp"
                        onChange={handleImageChange}
                        id="screenshot-input"
                        className="hidden-file-input"
                      />
                      <label htmlFor="screenshot-input" className="file-drop-label">
                        <UploadCloud size={22} />
                        <span>Select image or document screenshot</span>
                        <span className="file-format-hint">PNG, JPG, WEBP (Max 15 MB)</span>
                      </label>
                    </div>
                  )}
                </div>

                <p style={{ fontSize: 12, color: 'var(--text-muted)', lineHeight: 1.45 }}>
                  Uploaded files are stored on registration. Speech transcription and entity correlation occur only when AI analysis is started on the case record.
                </p>
              </div>
            </div>

            {/* Section C — Submission */}
            <div className="ws-card">
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <button
                  type="submit"
                  className="btn btn-primary btn-block ws-btn-lg"
                  disabled={loading}
                >
                  {loading ? 'Creating Complaint...' : 'Create Complaint'}
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-block"
                  onClick={() => navigate('/queue')}
                  disabled={loading}
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        </div>
      </form>
    </div>
  );
}

export default IntakePage;
