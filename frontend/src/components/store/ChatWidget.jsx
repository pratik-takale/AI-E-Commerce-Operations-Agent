import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { useStoreUi } from "../../context/StoreUiContext";
import { chatService } from "../../services/chatService";
import ChatProductCard from "./ChatProductCard";
import ChatOrderCard from "./ChatOrderCard";
const SUGGESTIONS = [
  "Show me phones under 20000",
  "Which one is cheapest?",
  "Do you have power banks?",
  "What is your return policy?",
];

const AGENT_NAMES = {
  product: "Product Agent",
  inventory: "Inventory Agent",
  order: "Order Agent",
  support: "Support Agent",
  orchestrator: "TechNest AI",
};
function getRecommendedProducts(steps = []) {
  const products = new Map();

  for (const step of steps) {
    if (
      step.agent !== "product" ||
      step.intent !== "product_search" ||
      step.status !== "success"
    ) {
      continue;
    }

    const items = step.data?.items;

    if (!Array.isArray(items)) continue;

    for (const item of items) {
      if (
        Number.isInteger(item.id) &&
        item.id > 0 &&
        typeof item.name === "string" &&
        item.price != null &&
        Number.isFinite(Number(item.price))
      ) {
        products.set(item.id, item);
      }
    }
  }

  return Array.from(products.values()).slice(0, 5);
}
function getTrackedOrders(steps = []) {
  const orders = new Map();

  for (const step of steps) {
    if (
      step.agent !== "order" ||
      step.intent !== "order_track" ||
      step.status !== "success"
    ) {
      continue;
    }

    const data = step.data;

    if (!data) continue;

    // Recent orders list.
    if (Array.isArray(data.orders)) {
      for (const order of data.orders) {
        if (
          Number.isInteger(order.order_id) &&
          order.order_id > 0
        ) {
          orders.set(order.order_id, {
            ...order,
            detailed: false,
          });
        }
      }
    }

    // Specific order details.
    if (
      Number.isInteger(data.order_id) &&
      data.order_id > 0 &&
      data.status
    ) {
      orders.set(data.order_id, {
        ...data,
        detailed: true,
      });
    }
  }

  return Array.from(orders.values()).slice(0, 5);
}
function RecommendedProducts({ steps }) {
  const products = getRecommendedProducts(steps);

  if (products.length === 0) return null;

  return (
    <div className="ai-product-list">
      <div className="ai-product-list-title">
        Explore products
      </div>

      {products.map((item) => (
        <ChatProductCard
          key={item.id}
          item={item}
        />
      ))}
    </div>
  );
}
function TrackedOrders({
  steps,
  onTrack,
  disabled,
}) {
  const orders = getTrackedOrders(steps);

  if (orders.length === 0) return null;

  return (
    <div className="ai-order-list">
      <div className="ai-order-section-title">
        {orders.length === 1 && orders[0].detailed
          ? "Order Details"
          : "Your Recent Orders"}
      </div>

      {orders.map((order) => (
        <ChatOrderCard
          key={order.order_id}
          order={order}
          detailed={order.detailed}
          onTrack={onTrack}
          disabled={disabled}
        />
      ))}
    </div>
  );
}
function FormattedMessage({ content }) {
  const blocks = String(content || "")
    .trim()
    .split(/\n\s*\n/);

  return (
    <div className="ai-message-content">
      {blocks.map((block, index) => (
        <div className="ai-message-block" key={index}>
          {block.split("\n").map((line, lineIndex) => {
            const value = line.trim();

            if (!value) return null;

            if (value.startsWith("- ")) {
              return (
                <div className="ai-message-list-item" key={lineIndex}>
                  <span className="ai-list-dot">•</span>
                  <span>{value.slice(2)}</span>
                </div>
              );
            }

            const isHeading =
              value.endsWith(":") ||
              /^Order #\d+$/i.test(value);

            return (
              <div
                key={lineIndex}
                className={
                  isHeading
                    ? "ai-message-heading"
                    : "ai-message-line"
                }
              >
                {value.split(/(₹[\d,]+(?:\.\d+)?)/g).map(
                  (part, partIndex) =>
                    part.startsWith("₹") ? (
                      <strong
                        className="ai-highlight-price"
                        key={partIndex}
                      >
                        {part}
                      </strong>
                    ) : (
                      part
                    )
                )}
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}

export default function ChatWidget() {
  const { user } = useAuth();

  const {
    chatOpen,
    openChat,
    closeChat,
    pending,
  } = useStoreUi();

  const navigate = useNavigate();

  const storageKey = user
    ? `store_chat_${user.id}`
    : null;

  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  const [needsConfirmation, setNeedsConfirmation] =
    useState(false);

  const seq = useRef(0);
  const bottomRef = useRef(null);
  const sendRef = useRef(null);
  const busyRef = useRef(false);
  const ownerRef = useRef(storageKey);

  ownerRef.current = storageKey;

  // Restore the current user's last conversation.
  useEffect(() => {
    seq.current += 1;
    const mine = seq.current;

    busyRef.current = false;

    setSending(false);
    setMessages([]);
    setSessionId(null);
    setNeedsConfirmation(false);
    setInput("");

    if (!storageKey) return;

    const saved = sessionStorage.getItem(storageKey);

    if (!saved) return;

    chatService
      .messages(saved, { limit: 30 })
      .then((data) => {
        if (seq.current !== mine) return;

        setSessionId(saved);

        setMessages(
          data.messages.map((m) => ({
            key: `m-${m.id}`,
            role: m.role,
            content: m.content,
            agent: m.agent_used,
            steps: [],
          }))
        );
      })
      .catch(() => {
        if (seq.current === mine) {
          sessionStorage.removeItem(storageKey);
        }
      });
  }, [storageKey]);

  // Automatically scroll to the latest message.
  useEffect(() => {
    bottomRef.current?.scrollIntoView({
      block: "end",
    });
  }, [messages, sending, chatOpen]);

  const send = useCallback(
    async (text) => {
      const message = text.trim();

      if (!message || busyRef.current || !user) {
        return;
      }

      busyRef.current = true;

      const requestId = ++seq.current;
      const requestOwner = storageKey;

      setInput("");
      setNeedsConfirmation(false);

      setMessages((list) => [
        ...list,
        {
          key: `u-${requestId}`,
          role: "user",
          content: message,
        },
      ]);

      setSending(true);

      try {
        const reply = await chatService.send(
          sessionId,
          message
        );

        if (
          seq.current !== requestId ||
          ownerRef.current !== requestOwner
        ) {
          return;
        }

        setSessionId(reply.session_id);

        sessionStorage.setItem(
          storageKey,
          reply.session_id
        );

        setNeedsConfirmation(
          reply.requires_confirmation
        );

        setMessages((list) => [
          ...list,
          {
            key: `a-${requestId}`,
            role: "assistant",
            content: reply.reply,
            agent: reply.agent_used,

            // Preserve structured backend data.
            steps: reply.steps || [],
            intents: reply.intents || [],
          },
        ]);
      } catch (err) {
        if (
          seq.current !== requestId ||
          ownerRef.current !== requestOwner
        ) {
          return;
        }

        setMessages((list) => [
          ...list,
          {
            key: `e-${requestId}`,
            role: "assistant",
            content:
              err.message ||
              "Something went wrong. Please try again.",
            failed: true,
          },
        ]);

        if (
          err.code === "CONVERSATION_NOT_FOUND"
        ) {
          setSessionId(null);
          sessionStorage.removeItem(storageKey);
        }
      } finally {
        if (
          seq.current === requestId &&
          ownerRef.current === requestOwner
        ) {
          busyRef.current = false;
          setSending(false);
        }
      }
    },
    [user, sessionId, storageKey]
  );

  sendRef.current = send;

  // A product page can send a message to the widget.
  useEffect(() => {
    if (pending && user) {
      sendRef.current(pending.text);
    }

    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pending?.id]);

  function newChat() {
    if (busyRef.current) return;

    seq.current += 1;

    if (storageKey) {
      sessionStorage.removeItem(storageKey);
    }

    setSessionId(null);
    setMessages([]);
    setInput("");
    setNeedsConfirmation(false);
  }

  function onKeyDown(event) {
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing
    ) {
      event.preventDefault();
      send(input);
    }
  }

  if (!chatOpen) {
  return (
    <button
      type="button"
      className="chat-fab tn-chat-fab"
      onClick={() => openChat()}
      aria-label="Open TechNest AI Assistant"
    >
      <span className="tn-fab-icon" aria-hidden="true">
        ✦
      </span>

      <span className="tn-fab-text">
        <strong>Ask AI</strong>
        <small>Shopping Assistant</small>
      </span>
    </button>
  );
}
  return (
    <section
      className="chat-widget technest-chat"
      role="dialog"
      aria-label="TechNest AI Assistant"
    >
      <header className="chat-widget-head">
        <div className="ai-header-brand">
          <div className="ai-header-logo">✦</div>

          <div>
            <strong>TechNest AI Assistant</strong>

            <div className="ai-header-subtitle">
              Smart Shopping Assistant
            </div>
          </div>
        </div>

        <div className="ai-header-actions">
          {user && (
            <button
              type="button"
              className="ai-header-button"
              onClick={newChat}
              disabled={sending}
            >
              + New
            </button>
          )}

          <button
            type="button"
            className="ai-close-button"
            aria-label="Close assistant"
            onClick={closeChat}
          >
            ×
          </button>
        </div>
      </header>

      {!user ? (
        <div className="chat-widget-body center">
          <div className="ai-welcome-logo">✦</div>

          <h3>Welcome to TechNest</h3>

          <p>
            Sign in to discover products, check stock
            and manage your orders.
          </p>

          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              closeChat();
              navigate("/login");
            }}
          >
            Sign in
          </button>
        </div>
      ) : (
        <>
          <div
            className="chat-widget-body"
            aria-live="polite"
          >
            {messages.length === 0 && (
              <div className="ai-welcome">
                <div className="ai-welcome-logo">
                  ✦
                </div>

                <h3>How can I help you today?</h3>

                <p>
                  Discover products, compare prices,
                  check availability and track your
                  orders.
                </p>

                <div className="ai-suggestions-title">
                  Try asking
                </div>

                <div className="ai-suggestions">
                  {SUGGESTIONS.map((s) => (
                    <button
                      type="button"
                      key={s}
                      className="ai-suggestion"
                      onClick={() => send(s)}
                      disabled={sending}
                    >
                      {s}
                      <span>›</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => (
              <div
                key={m.key}
                className={`bubble-row ${m.role}`}
              >
                {m.role === "assistant" && (
                  <div
                    className="ai-avatar"
                    aria-hidden="true"
                  >
                    ✦
                  </div>
                )}

                <div
                  className={
                    m.failed
                      ? "bubble failed"
                      : `bubble ${m.role}`
                  }
                >
                  {m.role === "assistant" &&
                  !m.failed ? (
                    <>
                <>
  <FormattedMessage content={m.content} />

  <RecommendedProducts
    steps={m.steps || []}
  />

  <TrackedOrders
    steps={m.steps || []}
    disabled={sending || needsConfirmation}
    onTrack={(orderId) =>
      send(`Track order #${orderId}`)
    }
  />
</>
</>
                  ) : (
                    <div className="pre">
                      {m.content}
                    </div>
                  )}

                  {m.role === "assistant" &&
                    m.agent && (
                      <div className="ai-agent-label">
                        {AGENT_NAMES[m.agent] ||
                          m.agent}
                      </div>
                    )}
                </div>
              </div>
            ))}

            {sending && (
              <div className="bubble-row assistant">
                <div className="ai-avatar">✦</div>

                <div className="ai-thinking">
                  <div className="typing">
                    <span />
                    <span />
                    <span />
                  </div>

                  <small>Thinking...</small>
                </div>
              </div>
            )}

            <div ref={bottomRef} />
          </div>

          {needsConfirmation && (
            <div className="confirm-bar">
              <span>
                Please confirm your request
              </span>

              <button
                type="button"
                className="btn btn-small btn-primary"
                onClick={() => send("confirm")}
                disabled={sending}
              >
                Confirm
              </button>

              <button
                type="button"
                className="btn btn-small"
                onClick={() => send("no")}
                disabled={sending}
              >
                Cancel
              </button>
            </div>
          )}

          <form
            className="chat-input ai-input-form"
            onSubmit={(e) => {
              e.preventDefault();
              send(input);
            }}
          >
            <textarea
              rows={2}
              maxLength={1000}
              value={input}
              placeholder="Ask TechNest anything..."
              onChange={(e) =>
                setInput(e.target.value)
              }
              onKeyDown={onKeyDown}
              aria-label="Message"
            />

            <button
              type="submit"
              className="ai-send-button"
              disabled={sending || !input.trim()}
              aria-label="Send message"
            >
              ↑
            </button>
          </form>

          <div className="ai-footer-note">
            AI-powered shopping assistance
          </div>
        </>
      )}
    </section>
  );
}