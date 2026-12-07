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
              <p className="ws-login-subtitle">INTELLIGENCE, CONNECTED.</p>
            </div>
          </div>

          <p className="ws-login-description">
            A unified workspace for evidence processing, fraud intelligence and connected investigations.
          </p>

          {/* Minimal charcoal + warm off-white network schematic SVG */}
          <div className="ws-login-schematic" aria-hidden="true">
            <svg viewBox="0 0 380 144" className="ws-schematic-svg" fill="none">
              <rect x="0.5" y="0.5" width="379" height="143" rx="14" fill="#17171B" stroke="#2A2A2F" />
              <line x1="72" y1="72" x2="162" y2="44" stroke="#505057" strokeWidth="1.4" />
              <line x1="72" y1="72" x2="162" y2="100" stroke="#505057" strokeWidth="1.4" />
              <line x1="162" y1="44" x2="252" y2="72" stroke="#505057" strokeWidth="1.4" />
              <line x1="162" y1="100" x2="252" y2="72" stroke="#505057" strokeWidth="1.4" />
              <line x1="252" y1="72" x2="314" y2="72" stroke="#F0EFEA" strokeWidth="1.4" strokeDasharray="4 3" />

              <circle cx="72" cy="72" r="15" fill="#202025" stroke="#F0EFEA" strokeWidth="1.4" />
              <text x="72" y="76" textAnchor="middle" fill="#F5F4F0" fontSize="10" fontFamily="monospace">C-01</text>

              <circle cx="162" cy="44" r="12" fill="#382C1C" stroke="#F6C56B" strokeWidth="1.3" />
              <text x="162" y="47" textAnchor="middle" fill="#F6C56B" fontSize="9" fontFamily="monospace">UPI</text>

              <circle cx="162" cy="100" r="12" fill="#1D303C" stroke="#8FC9ED" strokeWidth="1.3" />
              <text x="162" y="103" textAnchor="middle" fill="#8FC9ED" fontSize="9" fontFamily="monospace">TEL</text>

              <circle cx="252" cy="72" r="15" fill="#202025" stroke="#F0EFEA" strokeWidth="1.4" />
              <text x="252" y="76" textAnchor="middle" fill="#F5F4F0" fontSize="10" fontFamily="monospace">C-02</text>

              <rect x="298" y="58" width="58" height="28" rx="8" fill="#1B3328" stroke="#7ED9A0" strokeWidth="1.2" />
              <text x="327" y="75" textAnchor="middle" fill="#7ED9A0" fontSize="9" fontWeight="600">REVIEW</text>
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
            <h2>Access your workspace</h2>
            <p>Sign in to continue your investigation.</p>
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
