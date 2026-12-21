import { Plus, Flame, Clock } from "lucide-react";
import FoodImage from "./FoodImage";

export default function DishCard({
  dish,
  onAdd,
  disabled = false,
}) {
  if (!dish) return null;

  const {
    name,
    veg_type,
    jain_friendly,
    spice_level,
    allergens,
    price,
    prep_minutes,
    rating,
    is_available,
    image_url,
    image,
  } = dish;

  const vegLabel =
    veg_type === "veg" ? "Veg" : veg_type === "egg" ? "Egg" : "Non-veg";
  const imageUrl =
    typeof image_url === "string" && image_url.trim()
      ? image_url.trim()
      : typeof image === "string" && image.trim()
      ? image.trim()
      : "";

  return (
    <div className="dish-card">
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: "12px",
          minWidth: 0,
        }}
      >
        {imageUrl && (
          <FoodImage
            src={imageUrl}
            alt={name}
            style={{
              width: "72px",
              height: "72px",
              borderRadius: "var(--radius-md)",
              flexShrink: 0,
              border: "1px solid var(--color-border)",
            }}
          />
        )}

        <div style={{ minWidth: 0 }}>
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              gap: "6px",
            }}
          >
            <strong style={{ fontSize: "0.95rem", color: "var(--color-forest)" }}>
              {name}
            </strong>
            <span
              className={`badge ${
                veg_type === "veg" ? "badge-green" : "badge-amber"
              }`}
            >
              {vegLabel}
            </span>
            {jain_friendly && <span className="badge badge-green">Jain</span>}
          </div>

          <div
            style={{
              marginTop: "6px",
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              gap: "10px",
              fontSize: "0.8rem",
              color: "var(--color-text-muted)",
            }}
          >
            <span style={{ fontWeight: 700, color: "var(--color-text)" }}>
              ₹{price}
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: "3px" }}>
              <Clock size={12} /> {prep_minutes}m prep
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: "3px" }}>
              <Flame size={12} /> Spice {spice_level}/5
            </span>
            <span>★ {rating}</span>
          </div>

          {Array.isArray(allergens) && allergens.length > 0 && (
            <div
              style={{
                marginTop: "4px",
                fontSize: "0.76rem",
                color: "var(--color-text-muted)",
              }}
            >
              Allergens: {allergens.join(", ")}
            </div>
          )}
        </div>
      </div>

      <button
        type="button"
        className="btn btn-secondary btn-sm"
        onClick={() => onAdd?.(dish)}
        disabled={disabled || !is_available}
      >
        <Plus size={14} />
        <span>{is_available ? "Add" : "Unavailable"}</span>
      </button>
    </div>
  );
}
