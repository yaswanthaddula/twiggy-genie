import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  User,
  Mail,
  Lock,
  Eye,
  EyeOff,
  ArrowLeft,
  Leaf,
  ShieldCheck,
  Sparkles,
  Loader2,
} from "lucide-react";
import brandMark from "../assets/brand-mark.svg";
import { useApp } from "../context/AppContext";

export default function Register() {
  const { register } = useApp();
  const navigate = useNavigate();
  const location = useLocation();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState(location.state?.email || "");
  const [city, setCity] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [errors, setErrors] = useState({});
  const [apiError, setApiError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const validate = () => {
    const nextErrors = {};
    if (!fullName.trim()) {
      nextErrors.fullName = "Full name is required.";
    }

    if (!email.trim()) {
      nextErrors.email = "Email is required.";
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      nextErrors.email = "Enter a valid email address.";
    }

    if (!password) {
      nextErrors.password = "Password is required.";
    } else if (
      password.length < 8 ||
      !/[A-Za-z]/.test(password) ||
      !/\d/.test(password)
    ) {
      nextErrors.password =
        "Password must be at least 8 characters and include a letter and a number.";
    }

    if (confirmPassword !== password) {
      nextErrors.confirmPassword = "Passwords do not match.";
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
      const result = await register({
        full_name: fullName.trim(),
        email: email.trim(),
        city: city.trim(),
        password,
      });
      navigate("/verify-email", {
        replace: true,
        state: { email: result?.email || email.trim() },
      });
    } catch (err) {
      setApiError(
        err?.message || "Unable to create account. Please try again."
      );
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
            Create your personalized food profile.
          </h2>
          <p style={{ margin: 0, opacity: 0.85, maxWidth: "420px" }}>
            Set your dietary preferences, allergen exclusions, and meal budget
            once &mdash; Twiggy Genie remembers them everywhere.
          </p>

          <div className="auth-brand-features">
            <div className="auth-feature-item">
              <Leaf size={18} color="#21A366" />
              <span>Strict diet enforcement across search and AI ordering</span>
            </div>
            <div className="auth-feature-item">
              <ShieldCheck size={18} color="#FFB84D" />
              <span>Secure JWT sessions and encrypted passwords</span>
            </div>
            <div className="auth-feature-item">
              <Sparkles size={18} color="#21A366" />
              <span>Ready for Genie AI &amp; MCP tool integration</span>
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
            <h1>Create your account</h1>
            <p>Start with your basic details, then customize your diet.</p>
          </div>

          {apiError && (
            <div className="alert-error" role="alert">
              {apiError}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="register-name" className="form-label">
                Full Name
              </label>
              <div className="input-wrapper">
                <User size={16} className="input-icon-left" />
                <input
                  id="register-name"
                  type="text"
                  className="input input-with-icon"
                  placeholder="Aarav Sharma"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  disabled={submitting}
                />
              </div>
              {errors.fullName && (
                <span className="form-error">{errors.fullName}</span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="register-email" className="form-label">
                Email Address
              </label>
              <div className="input-wrapper">
                <Mail size={16} className="input-icon-left" />
                <input
                  id="register-email"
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
              <label htmlFor="register-city" className="form-label">
                City (optional)
              </label>
              <input
                id="register-city"
                type="text"
                className="input"
                placeholder="Chennai"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                disabled={submitting}
              />
            </div>

            <div className="form-group">
              <label htmlFor="register-password" className="form-label">
                Password
              </label>
              <div className="input-wrapper">
                <Lock size={16} className="input-icon-left" />
                <input
                  id="register-password"
                  type={showPassword ? "text" : "password"}
                  className="input input-with-icon input-with-action"
                  placeholder="At least 8 chars, 1 letter, 1 number"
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
              <div
                style={{
                  fontSize: "0.78rem",
                  color: "var(--color-text-muted)",
                  display: "flex",
                  flexWrap: "wrap",
                  gap: "10px",
                  marginTop: "2px",
                }}
              >
                <span style={{ color: password.length >= 8 ? "var(--color-fresh)" : undefined }}>
                  • 8+ characters
                </span>
                <span style={{ color: /[A-Za-z]/.test(password) ? "var(--color-fresh)" : undefined }}>
                  • 1 letter
                </span>
                <span style={{ color: /\d/.test(password) ? "var(--color-fresh)" : undefined }}>
                  • 1 number
                </span>
              </div>
              {errors.password && (
                <span className="form-error">{errors.password}</span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="register-confirm" className="form-label">
                Confirm Password
              </label>
              <div className="input-wrapper">
                <Lock size={16} className="input-icon-left" />
                <input
                  id="register-confirm"
                  type={showPassword ? "text" : "password"}
                  className="input input-with-icon"
                  placeholder="Re-enter password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  disabled={submitting}
                />
              </div>
              {errors.confirmPassword && (
                <span className="form-error">{errors.confirmPassword}</span>
              )}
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
                  <span>Creating account...</span>
                </>
              ) : (
                <span>Create Account</span>
              )}
            </button>
          </form>

          <div className="auth-footer">
            Already have an account? <Link to="/login">Sign in</Link>
          </div>
        </div>
      </div>
    </div>
  );
}
