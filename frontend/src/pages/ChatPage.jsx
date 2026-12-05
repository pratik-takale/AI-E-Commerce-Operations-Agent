import { useCallback, useEffect, useRef, useState } from "react";
import ConfirmDialog from "../components/ConfirmDialog";
import ErrorMessage from "../components/ErrorMessage";
import PageHeader from "../components/PageHeader";
import { useToast } from "../context/ToastContext";
import { useFetch } from "../hooks/useFetch";
import { chatService } from "../services/chatService";
import { formatDate } from "../utils/format";

const SUGGESTIONS = ["Show me laptops", "Is iPhone 16 in stock?", "Track order #1", "What is your return policy?"];
const MAX_LENGTH = 1000;

const fromHistory = (m) => ({ key: `m-${m.id}`, id: m.id, role: m.role, content: m.content, agent: m.agent_used });

export default function ChatPage() {
  const toast = useToast();
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [hasMore, setHasMore] = useState(false);
  const [nextBefore, setNextBefore] = useState(null);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [loadingConversation, setLoadingConversation] = useState(false);
  const [needsConfirmation, setNeedsConfirmation] = useState(false);
  const [historyError, setHistoryError] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const bottomRef = useRef(null);
  const loadSeq = useRef(0);

  const conversations = useFetch((signal) => chatService.conversations({ page: 1, page_size: 30 }, signal), []);

  // Keep the newest message in view
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, sending]);

  const startNewChat = useCallback(() => {
    loadSeq.current += 1;
    setSessionId(null);
    setMessages([]);
    setHasMore(false);
    setNextBefore(null);
    setNeedsConfirmation(false);
    setHistoryError(null);
  }, []);

  async function openConversation(id) {
    if (sending || id === sessionId) return;
    const seq = ++loadSeq.current;
    setLoadingConversation(true);
    setHistoryError(null);
    setNeedsConfirmation(false);
    try {
      const data = await chatService.messages(id, { limit: 50 });
      if (seq !== loadSeq.current) return; // a newer click won
      setSessionId(id);
      setMessages(data.messages.map(fromHistory));
      setHasMore(data.has_more);
      setNextBefore(data.next_before_id);
    } catch (err) {
      if (seq === loadSeq.current) setHistoryError(err);
    } finally {
      if (seq === loadSeq.current) setLoadingConversation(false);
    }
  }

  async function loadOlder() {
    try {
      const data = await chatService.messages(sessionId, { limit: 50, before_id: nextBefore });
      setMessages((list) => [...data.messages.map(fromHistory), ...list]);
      setHasMore(data.has_more);
      setNextBefore(data.next_before_id);
    } catch (err) {
      toast.error(err.message);
    }
  }

  async function send(text) {
    const message = text.trim();
    if (!message || sending) return;
    setInput("");
    setNeedsConfirmation(false);
    setMessages((list) => [...list, { key: `u-${Date.now()}`, role: "user", content: message }]);
    setSending(true);
    try {
      const reply = await chatService.send(sessionId, message);
      setSessionId(reply.session_id);
      setNeedsConfirmation(reply.requires_confirmation);
      setMessages((list) => [
        ...list,
        { key: `a-${Date.now()}`, role: "assistant", content: reply.reply, agent: reply.agent_used, notes: reply.notes },
      ]);
      conversations.reload();
    } catch (err) {
      setMessages((list) => [...list, { key: `e-${Date.now()}`, role: "assistant", content: err.message, failed: true }]);
      if (err.code === "CONVERSATION_NOT_FOUND") setSessionId(null);
    } finally {
      setSending(false);
    }
  }

  async function confirmDelete() {
    try {
      await chatService.remove(deleting.session_id);
      if (deleting.session_id === sessionId) startNewChat();
      toast.success("Conversation deleted");
      setDeleting(null);
      conversations.reload();
    } catch (err) {
      toast.error(err.message);
      setDeleting(null);
    }
  }

  function onKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send(input);
    }
  }

  const list = conversations.data?.items || [];

  return (
    <>
      <PageHeader title="AI Chat" subtitle="Talk to the agents. Admin accounts can search products, check stock and track orders." />
      <div className="chat-layout">
        <aside className="card chat-list">
          <button type="button" className="btn btn-primary btn-block" onClick={startNewChat} disabled={sending}>New chat</button>
          <ErrorMessage error={conversations.error} onRetry={conversations.reload} />
          <ul>
            {list.map((c) => (
              <li key={c.session_id} className={c.session_id === sessionId ? "active" : undefined}>
                <button type="button" className="chat-item" onClick={() => openConversation(c.session_id)} disabled={sending}>
                  <span className="chat-item-title">{c.title || "New chat"}</span>
                  <span className="muted small">{formatDate(c.updated_at)}</span>
                </button>
                <button type="button" className="icon-btn" aria-label="Delete conversation" onClick={() => setDeleting(c)}>x</button>
              </li>
            ))}
            {!conversations.loading && list.length === 0 && <li className="muted small pad">No conversations yet</li>}
          </ul>
        </aside>

        <section className="card chat-panel">
          <div className="chat-messages" aria-live="polite">
            <ErrorMessage error={historyError} />
            {loadingConversation && <p className="muted">Loading conversation...</p>}
            {hasMore && <button type="button" className="btn btn-small" onClick={loadOlder}>Load older messages</button>}

            {messages.length === 0 && !loadingConversation && (
              <div className="chat-empty">
                <p className="muted">Ask something to get started:</p>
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
                  {/* React escapes the text, so agent output can never inject HTML */}
                  <div className="pre">{m.content}</div>
                  {m.role === "assistant" && m.agent && <div className="bubble-meta">via {m.agent}</div>}
                  {m.notes?.length > 0 && <div className="bubble-meta">{m.notes.join(" ")}</div>}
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
              <span>The assistant is waiting for your confirmation.</span>
              <button type="button" className="btn btn-small btn-primary" onClick={() => send("confirm")} disabled={sending}>Confirm</button>
              <button type="button" className="btn btn-small" onClick={() => send("no")} disabled={sending}>No</button>
            </div>
          )}

          <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send(input); }}>
            <textarea
              rows={2}
              value={input}
              maxLength={MAX_LENGTH}
              placeholder="Type a message. Enter to send, Shift+Enter for a new line."
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              aria-label="Message"
            />
            <button type="submit" className="btn btn-primary" disabled={sending || !input.trim()}>Send</button>
          </form>
        </section>
      </div>

      {deleting && (
        <ConfirmDialog
          title="Delete conversation"
          message="This permanently deletes the conversation and its messages."
          confirmLabel="Delete"
          danger
          onConfirm={confirmDelete}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  );
}