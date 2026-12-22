import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Mail,
  ShieldCheck,
  Loader2,
  CheckCircle2,
  ArrowLeft,
  RefreshCw,
} from "lucide-react";
import brandMark from "../assets/brand-mark.svg";
import OtpInput from "../components/OtpInput";
import { useApp } from "../context/AppContext";
import { resendVerification } from "../services/api";

export default function VerifyEmail() {
  const { verifyEmail } = useApp();
  const location = useLocation();
  const navigate = useNavigate();

  const [email, setEmail] = useState(location.state?.email || "");
  const [otp, setOtp] = useState("");
  const [cooldown, setCooldown] = useState(location.state?.email ? 60 : 0);
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  useEffect(() => {
    if (cooldown <= 0) return undefined;
    const timer = setInterval(() => {
      setCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [cooldown]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setSuccessMsg("");

    if (!email.trim()) {
      setErrorMsg("Email address is required.");
      return;
    }
    if (!/^\d{6}$/.test(otp)) {
      setErrorMsg("Enter the 6-digit verification code.");
      return;
    }

    setSubmitting(true);
    try {
      await verifyEmail({ email: email.trim(), otp });
      setSuccessMsg("Email verified successfully. Redirecting to Discover...");
      navigate("/discover", { replace: true });
    } catch (err) {
      setErrorMsg(err?.message || "Invalid or expired verification code.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleResend = async () => {
    setErrorMsg("");
    setSuccessMsg("");
    if (!email.trim()) {
      setErrorMsg("Enter your email address to resend the code.");
      return;
    }

    setResending(true);
    try {
      const res = await resendVerification({ email: email.trim() });
      setSuccessMsg(res.message);
      setCooldown(60);
    } catch (err) {
      setErrorMsg(err?.message || "Unable to resend verification code.");
    } finally {
      setResending(false);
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
            Verify your email address.
          </h2>
          <p style={{ margin: 0, opacity: 0.85, maxWidth: "420px" }}>
            We sent a six-digit verification code to your inbox. Codes expire
            in 5 minutes and can only be used once.
          </p>

          <div className="auth-brand-features">
            <div className="auth-feature-item">
              <ShieldCheck size={18} color="#21A366" />
              <span>Single-use, time-limited verification code</span>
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
            <h1>Email Verification</h1>
            <p>Enter the 6-digit code sent to your email.</p>
          </div>

          {errorMsg && (
            <div className="alert-error" role="alert">
              {errorMsg}
            </div>
          )}

          {successMsg && (
            <div
              className="alert-success"
              role="status"
              style={{ display: "flex", alignItems: "center", gap: "8px" }}
            >
              <CheckCircle2 size={17} />
              <span>{successMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="verify-email" className="form-label">
                Email Address
              </label>
              <div className="input-wrapper">
                <Mail size={16} className="input-icon-left" />
                <input
                  id="verify-email"
                  type="email"
                  className="input input-with-icon"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={submitting}
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">6-Digit Verification Code</label>
              <OtpInput value={otp} onChange={setOtp} disabled={submitting} />
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              style={{ width: "100%", marginTop: "8px" }}
              disabled={submitting}
            >
              {submitting ? (
                <>
                  <Loader2 size={16} />
                  <span>Verifying...</span>
                </>
              ) : (
                <span>Verify Email</span>
              )}
            </button>
          </form>

          <div style={{ marginTop: "16px", textAlign: "center" }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={handleResend}
              disabled={cooldown > 0 || resending}
              style={{ width: "100%" }}
            >
              <RefreshCw size={14} />
              <span>
                {cooldown > 0
                  ? `Resend code in ${cooldown}s`
                  : resending
                  ? "Sending..."
                  : "Resend verification code"}
              </span>
            </button>
          </div>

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
