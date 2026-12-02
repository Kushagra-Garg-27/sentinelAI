import React, { useState, useRef, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  UploadCloud,
  FileText,
  CreditCard,
  Mic,
  Image,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
  Clock,
} from 'lucide-react';
import { submitCase, analyzeCase, getCase } from '../../api/client';

const POLL_INTERVAL_MS = 3000;
const POLL_MAX_MS = 15 * 60 * 1000;

const SAMPLE_TRANSACTION = {
  amount: 250000,
  upi_id: 'suspect.payment@okhdfcbank',
  bank_account: '918237465012',
  ifsc_code: 'HDFC0001234',
  recipient_name: 'Cyber Taskforce Verification Escrow',
};

export function IntakePage() {
  const navigate = useNavigate();
  const [complaintText, setComplaintText] = useState('');
  const [transactionJson, setTransactionJson] = useState('');
  const [audioFile, setAudioFile] = useState(null);
  const [screenshotFile, setScreenshotFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [createdCase, setCreatedCase] = useState(null);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [pollNotice, setPollNotice] = useState(null);

  const pollTimeoutRef = useRef(null);
  const elapsedIntervalRef = useRef(null);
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
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      clearPollTimers();
    };
  }, [clearPollTimers]);

  const startBackgroundPolling = useCallback(
    (caseId) => {
      clearPollTimers();
      setPollNotice(null);
      setElapsedSeconds(0);
      const startedAt = Date.now();

      elapsedIntervalRef.current = setInterval(() => {
        if (!mountedRef.current) return;
        setElapsedSeconds(Math.floor((Date.now() - startedAt) / 1000));
      }, 1000);

      const pollOnce = async () => {
        if (!mountedRef.current) return;
        if (Date.now() - startedAt >= POLL_MAX_MS) {
          clearPollTimers();
          setCreatedCase((prev) =>
            prev?.id === caseId ? { ...prev, status: 'submitted' } : prev
          );
          setPollNotice('Still processing — check the queue');
          return;
        }
        try {
          const pollResp = await getCase(caseId);
          if (!mountedRef.current) return;
          const latest = pollResp.data;
          setCreatedCase(latest);
          if (latest.status !== 'processing') {
            clearPollTimers();
            return;
          }
        } catch {
          // Continue polling until deadline
        }
        if (mountedRef.current) {
          pollTimeoutRef.current = setTimeout(pollOnce, POLL_INTERVAL_MS);
        }
      };

      pollTimeoutRef.current = setTimeout(pollOnce, POLL_INTERVAL_MS);
    },
    [clearPollTimers]
  );

  const handleInsertSampleTx = () => {
    setTransactionJson(JSON.stringify(SAMPLE_TRANSACTION, null, 2));
  };

  const handleInsertSampleComplaint = () => {
    setComplaintText(
      'Victim received an urgent video call from an individual wearing Mumbai Police uniform claiming to be ACP Crime Branch. The caller claimed an illegal parcel containing narcotics and forged passports had been seized in Mumbai under victim\'s Aadhaar card. Threatening immediate digital arrest, caller coerced victim to transfer funds to a "Supreme Court Verification Escrow" account to clear victim\'s name.'
    );
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    // Validate at least one evidence item
    if (!complaintText.trim() && !transactionJson.trim() && !audioFile && !screenshotFile) {
      setError('Please provide at least one evidence source (complaint text, transaction data, audio recording, or screenshot).');
      return;
    }

    // Validate JSON if present
    if (transactionJson.trim()) {
      try {
        JSON.parse(transactionJson);
      } catch {
        setError('Transaction data must be valid JSON format.');
        return;
      }
    }

    setLoading(true);
    try {
      const formData = new FormData();
      if (complaintText.trim()) {
        formData.append('complaint_text', complaintText.trim());
      }
      if (transactionJson.trim()) {
        formData.append('transaction_data', transactionJson.trim());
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
      // Reset form
      setComplaintText('');
      setTransactionJson('');
      setAudioFile(null);
      setScreenshotFile(null);

      // Trigger non-blocking background analysis and poll GET /cases/{id}
      try {
        const bgResp = await analyzeCase(ingested.id, { background: true });
        if (mountedRef.current) {
          setCreatedCase((prev) => ({
            ...(prev || ingested),
            status: bgResp.data?.status || 'processing',
          }));
          startBackgroundPolling(ingested.id);
        }
      } catch (analyzeErr) {
        if (analyzeErr?.response?.status === 409 && mountedRef.current) {
          setCreatedCase((prev) => ({ ...(prev || ingested), status: 'processing' }));
          startBackgroundPolling(ingested.id);
        }
      }
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          err.response?.data?.error?.message ||
          'Failed to submit evidence file.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-container intake-page">
      <div className="page-header">
        <div>
          <h1 className="page-title">Evidence Ingestion & Normalization</h1>
          <p className="page-subtitle">
            Ingest multi-modal cybercrime reports across verbal transcripts, OCR screenshots, and payment telemetry
          </p>
        </div>
      </div>

      {createdCase && (
        <div className="intake-success-banner">
          <div className="banner-left">
            <CheckCircle2 size={24} className="text-emerald" />
            <div>
              {createdCase.status === 'processing' ? (
                <>
                  <h4>
                    <span data-testid="processing-indicator" className="processing-row-badge">
                      <Clock size={14} style={{ display: 'inline', marginRight: 4 }} />
                      Analyzing in background... {elapsedSeconds}s
                    </span>
                  </h4>
                  <p>
                    Case #{createdCase.id.slice(0, 8)} ingested. Executing multi-agent pipeline asynchronously.
                  </p>
                </>
              ) : createdCase.duplicate ? (
                <>
                  <h4>Merged into existing case #{createdCase.id.slice(0, 8)}</h4>
                  <p>
                    Duplicate evidence detected ({createdCase.merged_fields?.length ? `merged: ${createdCase.merged_fields.join(", ")}` : "no new fields to merge"}).
                  </p>
                </>
              ) : (
                <>
                  <h4>Evidence Ingested Successfully!</h4>
                  <p>
                    {pollNotice
                      ? pollNotice
                      : createdCase.priority_tier
                      ? `Case #${createdCase.id.slice(0, 8)} analyzed: ${createdCase.priority_tier} (${createdCase.risk_score}/100).`
                      : `Case registered under identity #${createdCase.id.slice(0, 8)}. Ready for multi-agent triage.`}
                  </p>
                </>
              )}
            </div>
          </div>
          <div className="banner-actions">
            <button
              className="btn btn-primary"
              onClick={() => navigate(`/queue?caseId=${createdCase.id}`)}
            >
              <span>Inspect & Analyze Case</span>
              <ArrowRight size={15} />
            </button>
            <button
              className="btn btn-outline"
              onClick={() => setCreatedCase(null)}
            >
              Submit Another
            </button>
          </div>
        </div>
      )}

      {error && (
        <div className="alert alert-danger">
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="intake-form-grid">
        {/* Left Column: Text & Transaction */}
        <div className="intake-col">
          {/* Complaint Text */}
          <div className="intake-card">
            <div className="card-header-row">
              <div className="card-header-left">
                <FileText size={18} />
                <h3>Complaint Statement / Narrative</h3>
              </div>
              <button
                type="button"
                className="btn btn-xs btn-ghost"
                onClick={handleInsertSampleComplaint}
              >
                Sample Complaint
              </button>
            </div>
            <textarea
              className="form-textarea"
              rows={6}
              value={complaintText}
              onChange={(e) => setComplaintText(e.target.value)}
              placeholder="Describe the incident narrative, scammer demands, impersonated agency, coercive tactics, or threats communicated..."
            />
          </div>

          {/* Transaction JSON */}
          <div className="intake-card">
            <div className="card-header-row">
              <div className="card-header-left">
                <CreditCard size={18} />
                <h3>Financial Transaction Telemetry (JSON)</h3>
              </div>
              <button
                type="button"
                className="btn btn-xs btn-ghost"
                onClick={handleInsertSampleTx}
              >
                Sample Transaction
              </button>
            </div>
            <textarea
              className="form-textarea code-font"
              rows={6}
              value={transactionJson}
              onChange={(e) => setTransactionJson(e.target.value)}
              placeholder='{\n  "amount": 150000,\n  "upi_id": "scammer@okhdfcbank",\n  "bank_account": "1234567890"\n}'
            />
          </div>
        </div>

        {/* Right Column: Audio & Screenshot Files */}
        <div className="intake-col">
          {/* Audio Upload */}
          <div className="intake-card">
            <div className="card-header-left">
              <Mic size={18} />
              <h3>Verbal Audio Evidence</h3>
            </div>
            <p className="card-desc">
              Upload call recording (.mp3, .wav, .m4a, .ogg) for automatic Whisper ASR transcription & linguistic threat extraction.
            </p>

            <div className="file-drop-zone">
              <input
                type="file"
                accept=".mp3,.wav,.m4a,.ogg,.flac"
                onChange={(e) => setAudioFile(e.target.files[0] || null)}
                id="audio-input"
                className="hidden-file-input"
              />
              <label htmlFor="audio-input" className="file-drop-label">
                <UploadCloud size={28} />
                {audioFile ? (
                  <span className="file-selected-name">{audioFile.name}</span>
                ) : (
                  <span>Click to select audio recording file</span>
                )}
                <span className="file-format-hint">WAV, MP3, M4A, OGG (Max 25MB)</span>
              </label>
            </div>
          </div>

          {/* Screenshot Upload */}
          <div className="intake-card">
            <div className="card-header-left">
              <Image size={18} />
              <h3>Visual Screenshot Evidence</h3>
            </div>
            <p className="card-desc">
              Upload chat screenshot, fake arrest notice, or payment receipt (.png, .jpg, .webp) for automatic Tesseract OCR text extraction.
            </p>

            <div className="file-drop-zone">
              <input
                type="file"
                accept=".png,.jpg,.jpeg,.webp"
                onChange={(e) => setScreenshotFile(e.target.files[0] || null)}
                id="screenshot-input"
                className="hidden-file-input"
              />
              <label htmlFor="screenshot-input" className="file-drop-label">
                <UploadCloud size={28} />
                {screenshotFile ? (
                  <span className="file-selected-name">{screenshotFile.name}</span>
                ) : (
                  <span>Click to select image screenshot file</span>
                )}
                <span className="file-format-hint">PNG, JPG, WEBP (Max 15MB)</span>
              </label>
            </div>
          </div>

          {/* Submit Action */}
          <div className="intake-submit-card">
            <button
              type="submit"
              className="btn btn-primary btn-block btn-lg"
              disabled={loading}
            >
              <UploadCloud size={18} />
              <span>{loading ? 'Ingesting Evidence & Running OCR...' : 'Register & Normalize Evidence'}</span>
            </button>
            <p className="submit-note">
              Submitted case records are stored in PostgreSQL with normalized schemas and made available immediately for LangGraph intelligence analysis.
            </p>
          </div>
        </div>
      </form>
    </div>
  );
}

export default IntakePage;
