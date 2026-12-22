import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Mail, Loader2, RefreshCw, ArrowLeft, ShieldCheck } from "lucide-react";
import brandMark from "../assets/brand-mark.svg";
import OtpInput from "../components/OtpInput";
import { forgotPassword, verifyResetOtp } from "../services/api";

export default function VerifyResetOtp() {
  const location = useLocation();
  const navigate = useNavigate();

  const [email, setEmail] = useState(location.state?.email || "");
  const [otp, setOtp] = useState("");
  const [cooldown, setCooldown] = useState(location.state?.email ? 60 : 0);
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [infoMsg, setInfoMsg] = useState(
    location.state?.email
      ? "If an account with that email exists, a 6-digit reset code has been sent."
      : ""
  );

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
    setInfoMsg("");

    if (!email.trim()) {
      setErrorMsg("Email address is required.");
      return;
    }
    if (!/^\d{6}$/.test(otp)) {
      setErrorMsg("Enter the 6-digit reset code.");
      return;
    }

    setSubmitting(true);
    try {
      await verifyResetOtp({ email: email.trim(), otp });
      navigate("/reset-password", {
        state: { email: email.trim(), otp },
      });
    } catch (err) {
      setErrorMsg(err?.message || "Invalid or expired reset code.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleResend = async () => {
    setErrorMsg("");
    setInfoMsg("");
    if (!email.trim()) {
      setErrorMsg("Enter your email address first.");
      return;
    }

    setResending(true);
    try {
      const res = await forgotPassword({ email: email.trim() });
      setInfoMsg(res.message);
      setCooldown(60);
    } catch (err) {
      setErrorMsg(err?.message || "Unable to resend reset code.");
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
            Enter your password reset code.
          </h2>
          <p style={{ margin: 0, opacity: 0.85, maxWidth: "420px" }}>
            Verify the 6-digit code from your email to choose a new password.
          </p>

          <div className="auth-brand-features">
            <div className="auth-feature-item">
              <ShieldCheck size={18} color="#21A366" />
              <span>Maximum 5 attempts per code</span>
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
            <h1>Verify Reset Code</h1>
            <p>Enter the 6-digit code sent to your email.</p>
          </div>

          {errorMsg && (
            <div className="alert-error" role="alert">
              {errorMsg}
            </div>
          )}

          {infoMsg && <div className="alert-success">{infoMsg}</div>}

          <form onSubmit={handleSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="reset-otp-email" className="form-label">
                Email Address
              </label>
              <div className="input-wrapper">
                <Mail size={16} className="input-icon-left" />
                <input
                  id="reset-otp-email"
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
              <label className="form-label">6-Digit Reset Code</label>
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
                  <span>Checking code...</span>
                </>
              ) : (
                <span>Continue</span>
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
                  : "Resend reset code"}
              </span>
            </button>
          </div>

          <div style={{ marginTop: "16px", textAlign: "center" }}>
            <Link
              to="/forgot-password"
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "6px",
                fontSize: "0.84rem",
                color: "var(--color-text-muted)",
              }}
            >
              <ArrowLeft size={14} />
              <span>Use a different email</span>
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
