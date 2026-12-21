import { useState } from "react";
import { Clock, Star, MapPin } from "lucide-react";
import FoodImage from "./FoodImage";

export default function RestaurantCard({ restaurant, onSelect }) {
  const [imageError, setImageError] = useState(false);

  if (!restaurant) return null;

  const {
    name,
    city,
    cuisine,
    rating,
    open_hours,
    is_open,
    price_band,
    eta_available,
    estimated_minutes,
    eta_note,
    image_url,
    image,
  } = restaurant;

  const priceSymbols = "₹".repeat(Math.min(4, Math.max(1, price_band || 2)));
  const rawImageUrl =
    typeof image_url === "string" && image_url.trim()
      ? image_url.trim()
      : typeof image === "string" && image.trim()
      ? image.trim()
      : "";
  const showImage = Boolean(rawImageUrl && !imageError);

  return (
    <article className="restaurant-card">
      {showImage && (
        <div className="restaurant-image-placeholder">
          <FoodImage
            key={rawImageUrl}
            src={rawImageUrl}
            alt={name}
            onError={() => setImageError(true)}
          />
          <span
            className={`badge ${is_open ? "badge-green" : "badge-amber"}`}
            style={{ position: "absolute", top: "10px", right: "10px" }}
          >
            {is_open ? "Open" : "Closed"}
          </span>
        </div>
      )}

      <div className="restaurant-body">
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-start",
            gap: "8px",
          }}
        >
          <h3
            style={{
              margin: 0,
              fontSize: "1.02rem",
              color: "var(--color-forest)",
            }}
          >
            {name}
          </h3>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "6px",
              flexShrink: 0,
            }}
          >
            {!showImage && (
              <span className={`badge ${is_open ? "badge-green" : "badge-amber"}`}>
                {is_open ? "Open" : "Closed"}
              </span>
            )}
            <span
              className="badge"
              style={{
                background: "var(--gradient-warm)",
                color: "#5A3800",
              }}
            >
              <Star size={12} />
              {rating}
            </span>
          </div>
        </div>

        <p
          style={{
            margin: "4px 0 0",
            fontSize: "0.85rem",
            color: "var(--color-text-muted)",
            display: "flex",
            alignItems: "center",
            gap: "6px",
          }}
        >
          <span>{cuisine}</span>
          <span>&middot;</span>
          <MapPin size={13} />
          <span>{city}</span>
        </p>

        <div className="restaurant-meta">
          <span
            style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}
            title={eta_note}
          >
            <Clock size={14} />
            {eta_available && estimated_minutes
              ? `${estimated_minutes} mins`
              : "ETA unavailable"}
          </span>
          <span>
            {priceSymbols} &middot; {open_hours}
          </span>
        </div>

        {onSelect && (
          <div style={{ marginTop: "auto", paddingTop: "12px" }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              style={{ width: "100%" }}
              onClick={() => onSelect(restaurant)}
            >
              View Menu
            </button>
          </div>
        )}
      </div>
    </article>
  );
}
