import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { useStoreUi } from "../../context/StoreUiContext";
import { chatService } from "../../services/chatService";

const SUGGESTIONS = [
  "Show me phones under 20000",
  "Which one is cheapest?",
  "Do you have power banks?",
  "What is your return policy?",
];

export default function ChatWidget() {
  const { user } = useAuth();
  const { chatOpen, openChat, closeChat, pending } = useStoreUi();
  const navigate = useNavigate();
  const storageKey = user ? `store_chat_${user.id}` : null;

  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [needsConfirmation, setNeedsConfirmation] = useState(false);
  const seq = useRef(0);          // cancels an older history load when a newer action starts
  const bottomRef = useRef(null);
  const sendRef = useRef(null);

  // Restore this user's last conversation (kept per browser tab)
  useEffect(() => {
    seq.current += 1;
    const mine = seq.current;
    setMessages([]);
    setSessionId(null);
    setNeedsConfirmation(false);
    if (!storageKey) return;
    const saved = sessionStorage.getItem(storageKey);
    if (!saved) return;
    chatService
      .messages(saved, { limit: 30 })
      .then((data) => {
        if (seq.current !== mine) return;
        setSessionId(saved);
        setMessages(data.messages.map((m) => ({ key: `m-${m.id}`, role: m.role, content: m.content, agent: m.agent_used })));
      })
      .catch(() => sessionStorage.removeItem(storageKey));
  }, [storageKey]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [messages, sending, chatOpen]);

  const send = useCallback(
    async (text) => {
      const message = text.trim();
      if (!message || sending || !user) return;
      seq.current += 1;
      setInput("");
      setNeedsConfirmation(false);
      setMessages((list) => [...list, { key: `u-${Date.now()}`, role: "user", content: message }]);
      setSending(true);
      try {
        const reply = await chatService.send(sessionId, message);
        setSessionId(reply.session_id);
        sessionStorage.setItem(storageKey, reply.session_id);
        setNeedsConfirmation(reply.requires_confirmation);
        setMessages((list) => [
          ...list,
          { key: `a-${Date.now()}`, role: "assistant", content: reply.reply, agent: reply.agent_used },
        ]);
      } catch (err) {
        setMessages((list) => [...list, { key: `e-${Date.now()}`, role: "assistant", content: err.message, failed: true }]);
        if (err.code === "CONVERSATION_NOT_FOUND") {
          setSessionId(null);
          sessionStorage.removeItem(storageKey);
        }
      } finally {
        setSending(false);
      }
    },
    [sending, user, sessionId, storageKey]
  );
  sendRef.current = send;

  // A product page can ask the widget to send a message
  useEffect(() => {
    if (pending && user) sendRef.current(pending.text);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pending?.id]);

  function newChat() {
    seq.current += 1;
    if (storageKey) sessionStorage.removeItem(storageKey);
    setSessionId(null);
    setMessages([]);
    setNeedsConfirmation(false);
  }

  function onKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send(input);
    }
  }

  if (!chatOpen) {
    return (
      <button type="button" className="chat-fab" onClick={() => openChat()} aria-label="Open shopping assistant">
        Ask AI
      </button>
    );
  }

  return (
    <section className="chat-widget" role="dialog" aria-label="Shopping assistant">
      <header className="chat-widget-head">
        <strong>Shopping assistant</strong>
        <span>
          {user && <button type="button" className="btn btn-small" onClick={newChat} disabled={sending}>New chat</button>}{" "}
          <button type="button" className="icon-btn" aria-label="Close assistant" onClick={closeChat}>x</button>
        </span>
      </header>

      {!user ? (
        <div className="chat-widget-body center">
          <p>Sign in to ask the assistant about products, stock and your orders.</p>
          <button type="button" className="btn btn-primary" onClick={() => { closeChat(); navigate("/login"); }}>Sign in</button>
        </div>
      ) : (
        <>
          <div className="chat-widget-body" aria-live="polite">
            {messages.length === 0 && (
              <div className="chat-empty">
                <p className="muted">Ask me to find products, check stock, place or track an order.</p>
                <div className="chips">
                  {SUGGESTIONS.map((s) => (
                    <button type="button" key={s} className="chip" onClick={() => send(s)} disabled={sending}>{s}</button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((m) => (
              <div key={m.key} className={`bubble-row ${m.role}`}>
                <div className={m.failed ? "bubble failed" : `bubble ${m.role}`}>
                  {/* Plain text only: React escapes it, so agent output cannot inject HTML */}
                  <div className="pre">{m.content}</div>
                  {m.role === "assistant" && m.agent && <div className="bubble-meta">via {m.agent}</div>}
                </div>
              </div>
            ))}
            {sending && (
              <div className="bubble-row assistant">
                <div className="bubble assistant typing"><span /><span /><span /></div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {needsConfirmation && (
            <div className="confirm-bar">
              <span>Waiting for your confirmation</span>
              <button type="button" className="btn btn-small btn-primary" onClick={() => send("confirm")} disabled={sending}>Confirm</button>
              <button type="button" className="btn btn-small" onClick={() => send("no")} disabled={sending}>No</button>
            </div>
          )}

          <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send(input); }}>
            <textarea
              rows={2}
              maxLength={1000}
              value={input}
              placeholder="Type a message"
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              aria-label="Message"
            />
            <button type="submit" className="btn btn-primary" disabled={sending || !input.trim()}>Send</button>
          </form>
        </>
      )}
    </section>
  );
}
