import { useEffect, useState } from "react";
import {
  User,
  MapPin,
  Leaf,
  AlertTriangle,
  IndianRupee,
  Loader2,
  CheckCircle2,
} from "lucide-react";
import { useApp } from "../context/AppContext";

const DIET_OPTIONS = [
  { value: "veg", label: "Vegetarian" },
  { value: "nonveg", label: "Non-vegetarian" },
  { value: "jain", label: "Jain" },
  { value: "eggetarian", label: "Eggetarian" },
];

const ALLERGEN_OPTIONS = [
  "peanut",
  "tree_nut",
  "dairy",
  "egg",
  "gluten",
  "soy",
  "shellfish",
];

export default function Profile() {
  const { user, saveProfile } = useApp();

  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [city, setCity] = useState("");
  const [diet, setDiet] = useState("veg");
  const [allergens, setAllergens] = useState([]);
  const [defaultBudget, setDefaultBudget] = useState(500);

  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  useEffect(() => {
    if (!user?.profile) return;
    const p = user.profile;
    setFullName(p.full_name || "");
    setPhone(p.phone || "");
    setAddress(p.address || "");
    setCity(p.city || "");
    setDiet(p.diet_preference || "veg");
    setAllergens(Array.isArray(p.allergens) ? p.allergens : []);
    setDefaultBudget(p.default_budget || 500);
  }, [user]);

  const toggleAllergen = (item) => {
    setAllergens((prev) =>
      prev.includes(item) ? prev.filter((a) => a !== item) : [...prev, item]
    );
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setSuccessMsg("");

    if (!fullName.trim()) {
      setErrorMsg("Full name is required.");
      return;
    }
    if (Number(defaultBudget) <= 0) {
      setErrorMsg("Default budget must be greater than zero.");
      return;
    }

    setSaving(true);
    try {
      await saveProfile({
        full_name: fullName.trim(),
        phone: phone.trim() || null,
        address: address.trim() || null,
        city: city.trim(),
        diet_preference: diet,
        allergens,
        default_budget: Number(defaultBudget),
      });
      setSuccessMsg("Profile and dietary preferences saved.");
    } catch (err) {
      setErrorMsg(
        err?.message || "Failed to save profile. Please try again."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">My Profile &amp; Preferences</h1>
          <p className="page-subtitle">
            Manage your account details, delivery address, dietary rules,
            allergen exclusions, and default budget.
          </p>
        </div>
        {user?.email && (
          <span className="badge badge-green">{user.email}</span>
        )}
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

      <form onSubmit={handleSubmit}>
        <div className="profile-grid">
          {/* User Information */}
          <section className="card">
            <h2 className="section-title">
              <User size={18} />
              <span>User Information</span>
            </h2>
            <div className="form-group">
              <label htmlFor="profile-name" className="form-label">
                Full Name
              </label>
              <input
                id="profile-name"
                type="text"
                className="input"
                placeholder="Enter your name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                disabled={saving}
              />
            </div>
            <div className="form-group">
              <label htmlFor="profile-email" className="form-label">
                Email Address
              </label>
              <input
                id="profile-email"
                type="email"
                className="input"
                value={user?.email || ""}
                disabled
              />
            </div>
            <div className="form-group" style={{ marginBottom: 0 }}>
              <label htmlFor="profile-phone" className="form-label">
                Phone Number (optional)
              </label>
              <input
                id="profile-phone"
                type="tel"
                className="input"
                placeholder="+91 98765 43210"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                disabled={saving}
              />
            </div>
          </section>

          {/* Delivery Address */}
          <section className="card">
            <h2 className="section-title">
              <MapPin size={18} />
              <span>Delivery Address</span>
            </h2>
            <div className="form-group">
              <label htmlFor="profile-address" className="form-label">
                Street / Flat / Landmark (optional)
              </label>
              <input
                id="profile-address"
                type="text"
                className="input"
                placeholder="Flat 402, Green Park Residency"
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                disabled={saving}
              />
            </div>
            <div className="form-group" style={{ marginBottom: 0 }}>
              <label htmlFor="profile-city" className="form-label">
                City
              </label>
              <input
                id="profile-city"
                type="text"
                className="input"
                placeholder="Chennai"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                disabled={saving}
              />
            </div>
          </section>

          {/* Diet Preference */}
          <section className="card">
            <h2 className="section-title">
              <Leaf size={18} />
              <span>Diet Preference</span>
            </h2>
            <p
              style={{
                margin: "0 0 12px",
                fontSize: "0.85rem",
                color: "var(--color-text-muted)",
              }}
            >
              Genie AI and food search will strictly enforce your selected diet.
            </p>
            <div className="chip-row" style={{ marginBottom: 0 }}>
              {DIET_OPTIONS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  className={`chip${diet === option.value ? " active" : ""}`}
                  onClick={() => setDiet(option.value)}
                  disabled={saving}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </section>

          {/* Allergen Preference */}
          <section className="card">
            <h2 className="section-title">
              <AlertTriangle size={18} />
              <span>Allergen Exclusions</span>
            </h2>
            <p
              style={{
                margin: "0 0 12px",
                fontSize: "0.85rem",
                color: "var(--color-text-muted)",
              }}
            >
              Select ingredients to exclude from dish recommendations.
            </p>
            <div className="chip-row" style={{ marginBottom: 0 }}>
              {ALLERGEN_OPTIONS.map((item) => (
                <button
                  key={item}
                  type="button"
                  className={`chip${allergens.includes(item) ? " active" : ""}`}
                  onClick={() => toggleAllergen(item)}
                  disabled={saving}
                  style={{ textTransform: "capitalize" }}
                >
                  {item}
                </button>
              ))}
            </div>
          </section>
        </div>

        {/* Default Budget */}
        <section className="card" style={{ marginTop: "18px" }}>
          <h2 className="section-title">
            <IndianRupee size={18} />
            <span>Default Meal Budget</span>
          </h2>
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: "16px",
            }}
          >
            <div style={{ flex: 1, minWidth: "220px" }}>
              <input
                type="range"
                min="150"
                max="2000"
                step="50"
                value={defaultBudget}
                onChange={(e) => setDefaultBudget(Number(e.target.value))}
                aria-label="Default meal budget in rupees"
                style={{ width: "100%", accentColor: "var(--color-fresh)" }}
                disabled={saving}
              />
            </div>
            <span className="badge badge-green" style={{ fontSize: "0.9rem" }}>
              Up to ₹{defaultBudget} per order
            </span>
          </div>
        </section>

        <div
          style={{
            marginTop: "18px",
            display: "flex",
            justifyContent: "flex-end",
          }}
        >
          <button
            type="submit"
            className="btn btn-primary"
            disabled={saving}
          >
            {saving ? (
              <>
                <Loader2 size={16} />
                <span>Saving...</span>
              </>
            ) : (
              <span>Save Preferences</span>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
