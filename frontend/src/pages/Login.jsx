import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Mail,
  Lock,
  Eye,
  EyeOff,
  ArrowLeft,
  ShieldCheck,
  Sparkles,
  Leaf,
  Loader2,
} from "lucide-react";
import brandMark from "../assets/brand-mark.svg";
import { useApp } from "../context/AppContext";

export default function Login() {
  const { login } = useApp();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = location.state?.from?.pathname || "/discover";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [errors, setErrors] = useState({});
  const [apiError, setApiError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const validate = () => {
    const nextErrors = {};
    if (!email.trim()) {
      nextErrors.email = "Email is required.";
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      nextErrors.email = "Enter a valid email address.";
    }

    if (!password) {
      nextErrors.password = "Password is required.";
    }

    setErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setApiError("");
    if (!validate()) return;

    setSubmitting(true);
    try {
      await login({ email: email.trim(), password });
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setApiError(err?.message || "Unable to sign in. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-split">
      <div className="auth-brand-panel">
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
            <img
              src={brandMark}
              alt="Twiggy Genie"
              style={{ width: "44px", height: "44px" }}
            />
            <div>
              <div style={{ fontSize: "1.3rem", fontWeight: 700 }}>
                Twiggy Genie
              </div>
              <div style={{ fontSize: "0.85rem", opacity: 0.8 }}>
                Your food. Your preferences. Your AI.
              </div>
            </div>
          </div>

          <h2
            style={{
              margin: "36px 0 12px",
              fontSize: "2rem",
              lineHeight: 1.2,
              letterSpacing: "-0.02em",
            }}
          >
            Food ordering that respects your preferences.
          </h2>
          <p style={{ margin: 0, opacity: 0.85, maxWidth: "420px" }}>
            Sign in to manage your dietary rules, allergen exclusions, default
            budget, and delivery details.
          </p>

          <div className="auth-brand-features">
            <div className="auth-feature-item">
              <Leaf size={18} color="#21A366" />
              <span>Vegetarian, Jain, Eggetarian &amp; Non-veg profiles</span>
            </div>
            <div className="auth-feature-item">
              <ShieldCheck size={18} color="#FFB84D" />
              <span>Structured allergen exclusions &amp; budget guardrails</span>
            </div>
            <div className="auth-feature-item">
              <Sparkles size={18} color="#21A366" />
              <span>Built for Genie AI &amp; MCP-compatible assistants</span>
            </div>
          </div>
        </div>

        <div style={{ fontSize: "0.82rem", opacity: 0.72 }}>
          Twiggy Genie &middot; Dietary-Safe AI Food Ordering
        </div>
      </div>

      <div className="auth-form-panel">
        <div className="auth-card">
          <div className="auth-header">
            <h1>Sign in to your account</h1>
            <p>Enter your credentials to access your Twiggy Genie profile.</p>
          </div>

          {location.state?.verifiedEmail && (
            <div className="alert-success" role="status">
              Email verified for <strong>{location.state.verifiedEmail}</strong>.
              You can now sign in.
            </div>
          )}

          {apiError && (
            <div className="alert-error" role="alert">
              <div>{apiError}</div>
              {apiError.toLowerCase().includes("not verified") && email.trim() && (
                <div style={{ marginTop: "6px" }}>
                  <Link
                    to="/verify-email"
                    state={{ email: email.trim() }}
                    style={{ fontWeight: 600, textDecoration: "underline" }}
                  >
                    Verify your email now
                  </Link>
                </div>
              )}
              {apiError.toLowerCase().includes("sign up") && (
                <div style={{ marginTop: "6px" }}>
                  <Link
                    to="/register"
                    state={{ email: email.trim() }}
                    style={{ fontWeight: 600, textDecoration: "underline" }}
                  >
                    Create an account now
                  </Link>
                </div>
              )}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="login-email" className="form-label">
                Email Address
              </label>
              <div className="input-wrapper">
                <Mail size={16} className="input-icon-left" />
                <input
                  id="login-email"
                  type="email"
                  className="input input-with-icon"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={submitting}
                />
              </div>
              {errors.email && (
                <span className="form-error">{errors.email}</span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="login-password" className="form-label">
                Password
              </label>
              <div className="input-wrapper">
                <Lock size={16} className="input-icon-left" />
                <input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  className="input input-with-icon input-with-action"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={submitting}
                />
                <button
                  type="button"
                  className="input-action-right"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
              {errors.password && (
                <span className="form-error">{errors.password}</span>
              )}
            </div>

            <div style={{ textAlign: "right", marginBottom: "12px" }}>
              <Link
                to="/forgot-password"
                style={{
                  fontSize: "0.84rem",
                  color: "var(--color-fresh)",
                  fontWeight: 600,
                }}
              >
                Forgot password?
              </Link>
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              style={{ width: "100%", marginTop: "6px" }}
              disabled={submitting}
            >
              {submitting ? (
                <>
                  <Loader2 size={16} />
                  <span>Signing in...</span>
                </>
              ) : (
                <span>Sign In</span>
              )}
            </button>
          </form>

          <div className="auth-footer">
            Don&apos;t have an account? <Link to="/register">Create one</Link>
          </div>
        </div>
      </div>
    </div>
  );
}
