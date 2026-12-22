import { NavLink, Link, useLocation, useNavigate } from "react-router-dom";
import {
  Compass,
  Sparkles,
  Package,
  User,
  Menu,
  X,
  LogIn,
  LogOut,
  ShoppingCart,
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
    cart,
    logout,
  } = useApp();
  const navigate = useNavigate();
  const location = useLocation();

  const cartItemCount = (cart?.items || []).reduce(
    (sum, item) => sum + (Number(item.quantity) || 0),
    0
  );

  const handleCartClick = () => {
    closeMobileNav();
    const scrollToCart = () => {
      document
        .getElementById("live-cart-section")
        ?.scrollIntoView({ behavior: "smooth", block: "start" });
    };
    if (
      location.pathname === "/discover" ||
      location.pathname === "/genie"
    ) {
      scrollToCart();
    } else {
      navigate("/genie");
      setTimeout(scrollToCart, 120);
    }
  };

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
              <button
                type="button"
                onClick={handleCartClick}
                aria-label={`Shopping cart (${cartItemCount} items)`}
                title="View cart"
                style={{
                  position: "relative",
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                  width: "36px",
                  height: "36px",
                  borderRadius: "999px",
                  border: "1px solid var(--color-border)",
                  background: "var(--color-surface)",
                  color: "var(--color-forest)",
                  cursor: "pointer",
                  flexShrink: 0,
                }}
              >
                <ShoppingCart size={18} />
                {cartItemCount > 0 && (
                  <span
                    style={{
                      position: "absolute",
                      top: "-5px",
                      right: "-5px",
                      minWidth: "18px",
                      height: "18px",
                      padding: "0 5px",
                      borderRadius: "999px",
                      background: "var(--color-fresh)",
                      color: "#FFFFFF",
                      fontSize: "0.7rem",
                      fontWeight: 700,
                      lineHeight: "18px",
                      textAlign: "center",
                      boxShadow: "0 1px 3px rgba(0,0,0,0.2)",
                    }}
                  >
                    {cartItemCount}
                  </span>
                )}
              </button>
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
