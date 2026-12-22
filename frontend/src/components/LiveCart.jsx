import { useEffect, useState } from "react";
import {
  ShoppingBag,
  Minus,
  Plus,
  Clock,
  ArrowRight,
  Trash2,
  Loader2,
  ShieldCheck,
  MapPin,
  Wallet,
  Smartphone,
  CheckCircle2,
  Edit3,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import FoodImage from "./FoodImage";

const PAYMENT_OPTIONS = [
  {
    id: "COD_SIMULATED",
    title: "Cash on Delivery (Simulated)",
    description:
      "Select Cash on Delivery. No actual cash transaction is processed.",
    icon: Wallet,
  },
  {
    id: "UPI_SIMULATED",
    title: "UPI (Simulated)",
    description:
      "Simulated payment only — no UPI ID required, no app opened, no money collected.",
    icon: Smartphone,
  },
];

export default function LiveCart({
  cart,
  onUpdateQuantity,
  onRemoveItem,
  onClearCart,
  onPlaceOrder,
  placingOrder = false,
}) {
  const { user } = useApp();
  const profile = user?.profile;
  const diet = profile?.diet_preference;
  const allergens = profile?.allergens || [];
  const items = cart?.items || [];
  const subtotal = cart?.subtotal ?? 0;
  const deliveryFee = cart?.delivery_fee ?? 0;
  const taxes = cart?.taxes ?? 0;
  const total = cart?.total ?? 0;
  const etaText =
    cart?.eta_available && cart?.estimated_minutes
      ? `${cart.estimated_minutes} mins`
      : cart?.eta_note || "Delivery ETA unavailable";

  const hasSavedAddress = Boolean(profile?.address && profile.address.trim());
  const [addressMode, setAddressMode] = useState(
    hasSavedAddress ? "saved" : "custom"
  );
  const [customAddress, setCustomAddress] = useState(profile?.address || "");
  const [customCity, setCustomCity] = useState(profile?.city || "");
  const [customPhone, setCustomPhone] = useState(profile?.phone || "");
  const [saveAddress, setSaveAddress] = useState(!hasSavedAddress);
  const [paymentMethod, setPaymentMethod] = useState("COD_SIMULATED");
  const [confirmed, setConfirmed] = useState(false);
  const [validationError, setValidationError] = useState("");

  useEffect(() => {
    if (hasSavedAddress) {
      setAddressMode("saved");
    } else {
      setAddressMode("custom");
      setSaveAddress(true);
    }
    setCustomAddress(profile?.address || "");
    setCustomCity(profile?.city || "");
    setCustomPhone(profile?.phone || "");
  }, [hasSavedAddress, profile?.address, profile?.city, profile?.phone]);

  useEffect(() => {
    setConfirmed(false);
    setValidationError("");
  }, [items.length, cart?.restaurant_id]);

  const activeAddress =
    addressMode === "saved" && hasSavedAddress
      ? profile.address.trim()
      : customAddress.trim();
  const activeCity =
    addressMode === "saved" && hasSavedAddress
      ? (profile?.city || "").trim()
      : customCity.trim();
  const activePhone =
    addressMode === "saved" && hasSavedAddress
      ? (profile?.phone || "").trim()
      : customPhone.trim();

  const selectedPaymentLabel =
    paymentMethod === "UPI_SIMULATED"
      ? "Simulated UPI"
      : "Simulated Cash on Delivery";

  const handleCheckoutSubmit = () => {
    setValidationError("");
    if (!activeAddress) {
      setValidationError(
        "Please select a saved address or enter a delivery address."
      );
      return;
    }
    if (!confirmed) {
      setValidationError(
        "Please confirm the simulated order summary before placing your order."
      );
      return;
    }
    onPlaceOrder?.({
      delivery_address: activeAddress,
      delivery_city: activeCity,
      delivery_phone: activePhone || null,
      payment_method: paymentMethod,
      save_address: addressMode === "custom" ? saveAddress : false,
      require_address: true,
    });
  };

  return (
    <section
      id="live-cart-section"
      className="genie-panel"
      aria-label="Live cart"
    >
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
              <div
                style={{ fontSize: "0.76rem", color: "var(--color-text-muted)" }}
              >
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

                  <div
                    style={{ display: "flex", alignItems: "center", gap: "6px" }}
                  >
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

        {/* Delivery Address Section */}
        {items.length > 0 && (
          <div style={{ marginTop: "16px" }}>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                marginBottom: "8px",
              }}
            >
              <span
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "6px",
                  fontSize: "0.88rem",
                  fontWeight: 700,
                  color: "var(--color-forest)",
                }}
              >
                <MapPin size={15} color="var(--color-fresh)" />
                Delivery Address
              </span>
              {hasSavedAddress && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() =>
                    setAddressMode((prev) =>
                      prev === "saved" ? "custom" : "saved"
                    )
                  }
                  style={{ padding: "4px 8px", fontSize: "0.75rem" }}
                >
                  <Edit3 size={12} />
                  <span>
                    {addressMode === "saved"
                      ? "Change / Enter New"
                      : "Use Saved"}
                  </span>
                </button>
              )}
            </div>

            {addressMode === "saved" && hasSavedAddress ? (
              <div
                style={{
                  padding: "10px 12px",
                  borderRadius: "var(--radius-md)",
                  border: "2px solid var(--color-fresh)",
                  background: "var(--gradient-soft)",
                  fontSize: "0.82rem",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    fontWeight: 700,
                    color: "var(--color-forest)",
                    marginBottom: "2px",
                  }}
                >
                  <span>{profile?.full_name || "Saved Address"}</span>
                  <CheckCircle2 size={14} color="var(--color-fresh)" />
                </div>
                <div style={{ color: "var(--color-text)" }}>
                  {profile.address}
                  {profile.city ? `, ${profile.city}` : ""}
                </div>
                {profile.phone && (
                  <div
                    style={{
                      color: "var(--color-text-muted)",
                      marginTop: "2px",
                    }}
                  >
                    Phone: {profile.phone}
                  </div>
                )}
              </div>
            ) : (
              <div
                style={{
                  padding: "10px 12px",
                  borderRadius: "var(--radius-md)",
                  border: "1px solid var(--color-border)",
                  background: "var(--color-surface-soft)",
                  display: "flex",
                  flexDirection: "column",
                  gap: "8px",
                }}
              >
                <input
                  type="text"
                  className="input"
                  value={customAddress}
                  onChange={(e) => setCustomAddress(e.target.value)}
                  placeholder="Street address, apartment, landmark *"
                  aria-label="Delivery address"
                />
                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "1fr 1fr",
                    gap: "8px",
                  }}
                >
                  <input
                    type="text"
                    className="input"
                    value={customCity}
                    onChange={(e) => setCustomCity(e.target.value)}
                    placeholder="City"
                    aria-label="Delivery city"
                  />
                  <input
                    type="tel"
                    className="input"
                    value={customPhone}
                    onChange={(e) => setCustomPhone(e.target.value)}
                    placeholder="Phone number"
                    aria-label="Delivery phone"
                  />
                </div>
                <label
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: "6px",
                    fontSize: "0.78rem",
                    color: "var(--color-text-muted)",
                    cursor: "pointer",
                  }}
                >
                  <input
                    type="checkbox"
                    checked={saveAddress}
                    onChange={(e) => setSaveAddress(e.target.checked)}
                  />
                  <span>Save this address to my profile</span>
                </label>
              </div>
            )}
          </div>
        )}

        {/* Simulated Payment Options */}
        {items.length > 0 && (
          <div style={{ marginTop: "16px" }}>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                marginBottom: "6px",
              }}
            >
              <span
                style={{
                  fontSize: "0.88rem",
                  fontWeight: 700,
                  color: "var(--color-forest)",
                }}
              >
                Simulated Payment
              </span>
              <span className="badge badge-green" style={{ fontSize: "0.7rem" }}>
                Demo Mode
              </span>
            </div>
            <div
              style={{
                fontSize: "0.75rem",
                fontWeight: 600,
                color: "var(--color-forest)",
                background: "var(--gradient-soft)",
                border: "1px solid var(--color-border)",
                borderRadius: "var(--radius-sm)",
                padding: "6px 10px",
                marginBottom: "8px",
              }}
            >
              Demo Mode &mdash; No real payment will be collected.
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              {PAYMENT_OPTIONS.map((option) => {
                const Icon = option.icon;
                const selected = paymentMethod === option.id;
                return (
                  <button
                    key={option.id}
                    type="button"
                    onClick={() => setPaymentMethod(option.id)}
                    style={{
                      textAlign: "left",
                      padding: "10px 12px",
                      borderRadius: "var(--radius-md)",
                      border: selected
                        ? "2px solid var(--color-fresh)"
                        : "1px solid var(--color-border)",
                      background: selected
                        ? "var(--gradient-soft)"
                        : "var(--color-surface)",
                      cursor: "pointer",
                      display: "flex",
                      alignItems: "flex-start",
                      gap: "10px",
                    }}
                    aria-pressed={selected}
                  >
                    <Icon
                      size={16}
                      color={
                        selected
                          ? "var(--color-fresh)"
                          : "var(--color-text-muted)"
                      }
                      style={{ marginTop: "2px", flexShrink: 0 }}
                    />
                    <div style={{ flex: 1 }}>
                      <div
                        style={{
                          fontSize: "0.84rem",
                          fontWeight: 700,
                          color: "var(--color-forest)",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                        }}
                      >
                        <span>{option.title}</span>
                        {selected && (
                          <CheckCircle2 size={14} color="var(--color-fresh)" />
                        )}
                      </div>
                      <div
                        style={{
                          fontSize: "0.75rem",
                          color: "var(--color-text-muted)",
                          marginTop: "2px",
                        }}
                      >
                        {option.description}
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {/* Order Summary */}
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
            <span>Simulated Order Total</span>
            <span>₹{total}</span>
          </div>
          {items.length > 0 && (
            <div
              style={{
                marginTop: "8px",
                paddingTop: "8px",
                borderTop: "1px solid var(--color-border)",
                fontSize: "0.76rem",
                color: "var(--color-text-muted)",
                display: "flex",
                flexDirection: "column",
                gap: "3px",
              }}
            >
              <div>
                <strong>Deliver to:</strong>{" "}
                {activeAddress
                  ? `${activeAddress}${activeCity ? `, ${activeCity}` : ""}${
                      activePhone ? ` (${activePhone})` : ""
                    }`
                  : "Not selected"}
              </div>
              <div>
                <strong>Payment:</strong> {selectedPaymentLabel} (Simulated — no
                actual charge)
              </div>
            </div>
          )}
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

        {items.length > 0 && (
          <label
            style={{
              display: "flex",
              alignItems: "flex-start",
              gap: "8px",
              marginTop: "12px",
              fontSize: "0.8rem",
              color: "var(--color-forest)",
              fontWeight: 600,
              cursor: "pointer",
            }}
          >
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => {
                setConfirmed(e.target.checked);
                if (e.target.checked) setValidationError("");
              }}
              style={{ marginTop: "2px" }}
            />
            <span>
              I confirm this simulated order summary (no real payment will be
              collected).
            </span>
          </label>
        )}

        {validationError && (
          <div
            className="alert-error"
            role="alert"
            style={{ marginTop: "10px", fontSize: "0.8rem" }}
          >
            {validationError}
          </div>
        )}

        <button
          type="button"
          className="btn btn-primary"
          style={{ width: "100%", marginTop: "14px" }}
          disabled={placingOrder || items.length === 0 || !onPlaceOrder}
          onClick={handleCheckoutSubmit}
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
