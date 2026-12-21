import { Fragment } from "react";
import { Sparkles, User } from "lucide-react";

function renderInlineMarkdown(text) {
  const parts = String(text).split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={idx}
          style={{
            fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
            fontSize: "0.84em",
            padding: "1px 5px",
            borderRadius: "4px",
            background: "rgba(18, 61, 45, 0.08)",
          }}
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <Fragment key={idx}>{part}</Fragment>;
  });
}

function renderFormattedContent(content) {
  const lines = String(content).split("\n");
  return lines.map((line, idx) => (
    <Fragment key={idx}>
      {renderInlineMarkdown(line)}
      {idx < lines.length - 1 && <br />}
    </Fragment>
  ));
}

export default function ChatMessage({ role, content, timestamp }) {
  const isUser = role === "user";

  return (
    <div className={`chat-message ${isUser ? "user" : "assistant"}`}>
      <div className={`chat-avatar ${isUser ? "user" : "assistant"}`}>
        {isUser ? <User size={16} /> : <Sparkles size={16} />}
      </div>
      <div>
        <div className="chat-bubble">
          {isUser ? content : renderFormattedContent(content)}
        </div>
        {timestamp && (
          <div
            style={{
              fontSize: "0.72rem",
              color: "var(--color-text-muted)",
              marginTop: "4px",
              textAlign: isUser ? "right" : "left",
            }}
          >
            {timestamp}
          </div>
        )}
      </div>
    </div>
  );
}
