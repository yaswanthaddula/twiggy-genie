import { NavLink, useNavigate } from "react-router-dom";
import {
  Compass,
  Sparkles,
  Package,
  User,
  LogIn,
  UserPlus,
  LogOut,
  ShieldCheck,
} from "lucide-react";
import { useApp } from "../context/AppContext";

const primaryLinks = [
  { to: "/discover", label: "Discover", icon: Compass },
  { to: "/genie", label: "Genie AI", icon: Sparkles },
  { to: "/orders", label: "My Orders", icon: Package },
  { to: "/profile", label: "My Profile", icon: User },
];

const accountLinks = [
  { to: "/login", label: "Login", icon: LogIn },
  { to: "/register", label: "Register", icon: UserPlus },
];

export default function Sidebar() {
  const { mobileNavOpen, closeMobileNav, isAuthenticated, user, logout } =
    useApp();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    closeMobileNav();
    navigate("/login");
  };

  const dietLabel =
    user?.profile?.diet_preference === "veg"
      ? "Vegetarian"
      : user?.profile?.diet_preference === "jain"
      ? "Jain"
      : user?.profile?.diet_preference === "eggetarian"
      ? "Eggetarian"
      : user?.profile?.diet_preference === "nonveg"
      ? "Non-vegetarian"
      : null;

  return (
    <>
      <div
        className={`sidebar-overlay${mobileNavOpen ? " open" : ""}`}
        onClick={closeMobileNav}
        aria-hidden="true"
      />
      <aside
        className={`sidebar${mobileNavOpen ? " open" : ""}`}
        aria-label="Sidebar navigation"
      >
        <div className="sidebar-card">
          <p className="sidebar-title">Navigation</p>
          <nav className="sidebar-nav">
            {primaryLinks.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                onClick={closeMobileNav}
                className={({ isActive }) =>
                  `sidebar-link${isActive ? " active" : ""}`
                }
              >
                <Icon size={17} />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="sidebar-card">
          <p className="sidebar-title">Account</p>
          {isAuthenticated ? (
            <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              <div
                style={{
                  fontSize: "0.86rem",
                  color: "var(--color-forest)",
                  fontWeight: 600,
                }}
              >
                {user?.profile?.full_name || "Authenticated User"}
              </div>
              <div
                style={{
                  fontSize: "0.78rem",
                  color: "var(--color-text-muted)",
                  wordBreak: "break-word",
                }}
              >
                {user?.email}
              </div>
              {dietLabel && (
                <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                  <span className="badge badge-green">{dietLabel}</span>
                  {user?.profile?.city && (
                    <span className="badge badge-neutral">
                      {user.profile.city}
                    </span>
                  )}
                </div>
              )}
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={handleLogout}
              >
                <LogOut size={15} />
                <span>Sign Out</span>
              </button>
            </div>
          ) : (
            <nav className="sidebar-nav">
              {accountLinks.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  onClick={closeMobileNav}
                  className={({ isActive }) =>
                    `sidebar-link${isActive ? " active" : ""}`
                  }
                >
                  <Icon size={17} />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>
          )}
        </div>

        <div
          className="sidebar-card"
          style={{ background: "var(--gradient-soft)" }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "8px",
              marginBottom: "8px",
              color: "var(--color-forest)",
              fontWeight: 600,
              fontSize: "0.88rem",
            }}
          >
            <ShieldCheck size={17} color="var(--color-fresh)" />
            <span>Safety Guardrails</span>
          </div>
          <p
            style={{
              margin: 0,
              fontSize: "0.8rem",
              color: "var(--color-text-muted)",
              lineHeight: 1.45,
            }}
          >
            Dietary rules, allergen exclusions, and explicit order confirmation
            are enforced server-side across Discover and Genie AI.
          </p>
        </div>
      </aside>
    </>
  );
}
