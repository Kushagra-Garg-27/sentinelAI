import React, { useState } from 'react';
import { Shield, Lock, Mail, AlertCircle, ArrowRight, CheckCircle2 } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';

export function LoginPage() {
  const { login } = useAuth();
  const [email, setEmail] = useState('analyst1@sentinel.ai');
  const [password, setPassword] = useState('sentinel123');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await login(email, password);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          err.response?.data?.error?.message ||
          'Authentication failed. Verify credentials.'
      );
    } finally {
      setLoading(false);
    }
  };

  const setCredentials = (userEmail, userPass) => {
    setEmail(userEmail);
    setPassword(userPass);
    setError(null);
  };

  return (
    <div className="login-wrapper">
      <div className="login-backdrop-glow top-left" />
      <div className="login-backdrop-glow bottom-right" />

      <div className="login-card">
        <div className="login-brand-header">
          <div className="login-shield-icon">
            <Shield size={36} />
          </div>
          <h2>SentinelAI Operations</h2>
          <p>Cybercrime Intelligence & Decision-Support System</p>
        </div>

        {error && (
          <div className="login-error-alert">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="login-form">
          <div className="form-group">
            <label htmlFor="email-input">Analyst Identity (Email)</label>
            <div className="input-icon-wrap">
              <Mail size={18} className="input-icon" />
              <input
                id="email-input"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="analyst@sentinel.ai"
                className="form-input"
              />
            </div>
          </div>

          <div className="form-group">
            <label htmlFor="password-input">Passcode</label>
            <div className="input-icon-wrap">
              <Lock size={18} className="input-icon" />
              <input
                id="password-input"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                className="form-input"
              />
            </div>
          </div>

          <button
            type="submit"
            className="btn btn-primary btn-block btn-lg"
            disabled={loading}
          >
            {loading ? (
              <span>Authenticating Credentials...</span>
            ) : (
              <>
                <span>Enter Sentinel Operations</span>
                <ArrowRight size={18} />
              </>
            )}
          </button>
        </form>

        <div className="login-quick-roles">
          <span className="quick-roles-title">Demo Access Credentials:</span>
          <div className="quick-role-buttons">
            <button
              type="button"
              className="btn-role-chip active"
              onClick={() => setCredentials('analyst1@sentinel.ai', 'sentinel123')}
            >
              <CheckCircle2 size={14} />
              <span>Analyst Account (analyst1@sentinel.ai)</span>
            </button>
          </div>
        </div>

        <div className="login-disclaimer">
          <span>
            Protected Law Enforcement & Cybercrime Triage Platform. All actions are logged and auditable under human-in-the-loop oversight.
          </span>
        </div>
      </div>
    </div>
  );
}

export default LoginPage;
