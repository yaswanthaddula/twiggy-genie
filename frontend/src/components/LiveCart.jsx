import {
  ShoppingBag,
  Minus,
  Plus,
  Clock,
  ArrowRight,
  Trash2,
  Loader2,
  ShieldCheck,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import FoodImage from "./FoodImage";

export default function LiveCart({
  cart,
  onUpdateQuantity,
  onRemoveItem,
  onClearCart,
  onPlaceOrder,
  placingOrder = false,
}) {
  const { user } = useApp();
  const diet = user?.profile?.diet_preference;
  const allergens = user?.profile?.allergens || [];
  const items = cart?.items || [];
  const subtotal = cart?.subtotal ?? 0;
  const deliveryFee = cart?.delivery_fee ?? 0;
  const taxes = cart?.taxes ?? 0;
  const total = cart?.total ?? 0;
  const etaText =
    cart?.eta_available && cart?.estimated_minutes
      ? `${cart.estimated_minutes} mins`
      : cart?.eta_note || "Delivery ETA unavailable";

  return (
    <section className="genie-panel" aria-label="Live cart">
      <div className="genie-panel-header">
        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          <ShoppingBag size={18} color="var(--color-forest)" />
          <div>
            <h2
              style={{
                margin: 0,
                fontSize: "1rem",
                color: "var(--color-forest)",
              }}
            >
              Live Cart
            </h2>
            {cart?.restaurant_name && (
              <div style={{ fontSize: "0.76rem", color: "var(--color-text-muted)" }}>
                {cart.restaurant_name}
              </div>
            )}
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          <span className="badge badge-neutral">
            {items.length} {items.length === 1 ? "item" : "items"}
          </span>
          {items.length > 0 && onClearCart && (
            <button
              type="button"
              className="qty-btn"
              onClick={onClearCart}
              title="Clear cart"
              aria-label="Clear cart"
            >
              <Trash2 size={15} />
            </button>
          )}
        </div>
      </div>

      <div style={{ padding: "16px 20px" }}>
        {diet && (
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              gap: "6px",
              padding: "8px 10px",
              borderRadius: "var(--radius-sm)",
              background: "var(--gradient-soft)",
              border: "1px solid var(--color-border)",
              marginBottom: "14px",
              fontSize: "0.78rem",
            }}
          >
            <ShieldCheck size={14} color="var(--color-fresh)" />
            <span style={{ fontWeight: 600, color: "var(--color-forest)" }}>
              Diet: {diet}
            </span>
            {allergens.length > 0 && (
              <span style={{ color: "var(--color-text-muted)" }}>
                &middot; No {allergens.join(", ")}
              </span>
            )}
          </div>
        )}

        {items.length === 0 ? (
          <div
            style={{
              textAlign: "center",
              padding: "24px 12px",
              color: "var(--color-text-muted)",
              fontSize: "0.88rem",
            }}
          >
            <p
              style={{
                margin: "0 0 6px",
                fontWeight: 600,
                color: "var(--color-forest)",
              }}
            >
              Your cart is empty
            </p>
            <p style={{ margin: 0 }}>
              Add dishes from any open restaurant on Discover to build your
              order.
            </p>
          </div>
        ) : (
          <div>
            {items.map((item) => {
              const itemImageUrl =
                typeof item.image_url === "string" && item.image_url.trim()
                  ? item.image_url.trim()
                  : typeof item.image === "string" && item.image.trim()
                  ? item.image.trim()
                  : "";
              return (
                <div key={item.id} className="cart-row">
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "10px",
                      minWidth: 0,
                    }}
                  >
                    {itemImageUrl && (
                      <FoodImage
                        src={itemImageUrl}
                        alt={item.dish_name}
                        style={{
                          width: "44px",
                          height: "44px",
                          borderRadius: "var(--radius-sm)",
                          flexShrink: 0,
                          border: "1px solid var(--color-border)",
                        }}
                      />
                    )}
                    <div style={{ minWidth: 0 }}>
                      <div
                        style={{
                          fontWeight: 600,
                          fontSize: "0.9rem",
                          color: "var(--color-forest)",
                        }}
                      >
                        {item.dish_name}
                      </div>
                      <div
                        style={{
                          fontSize: "0.8rem",
                          color: "var(--color-text-muted)",
                        }}
                      >
                        ₹{item.unit_price} &times; {item.quantity} = ₹
                        {item.line_total}
                      </div>
                    </div>
                  </div>

                <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                  <div className="qty-controls">
                    <button
                      type="button"
                      className="qty-btn"
                      onClick={() =>
                        onUpdateQuantity?.(item.id, item.quantity - 1)
                      }
                      aria-label={`Decrease quantity of ${item.dish_name}`}
                    >
                      <Minus size={14} />
                    </button>
                    <span style={{ fontSize: "0.85rem", fontWeight: 600 }}>
                      {item.quantity}
                    </span>
                    <button
                      type="button"
                      className="qty-btn"
                      onClick={() =>
                        onUpdateQuantity?.(item.id, item.quantity + 1)
                      }
                      aria-label={`Increase quantity of ${item.dish_name}`}
                    >
                      <Plus size={14} />
                    </button>
                  </div>
                  {onRemoveItem && (
                    <button
                      type="button"
                      className="qty-btn"
                      onClick={() => onRemoveItem(item.id)}
                      aria-label={`Remove ${item.dish_name}`}
                    >
                      <Trash2 size={14} />
                    </button>
                  )}
                </div>
              </div>
              );
            })}
          </div>
        )}

        <div
          style={{
            marginTop: "16px",
            padding: "12px",
            borderRadius: "var(--radius-md)",
            background: "var(--color-surface-soft)",
            border: "1px solid var(--color-border)",
          }}
        >
          <div className="price-row">
            <span>Item Subtotal</span>
            <span>₹{subtotal}</span>
          </div>
          <div className="price-row">
            <span>Delivery Fee</span>
            <span>₹{deliveryFee}</span>
          </div>
          <div className="price-row">
            <span>Taxes &amp; Charges (5%)</span>
            <span>₹{taxes}</span>
          </div>
          <div className="price-row total">
            <span>Total</span>
            <span>₹{total}</span>
          </div>
        </div>

        <div
          style={{
            display: "flex",
            alignItems: "flex-start",
            justifyContent: "space-between",
            gap: "10px",
            marginTop: "12px",
            fontSize: "0.8rem",
            color: "var(--color-text-muted)",
          }}
        >
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "6px",
              flexShrink: 0,
            }}
          >
            <Clock size={14} />
            Delivery ETA
          </span>
          <span style={{ textAlign: "right" }}>{etaText}</span>
        </div>

        <button
          type="button"
          className="btn btn-primary"
          style={{ width: "100%", marginTop: "14px" }}
          disabled={placingOrder || items.length === 0 || !onPlaceOrder}
          onClick={onPlaceOrder}
        >
          {placingOrder ? (
            <>
              <Loader2 size={16} />
              <span>Placing Order...</span>
            </>
          ) : (
            <>
              <span>Place Order</span>
              <ArrowRight size={16} />
            </>
          )}
        </button>
      </div>
    </section>
  );
}
