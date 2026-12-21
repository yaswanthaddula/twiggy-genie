import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Package, Loader2, ArrowRight, XCircle } from "lucide-react";
import OrderTimeline from "../components/OrderTimeline";
import { useApp } from "../context/AppContext";
import { advanceOrder, cancelOrder, fetchOrders } from "../services/api";

export default function Orders() {
  const { token } = useApp();
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");
  const [busyOrderId, setBusyOrderId] = useState(null);

  const loadOrders = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setErrorMsg("");
    try {
      const data = await fetchOrders(token);
      setOrders(Array.isArray(data) ? data : []);
    } catch (err) {
      setErrorMsg(err?.message || "Failed to load orders.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  const handleCancel = async (orderId) => {
    setBusyOrderId(orderId);
    setErrorMsg("");
    try {
      const updated = await cancelOrder(orderId, token);
      setOrders((prev) =>
        prev.map((o) => (o.id === orderId ? updated : o))
      );
    } catch (err) {
      setErrorMsg(err?.message || "Could not cancel order.");
    } finally {
      setBusyOrderId(null);
    }
  };

  const handleAdvance = async (orderId) => {
    setBusyOrderId(orderId);
    setErrorMsg("");
    try {
      const updated = await advanceOrder(orderId, token);
      setOrders((prev) =>
        prev.map((o) => (o.id === orderId ? updated : o))
      );
    } catch (err) {
      setErrorMsg(err?.message || "Could not advance order status.");
    } finally {
      setBusyOrderId(null);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">My Orders</h1>
          <p className="page-subtitle">
            Simulated order lifecycle and status history for your account.
          </p>
        </div>

        <Link to="/discover" className="btn btn-secondary">
          Browse Restaurants
        </Link>
      </div>

      {errorMsg && (
        <div className="alert-error" role="alert">
          {errorMsg}
        </div>
      )}

      {loading ? (
        <div className="empty-state">
          <div className="empty-state-icon">
            <Loader2 size={22} />
          </div>
          <h3>Loading your orders...</h3>
        </div>
      ) : orders.length === 0 ? (
        <div className="empty-state">
          <div className="empty-state-icon">
            <Package size={24} />
          </div>
          <h3>No orders placed yet</h3>
          <p>
            Browse restaurants on Discover, add dishes to your cart, and place
            an order to track it here.
          </p>
          <div style={{ marginTop: "16px" }}>
            <Link to="/discover" className="btn btn-fresh">
              <span>Explore Restaurants</span>
            </Link>
          </div>
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
          {orders.map((order) => {
            const isCancellable =
              order.status === "PLACED" || order.status === "ACCEPTED";
            const isTerminal =
              order.status === "DELIVERED" || order.status === "CANCELLED";
            const busy = busyOrderId === order.id;

            return (
              <article key={order.id} className="card">
                <div
                  style={{
                    display: "flex",
                    flexWrap: "wrap",
                    justifyContent: "space-between",
                    alignItems: "flex-start",
                    gap: "12px",
                    marginBottom: "16px",
                  }}
                >
                  <div>
                    <h2
                      style={{
                        margin: 0,
                        fontSize: "1.12rem",
                        color: "var(--color-forest)",
                      }}
                    >
                      Order #{order.id} &mdash; {order.restaurant_name}
                    </h2>
                    <div
                      style={{
                        fontSize: "0.82rem",
                        color: "var(--color-text-muted)",
                        marginTop: "4px",
                      }}
                    >
                      Placed{" "}
                      {new Date(order.created_at).toLocaleString([], {
                        dateStyle: "medium",
                        timeStyle: "short",
                      })}{" "}
                      &middot; Total ₹{order.total}
                    </div>
                  </div>

                  <span
                    className={`badge ${
                      order.status === "CANCELLED"
                        ? "badge-amber"
                        : "badge-green"
                    }`}
                  >
                    {order.status}
                  </span>
                </div>

                <div className="profile-grid">
                  <div>
                    <h3
                      style={{
                        margin: "0 0 10px",
                        fontSize: "0.9rem",
                        color: "var(--color-forest)",
                      }}
                    >
                      Items
                    </h3>
                    {order.items.map((item) => (
                      <div
                        key={item.id}
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          fontSize: "0.86rem",
                          padding: "6px 0",
                          borderBottom: "1px solid var(--color-border)",
                        }}
                      >
                        <span>
                          {item.dish_name} &times; {item.quantity}
                        </span>
                        <span>₹{item.line_total}</span>
                      </div>
                    ))}
                    <div
                      style={{
                        marginTop: "8px",
                        fontSize: "0.82rem",
                        color: "var(--color-text-muted)",
                      }}
                    >
                      Subtotal ₹{order.subtotal} + Delivery ₹
                      {order.delivery_fee} + Taxes ₹{order.taxes}
                    </div>
                  </div>

                  <div>
                    <h3
                      style={{
                        margin: "0 0 10px",
                        fontSize: "0.9rem",
                        color: "var(--color-forest)",
                      }}
                    >
                      Order Timeline
                    </h3>
                    <OrderTimeline
                      status={order.status}
                      events={order.events}
                    />
                  </div>
                </div>

                {!isTerminal && (
                  <div
                    style={{
                      display: "flex",
                      flexWrap: "wrap",
                      gap: "10px",
                      marginTop: "16px",
                      paddingTop: "14px",
                      borderTop: "1px solid var(--color-border)",
                    }}
                  >
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={busy}
                      onClick={() => handleAdvance(order.id)}
                    >
                      <ArrowRight size={14} />
                      <span>Simulate Next Status</span>
                    </button>

                    {isCancellable && (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        disabled={busy}
                        onClick={() => handleCancel(order.id)}
                        style={{ color: "var(--color-danger)" }}
                      >
                        <XCircle size={14} />
                        <span>Cancel Order</span>
                      </button>
                    )}
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
