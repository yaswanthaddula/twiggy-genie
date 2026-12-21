import { Check, X } from "lucide-react";

const DEFAULT_STEPS = [
  { key: "PLACED", label: "Order Placed" },
  { key: "ACCEPTED", label: "Restaurant Accepted" },
  { key: "PREPARING", label: "Preparing Food" },
  { key: "OUT_FOR_DELIVERY", label: "Out for Delivery" },
  { key: "DELIVERED", label: "Delivered" },
];

export default function OrderTimeline({ status, events = [] }) {
  if (status === "CANCELLED") {
    const cancelEvent = events.find((e) => e.status === "CANCELLED");
    return (
      <div className="timeline" aria-label="Order timeline">
        <div className="timeline-step">
          <div
            className="timeline-dot"
            style={{
              borderColor: "var(--color-danger)",
              background: "var(--color-danger)",
              color: "#fff",
            }}
          >
            <X size={13} />
          </div>
          <div>
            <div style={{ fontSize: "0.9rem", fontWeight: 600, color: "var(--color-danger)" }}>
              Order Cancelled
            </div>
            {cancelEvent?.note && (
              <div style={{ fontSize: "0.78rem", color: "var(--color-text-muted)" }}>
                {cancelEvent.note}
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  const currentIdx = DEFAULT_STEPS.findIndex((s) => s.key === status);

  return (
    <div className="timeline" aria-label="Order timeline">
      {DEFAULT_STEPS.map((step, index) => {
        const isCompleted = currentIdx >= 0 && index <= currentIdx;
        const matchedEvent = events.find((e) => e.status === step.key);
        return (
          <div
            key={step.key}
            className={`timeline-step${isCompleted ? " completed" : ""}`}
          >
            <div className="timeline-dot">
              {isCompleted && <Check size={13} />}
            </div>
            <div>
              <div
                style={{
                  fontSize: "0.9rem",
                  fontWeight: isCompleted ? 600 : 500,
                  color: isCompleted
                    ? "var(--color-forest)"
                    : "var(--color-text-muted)",
                }}
              >
                {step.label}
              </div>
              {matchedEvent && (
                <div
                  style={{
                    fontSize: "0.76rem",
                    color: "var(--color-text-muted)",
                  }}
                >
                  {new Date(matchedEvent.created_at).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
