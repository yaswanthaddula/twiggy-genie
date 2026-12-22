import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Lock,
  Eye,
  EyeOff,
  Loader2,
  CheckCircle2,
  ArrowLeft,
  ShieldCheck,
} from "lucide-react";
import brandMark from "../assets/brand-mark.svg";
import { resetPassword } from "../services/api";

export default function ResetPassword() {
  const location = useLocation();
  const navigate = useNavigate();

  const email = location.state?.email || "";
  const otp = location.state?.otp || "";

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setSuccessMsg("");

    if (!email || !/^\d{6}$/.test(otp)) {
      setErrorMsg("Reset session is incomplete. Please verify your reset code again.");
      return;
    }
    if (
      newPassword.length < 8 ||
      !/[A-Za-z]/.test(newPassword) ||
      !/\d/.test(newPassword)
    ) {
      setErrorMsg(
        "Password must be at least 8 characters and include a letter and a number."
      );
      return;
    }
    if (newPassword !== confirmPassword) {
      setErrorMsg("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await resetPassword({
        email,
        otp,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      setSuccessMsg(res.message || "Password reset successfully.");
      setTimeout(() => {
        navigate("/login", { replace: true });
      }, 1300);
    } catch (err) {
      setErrorMsg(err?.message || "Unable to reset password.");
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
            Choose a new password.
          </h2>
          <p style={{ margin: 0, opacity: 0.85, maxWidth: "420px" }}>
            Once updated, all previous sessions will be signed out for your
            security.
          </p>

          <div className="auth-brand-features">
            <div className="auth-feature-item">
              <ShieldCheck size={18} color="#FFB84D" />
              <span>Bcrypt encrypted password storage</span>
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
            <h1>Reset Password</h1>
            <p>Enter and confirm your new password.</p>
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
              <label htmlFor="new-password" className="form-label">
                New Password
              </label>
              <div className="input-wrapper">
                <Lock size={16} className="input-icon-left" />
                <input
                  id="new-password"
                  type={showPassword ? "text" : "password"}
                  className="input input-with-icon input-with-action"
                  placeholder="At least 8 chars, 1 letter, 1 number"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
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
                <span style={{ color: newPassword.length >= 8 ? "var(--color-fresh)" : undefined }}>
                  • 8+ characters
                </span>
                <span style={{ color: /[A-Za-z]/.test(newPassword) ? "var(--color-fresh)" : undefined }}>
                  • 1 letter
                </span>
                <span style={{ color: /\d/.test(newPassword) ? "var(--color-fresh)" : undefined }}>
                  • 1 number
                </span>
              </div>
            </div>

            <div className="form-group">
              <label htmlFor="confirm-new-password" className="form-label">
                Confirm New Password
              </label>
              <div className="input-wrapper">
                <Lock size={16} className="input-icon-left" />
                <input
                  id="confirm-new-password"
                  type={showPassword ? "text" : "password"}
                  className="input input-with-icon"
                  placeholder="Re-enter new password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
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
                  <span>Updating password...</span>
                </>
              ) : (
                <span>Update Password</span>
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
