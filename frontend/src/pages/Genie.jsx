import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Sparkles,
  Send,
  Loader2,
  PlusCircle,
  CheckCircle2,
  XCircle,
} from "lucide-react";
import ChatMessage from "../components/ChatMessage";
import LiveCart from "../components/LiveCart";
import ToolTrace from "../components/ToolTrace";
import { useApp } from "../context/AppContext";
import { fetchAgentSessions, streamGenieChat } from "../services/api";

const SUGGESTED_PROMPTS = [
  "Find spicy vegetarian food under ₹300",
  "Show me Jain-friendly restaurants in Bengaluru",
  "View my current cart and preview order",
];

const WELCOME_MESSAGE = {
  id: "welcome-1",
  role: "assistant",
  content:
    "Hi! I am Genie, your AI food ordering assistant. Tell me what you're craving, your budget, or dietary needs, and I'll search real menus and manage your cart safely.",
  timestamp: "Genie",
};

export default function Genie() {
  const {
    token,
    cart,
    refreshCart,
    updateCartQty,
    removeFromCart,
    emptyCart,
    submitOrder,
  } = useApp();
  const navigate = useNavigate();

  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([WELCOME_MESSAGE]);
  const [toolTraces, setToolTraces] = useState([]);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [placingOrder, setPlacingOrder] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [pendingPreview, setPendingPreview] = useState(null);
  const abortRef = useRef(null);

  useEffect(() => {
    let active = true;
    async function loadLatestSession() {
      if (!token) return;
      try {
        const sessions = await fetchAgentSessions(token);
        if (active && Array.isArray(sessions) && sessions.length > 0) {
          const latest = sessions[0];
          setSessionId(latest.id);
          if (Array.isArray(latest.messages) && latest.messages.length > 0) {
            setMessages(
              latest.messages.map((m) => ({
                id: m.id,
                role: m.role,
                content: m.content,
                timestamp: new Date(m.created_at).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                }),
              }))
            );
            const allTraces = latest.messages.flatMap((m) => m.tool_traces || []);
            setToolTraces(allTraces);
          }
        }
      } catch {
        // Keep welcome state if no prior sessions
      }
    }
    loadLatestSession();
    return () => {
      active = false;
      abortRef.current?.abort();
    };
  }, [token]);

  const handleNewChat = () => {
    abortRef.current?.abort();
    setSessionId(null);
    setMessages([WELCOME_MESSAGE]);
    setToolTraces([]);
    setPendingPreview(null);
    setErrorMsg("");
  };

  const handleSend = async (promptText) => {
    const text = (promptText ?? input).trim();
    if (!text || isStreaming) return;

    setErrorMsg("");
    if (!promptText) setInput("");

    const userMsgId = `user-${Date.now()}`;
    const assistantMsgId = `assistant-${Date.now() + 1}`;

    setMessages((prev) => [
      ...prev,
      { id: userMsgId, role: "user", content: text, timestamp: "Just now" },
      { id: assistantMsgId, role: "assistant", content: "", timestamp: "Streaming..." },
    ]);
    setIsStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamGenieChat({
        message: text,
        sessionId,
        token,
        signal: controller.signal,
        onEvent: (eventName, data) => {
          if (eventName === "session" && data.session_id) {
            setSessionId(data.session_id);
          } else if (eventName === "tool_start") {
            setToolTraces((prev) => [
              ...prev,
              { tool: data.tool, arguments: data.arguments, status: "running" },
            ]);
          } else if (eventName === "tool_result") {
            setToolTraces((prev) => {
              const next = [...prev];
              const idx = next.findLastIndex(
                (t) => t.tool === data.tool && t.status === "running"
              );
              if (idx >= 0) {
                next[idx] = data;
              } else {
                next.push(data);
              }
              return next;
            });
            if (data.tool === "preview_order" && data.status === "success") {
              setPendingPreview(data.result);
            } else if (
              (data.tool === "place_order" || data.tool === "add_to_cart") &&
              data.status === "success"
            ) {
              setPendingPreview(null);
            }
          } else if (eventName === "cart_updated") {
            refreshCart();
          } else if (eventName === "text_delta") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? { ...m, content: m.content + (data.delta || "") }
                  : m
              )
            );
          } else if (eventName === "done") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId ? { ...m, timestamp: "Just now" } : m
              )
            );
            refreshCart();
          } else if (eventName === "error") {
            setErrorMsg(data.detail || "Genie encountered an error.");
            setMessages((prev) =>
              prev.filter((m) => m.id !== assistantMsgId || m.content.trim() !== "")
            );
          }
        },
      });
    } catch (err) {
      if (err.name !== "AbortError") {
        setErrorMsg(err?.message || "Connection to Genie failed.");
        setMessages((prev) =>
          prev.filter((m) => m.id !== assistantMsgId || m.content.trim() !== "")
        );
      }
    } finally {
      setIsStreaming(false);
    }
  };

  const handleFormSubmit = (e) => {
    e.preventDefault();
    handleSend();
  };

  const handlePlaceOrder = async (checkoutPayload = {}) => {
    setErrorMsg("");
    setPlacingOrder(true);
    try {
      const order = await submitOrder(checkoutPayload);
      setPendingPreview(null);
      navigate("/orders", { state: { orderPlaced: true, placedOrder: order } });
    } catch (err) {
      setErrorMsg(err?.message || "Failed to place order.");
    } finally {
      setPlacingOrder(false);
    }
  };

  return (
    <div>
      <section className="genie-hero-banner">
        <div>
          <span
            className="badge"
            style={{
              background: "rgba(255, 184, 77, 0.2)",
              color: "#FFE0A3",
              marginBottom: "8px",
            }}
          >
            Gemini AI &middot; Authenticated MCP Tools
          </span>
          <h1
            style={{
              margin: 0,
              fontSize: "1.6rem",
              fontWeight: 700,
              letterSpacing: "-0.02em",
            }}
          >
            Genie AI Workspace
          </h1>
          <p
            style={{
              margin: "4px 0 0",
              fontSize: "0.92rem",
              color: "rgba(244, 247, 242, 0.88)",
            }}
          >
            Natural-language food discovery, live MCP traces, and explicit order
            confirmation.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={handleNewChat}
          disabled={isStreaming}
        >
          <PlusCircle size={15} />
          <span>New Conversation</span>
        </button>
      </section>

      {errorMsg && (
        <div className="alert-error" role="alert">
          {errorMsg}
        </div>
      )}

      <div className="genie-workspace">
        {/* Left Side: Chat + Tool Execution Trace */}
        <div className="genie-left-stack">
          <section className="genie-panel" aria-label="Genie AI assistant chat">
            <div className="genie-panel-header">
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <div
                  style={{
                    width: "36px",
                    height: "36px",
                    borderRadius: "50%",
                    background: "var(--color-forest)",
                    color: "var(--color-surface)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  <Sparkles size={18} />
                </div>
                <div>
                  <div
                    style={{
                      fontWeight: 700,
                      fontSize: "0.98rem",
                      color: "var(--color-forest)",
                    }}
                  >
                    Genie Assistant
                  </div>
                  <div
                    style={{
                      fontSize: "0.78rem",
                      color: "var(--color-text-muted)",
                    }}
                  >
                    SSE Streaming &middot; MCP Tools
                  </div>
                </div>
              </div>
              <span className="badge badge-green">
                {isStreaming ? "Streaming" : "Connected"}
              </span>
            </div>

            <div className="genie-messages">
              {messages.map((msg) => (
                <ChatMessage
                  key={msg.id}
                  role={msg.role}
                  content={msg.content || (isStreaming ? "..." : "")}
                  timestamp={msg.timestamp}
                />
              ))}

              {isStreaming && (
                <div
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "8px",
                    fontSize: "0.85rem",
                    color: "var(--color-text-muted)",
                  }}
                >
                  <Loader2 size={16} />
                  <span>Genie is working...</span>
                </div>
              )}
            </div>

            {pendingPreview && (
              <div
                style={{
                  padding: "12px 20px",
                  background: "var(--color-fresh-soft)",
                  borderTop: "1px solid var(--color-border)",
                  display: "flex",
                  flexWrap: "wrap",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: "10px",
                }}
              >
                <div style={{ fontSize: "0.85rem", color: "var(--color-forest)" }}>
                  <strong>Order Preview Ready:</strong> ₹{pendingPreview.total}{" "}
                  at {pendingPreview.restaurant_name}
                </div>
                <div style={{ display: "flex", gap: "8px" }}>
                  <button
                    type="button"
                    className="btn btn-fresh btn-sm"
                    disabled={isStreaming}
                    onClick={() => handleSend("Yes, confirm order")}
                  >
                    <CheckCircle2 size={14} />
                    <span>Confirm Order</span>
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    disabled={isStreaming}
                    onClick={() => {
                      setPendingPreview(null);
                      handleSend("No, do not place the order");
                    }}
                  >
                    <XCircle size={14} />
                    <span>Cancel</span>
                  </button>
                </div>
              </div>
            )}

            <div className="genie-prompts" aria-label="Suggested prompts">
              {SUGGESTED_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="chip"
                  onClick={() => handleSend(prompt)}
                  disabled={isStreaming}
                >
                  {prompt}
                </button>
              ))}
            </div>

            <form className="genie-input-row" onSubmit={handleFormSubmit}>
              <input
                type="text"
                className="input"
                placeholder="Ask Genie for food, dietary filters, or order help..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
                aria-label="Chat message input"
                disabled={isStreaming}
              />
              <button
                type="submit"
                className="btn btn-primary"
                disabled={!input.trim() || isStreaming}
              >
                <Send size={16} />
                <span>Send</span>
              </button>
            </form>
          </section>

          <ToolTrace traces={toolTraces} />
        </div>

        {/* Right Side: Live Cart */}
        <div>
          <LiveCart
            cart={cart}
            onUpdateQuantity={updateCartQty}
            onRemoveItem={removeFromCart}
            onClearCart={emptyCart}
            onPlaceOrder={handlePlaceOrder}
            placingOrder={placingOrder}
          />
        </div>
      </div>
    </div>
  );
}
