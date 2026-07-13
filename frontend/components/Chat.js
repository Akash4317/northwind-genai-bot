"use client";
import { useEffect, useRef, useState } from "react";
import UploadButton from "./UploadButton";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function ToolTrace({ trace }) {
  if (trace.tool === "rag_search") {
    return (
      <div className="trace">
        <span className="trace-badge rag">RAG · vector search</span>
        <div className="trace-detail">
          query: "{trace.input}"
          {(trace.citations || []).map((c, i) => (
            <div className="cite" key={i}>
              <b>{c.source}</b> — {c.snippet}
            </div>
          ))}
        </div>
      </div>
    );
  }
  if (trace.tool === "structured_query") {
    return (
      <div className="trace">
        <span className="trace-badge sql">Mongo · text-to-query</span>
        <div className="trace-detail">
          question: "{trace.input}"
          {"\n"}
          {trace.pipeline ? trace.pipeline : "(no query generated)"}
          {"\n"}
          rows returned: {trace.row_count ?? 0}
        </div>
      </div>
    );
  }
  return null;
}

export default function Chat() {
  const [messages, setMessages] = useState([]); // {role, content, traces?}
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function sendMessage() {
    const text = input.trim();
    if (!text || streaming) return;
    setInput("");
    const history = messages.map((m) => ({ role: m.role, content: m.content }));
    const nextMessages = [...messages, { role: "user", content: text }, { role: "assistant", content: "", traces: [] }];
    setMessages(nextMessages);
    setStreaming(true);

    try {
      const res = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, history }),
      });
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop();
        for (const part of parts) {
          const line = part.trim();
          if (!line.startsWith("data:")) continue;
          const event = JSON.parse(line.slice(5).trim());
          applyEvent(event);
        }
      }
    } catch (err) {
      applyEvent({ type: "error", message: String(err) });
    } finally {
      setStreaming(false);
    }
  }

  function applyEvent(event) {
    setMessages((prev) => {
      const copy = [...prev];
      const last = copy[copy.length - 1];
      if (event.type === "tool") {
        last.traces = [...(last.traces || []), event];
      } else if (event.type === "token") {
        last.content += event.content;
      } else if (event.type === "error") {
        last.content += `\n[error: ${event.message}]`;
      }
      copy[copy.length - 1] = { ...last };
      return copy;
    });
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  }

  return (
    <div className="shell">
      <div className="header">
        <h1>Northwind Gadgets — Support Agent</h1>
        <span className="tag">RAG + text-to-SQL</span>
      </div>

      <div className="messages">
        {messages.length === 0 && (
          <div className="hint">
            Try <code>What's the return window?</code> or{" "}
            <code>How many orders are pending?</code> or{" "}
            <code>Our policy allows 30-day returns; did order ORD-1013 qualify?</code>
          </div>
        )}
        {messages.map((m, i) =>
          m.role === "user" ? (
            <div className="msg user" key={i}>
              {m.content}
            </div>
          ) : (
            <div key={i} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {(m.traces || []).map((t, j) => (
                <ToolTrace trace={t} key={j} />
              ))}
              {m.content && <div className="msg assistant">{m.content}</div>}
            </div>
          )
        )}
        <div ref={bottomRef} />
      </div>

      <div className="composer">
        <UploadButton onUploaded={(res) => console.log("uploaded", res)} />
        <textarea
          placeholder="Ask about an order or a policy…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          rows={1}
        />
        <button className="send" onClick={sendMessage} disabled={streaming}>
          {streaming ? "…" : "Send"}
        </button>
      </div>
    </div>
  );
}
