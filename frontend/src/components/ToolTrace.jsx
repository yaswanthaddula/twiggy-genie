import { Terminal, CheckCircle2, AlertCircle, Loader2 } from "lucide-react";

const PLANNED_MCP_TOOLS = [
  "search_restaurants",
  "get_menu",
  "add_to_cart",
  "view_cart",
  "preview_order",
  "place_order",
  "track_order",
  "cancel_order",
];

export default function ToolTrace({ traces = [] }) {
  const hasRunning = traces.some((t) => t.status === "running");

  return (
    <section className="genie-panel" aria-label="MCP tool execution trace">
      <div className="genie-panel-header">
        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          <Terminal size={18} color="var(--color-forest)" />
          <div>
            <h2
              style={{
                margin: 0,
                fontSize: "0.98rem",
                color: "var(--color-forest)",
              }}
            >
              Tool Execution Trace
            </h2>
            <div
              style={{ fontSize: "0.75rem", color: "var(--color-text-muted)" }}
            >
              Live MCP tool invocations
            </div>
          </div>
        </div>
        <span
          className={`badge ${
            hasRunning
              ? "badge-amber"
              : traces.length > 0
              ? "badge-green"
              : "badge-neutral"
          }`}
        >
          {hasRunning
            ? "Running"
            : traces.length > 0
            ? `${traces.length} calls`
            : "Standby"}
        </span>
      </div>

      <div style={{ padding: "16px 20px" }}>
        {traces.length === 0 ? (
          <>
            <p
              style={{
                margin: "0 0 12px",
                fontSize: "0.84rem",
                color: "var(--color-text-muted)",
              }}
            >
              Ask Genie to search restaurants, view menus, or manage your cart.
              Actual MCP tool calls will appear here in real time.
            </p>
            <div className="tool-trace-grid">
              {PLANNED_MCP_TOOLS.map((tool) => (
                <div key={tool} className="tool-trace-item">
                  <span className="tool-name">{tool}</span>
                  <span className="badge badge-neutral">Ready</span>
                </div>
              ))}
            </div>
          </>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
            {traces.map((trace, index) => {
              const isRunning = trace.status === "running";
              const isError = trace.status === "error";
              return (
                <div
                  key={`${trace.tool}-${index}`}
                  className="tool-trace-item"
                  style={{ flexDirection: "column", alignItems: "stretch" }}
                >
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      gap: "8px",
                    }}
                  >
                    <span className="tool-name">{trace.tool}</span>
                    <span
                      className={`badge ${
                        isRunning
                          ? "badge-amber"
                          : isError
                          ? "badge-amber"
                          : "badge-green"
                      }`}
                    >
                      {isRunning ? (
                        <Loader2 size={12} />
                      ) : isError ? (
                        <AlertCircle size={12} />
                      ) : (
                        <CheckCircle2 size={12} />
                      )}
                      <span>{trace.status}</span>
                    </span>
                  </div>
                  {trace.error && (
                    <div
                      style={{
                        fontSize: "0.78rem",
                        color: "var(--color-danger)",
                        marginTop: "4px",
                      }}
                    >
                      {trace.error}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
