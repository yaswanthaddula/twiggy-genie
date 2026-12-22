import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Mail, Loader2, ArrowLeft, ShieldCheck } from "lucide-react";
import brandMark from "../assets/brand-mark.svg";
import { forgotPassword } from "../services/api";

export default function ForgotPassword() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");

    if (!email.trim() || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setErrorMsg("Enter a valid email address.");
      return;
    }

    setSubmitting(true);
    try {
      await forgotPassword({ email: email.trim() });
      navigate("/verify-reset-otp", {
        state: { email: email.trim() },
      });
    } catch (err) {
      setErrorMsg(err?.message || "Unable to send password reset code.");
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

          <h2 style={{ margin: "36px 0 12px", fontSize: "2rem", lineHeight: 1.2 }}>
            Reset your password securely.
          </h2>
          <p style={{ margin: 0, opacity: 0.85, maxWidth: "420px" }}>
            Enter your registered email address and we will send a six-digit
            one-time code to reset your password.
          </p>

          <div className="auth-brand-features">
            <div className="auth-feature-item">
              <ShieldCheck size={18} color="#FFB84D" />
              <span>Existing sessions are revoked after password reset</span>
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
            <h1>Forgot Password</h1>
            <p>We&apos;ll send a 6-digit reset code to your email.</p>
          </div>

          {errorMsg && (
            <div className="alert-error" role="alert">
              {errorMsg}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="forgot-email" className="form-label">
                Email Address
              </label>
              <div className="input-wrapper">
                <Mail size={16} className="input-icon-left" />
                <input
                  id="forgot-email"
                  type="email"
                  className="input input-with-icon"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={submitting}
                />
              </div>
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
                  <span>Sending code...</span>
                </>
              ) : (
                <span>Send Reset Code</span>
              )}
            </button>
          </form>

          <div style={{ marginTop: "16px", textAlign: "center" }}>
            <Link
              to="/login"
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "6px",
                fontSize: "0.84rem",
                color: "var(--color-text-muted)",
              }}
            >
              <ArrowLeft size={14} />
              <span>Back to Sign In</span>
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
