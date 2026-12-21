import { NavLink, Link, useNavigate } from "react-router-dom";
import {
  Compass,
  Sparkles,
  Package,
  User,
  Menu,
  X,
  LogIn,
  LogOut,
} from "lucide-react";
import brandMark from "../assets/brand-mark.svg";
import { useApp } from "../context/AppContext";

const navItems = [
  { to: "/discover", label: "Discover", icon: Compass },
  { to: "/genie", label: "Genie AI", icon: Sparkles },
  { to: "/orders", label: "My Orders", icon: Package },
  { to: "/profile", label: "My Profile", icon: User },
];

export default function Navbar() {
  const {
    mobileNavOpen,
    toggleMobileNav,
    closeMobileNav,
    backendHealth,
    isAuthenticated,
    user,
    logout,
  } = useApp();
  const navigate = useNavigate();

  const statusLabel =
    backendHealth.status === "online"
      ? "API Online"
      : backendHealth.status === "checking"
      ? "Checking API"
      : "API Offline";

  const handleLogout = () => {
    logout();
    closeMobileNav();
    navigate("/login");
  };

  const displayName =
    user?.profile?.full_name?.trim() || user?.email || "Signed In";

  return (
    <header className="navbar">
      <div className="navbar-inner">
        <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
          <button
            type="button"
            className="mobile-menu-btn"
            onClick={toggleMobileNav}
            aria-label={mobileNavOpen ? "Close navigation" : "Open navigation"}
          >
            {mobileNavOpen ? <X size={20} /> : <Menu size={20} />}
          </button>

          <Link
            to="/discover"
            className="brand-link"
            onClick={closeMobileNav}
          >
            <img
              src={brandMark}
              alt="Twiggy Genie logo"
              className="brand-logo"
            />
            <div className="brand-text">
              <span className="brand-name">Twiggy Genie</span>
              <span className="brand-tagline">
                Your food. Your preferences. Your AI.
              </span>
            </div>
          </Link>
        </div>

        <nav className="navbar-links" aria-label="Primary navigation">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `nav-link${isActive ? " active" : ""}`
              }
            >
              <Icon size={16} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="navbar-actions">
          <button
            type="button"
            onClick={backendHealth.refresh}
            className={`status-pill ${backendHealth.status}`}
            title="Click to re-check FastAPI /health"
          >
            <span className="status-dot" />
            <span>{statusLabel}</span>
          </button>

          {isAuthenticated ? (
            <>
              <Link to="/profile" className="user-chip" title={user?.email}>
                <User size={14} />
                <span>{displayName}</span>
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                className="btn btn-secondary btn-sm"
              >
                <LogOut size={15} />
                <span>Logout</span>
              </button>
            </>
          ) : (
            <Link to="/login" className="btn btn-primary btn-sm">
              <LogIn size={15} />
              <span>Sign In</span>
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
