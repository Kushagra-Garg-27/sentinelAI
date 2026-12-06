import React, { useState } from 'react';
import { Shield, Lock, Mail, AlertCircle, ArrowRight } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';

export function LoginPage() {
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    if (!email.trim() || !password) {
      setError('Enter both your analyst email address and password.');
      return;
    }

    setLoading(true);
    try {
      await login(email.trim(), password);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          err.response?.data?.error?.message ||
          'Authentication failed. Verify your credentials and try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="ws-login-page">
      <div className="ws-login-container">
        {/* Left Identity Column */}
        <section className="ws-login-identity" aria-label="Platform Overview">
          <div className="ws-login-brand-row">
            <div className="ws-login-mark" aria-hidden="true">
              <Shield size={24} strokeWidth={1.9} />
            </div>
            <div>
              <h1 className="ws-login-product">SentinelAI</h1>
              <p className="ws-login-subtitle">Cybercrime Intelligence Platform</p>
            </div>
          </div>

          <p className="ws-login-description">
            Evidence-led analysis, connected investigations and human-controlled decisions.
          </p>

          {/* Clean geometric shield & entity-link schematic SVG */}
          <div className="ws-login-schematic" aria-hidden="true">
            <svg viewBox="0 0 360 136" className="ws-schematic-svg" fill="none">
              <rect x="0.5" y="0.5" width="359" height="135" rx="9.5" fill="#111C2E" stroke="#25344A" />
              <line x1="68" y1="68" x2="152" y2="42" stroke="#344761" strokeWidth="1.5" />
              <line x1="68" y1="68" x2="152" y2="96" stroke="#344761" strokeWidth="1.5" />
              <line x1="152" y1="42" x2="236" y2="68" stroke="#344761" strokeWidth="1.5" />
              <line x1="152" y1="96" x2="236" y2="68" stroke="#344761" strokeWidth="1.5" />
              <line x1="236" y1="68" x2="304" y2="68" stroke="#3B82F6" strokeWidth="1.5" strokeDasharray="4 3" />

              <circle cx="68" cy="68" r="14" fill="#172B4D" stroke="#3B82F6" strokeWidth="1.5" />
              <text x="68" y="72" textAnchor="middle" fill="#F1F5F9" fontSize="10" fontFamily="monospace">C-01</text>

              <circle cx="152" cy="42" r="11" fill="#3A2B17" stroke="#F59E0B" strokeWidth="1.5" />
              <text x="152" y="45" textAnchor="middle" fill="#F59E0B" fontSize="9" fontFamily="monospace">UPI</text>

              <circle cx="152" cy="96" r="11" fill="#102A3F" stroke="#38BDF8" strokeWidth="1.5" />
              <text x="152" y="99" textAnchor="middle" fill="#38BDF8" fontSize="9" fontFamily="monospace">TEL</text>

              <circle cx="236" cy="68" r="14" fill="#172B4D" stroke="#3B82F6" strokeWidth="1.5" />
              <text x="236" y="72" textAnchor="middle" fill="#F1F5F9" fontSize="10" fontFamily="monospace">C-02</text>

              <rect x="282" y="54" width="52" height="28" rx="6" fill="#153529" stroke="#22C55E" strokeWidth="1.2" />
              <text x="308" y="71" textAnchor="middle" fill="#22C55E" fontSize="9" fontWeight="600">REVIEW</text>
            </svg>
          </div>

          <ul className="ws-login-principles">
            <li>Deterministic 0–100 priority scoring separate from AI extraction</li>
            <li>Cross-case phone, UPI, and bank identifier correlation</li>
            <li>Mandatory analyst confirmation for watchlist updates</li>
          </ul>
        </section>

        {/* Right Sign-In Card */}
        <section className="ws-login-card" aria-label="Analyst Sign In">
          <div className="ws-login-card-header">
            <h2>Sign In</h2>
            <p>Access the analyst investigation workspace</p>
          </div>

          {error && (
            <div className="login-error-alert ws-alert-error" role="alert">
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="login-form" noValidate>
            <div className="form-group">
              <label htmlFor="email-input">Email</label>
              <div className="input-icon-wrap">
                <Mail size={16} className="input-icon" aria-hidden="true" />
                <input
                  id="email-input"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@institution.example"
                  className="form-input ws-input"
                />
              </div>
            </div>

            <div className="form-group">
              <label htmlFor="password-input">Password</label>
              <div className="input-icon-wrap">
                <Lock size={16} className="input-icon" aria-hidden="true" />
                <input
                  id="password-input"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  className="form-input ws-input"
                />
              </div>
            </div>

            <button
              type="submit"
              className="btn btn-primary btn-block ws-btn-lg"
              disabled={loading}
            >
              {loading ? (
                <span>Signing in...</span>
              ) : (
                <>
                  <span>Sign In</span>
                  <ArrowRight size={16} />
                </>
              )}
            </button>
          </form>

          <p className="ws-login-footnote">
            Synthetic academic investigation workstation · Actions are logged under authenticated analyst sessions.
          </p>
        </section>
      </div>
    </div>
  );
}

export default LoginPage;
