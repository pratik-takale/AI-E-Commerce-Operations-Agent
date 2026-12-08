const STATUS_LABELS = {
  pending: "Pending",
  confirmed: "Confirmed",
  processing: "Processing",
  shipped: "Shipped",
  delivered: "Delivered",
  cancelled: "Cancelled",
};

const TRACKING_STEPS = [
  { key: "pending", label: "Order Received" },
  { key: "confirmed", label: "Confirmed" },
  { key: "processing", label: "Processing" },
  { key: "shipped", label: "Shipped" },
  { key: "delivered", label: "Delivered" },
];

function formatPrice(value) {
  if (value == null || !Number.isFinite(Number(value))) {
    return "Unavailable";
  }

  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));
}

function formatDate(value) {
  if (!value) return "";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "";

  return date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    timeZone: "Asia/Kolkata",
  });
}

function OrderTimeline({ status }) {
  if (status === "cancelled") {
    return (
      <div className="ai-order-cancelled">
        This order has been cancelled.
      </div>
    );
  }

  const currentIndex = TRACKING_STEPS.findIndex(
    (step) => step.key === status
  );

  if (currentIndex === -1) return null;

  return (
    <div className="ai-order-timeline">
      <div className="ai-order-section-title">
        Order Progress
      </div>

      {TRACKING_STEPS.map((step, index) => (
        <div
          key={step.key}
          className={`ai-timeline-step ${
            index <= currentIndex ? "completed" : ""
          } ${index === currentIndex ? "current" : ""}`}
        >
          <span className="ai-timeline-dot">
            {index <= currentIndex ? "✓" : ""}
          </span>

          <span>{step.label}</span>

          {index === currentIndex && (
            <small>Current</small>
          )}
        </div>
      ))}
    </div>
  );
}

export default function ChatOrderCard({
  order,
  detailed = false,
  onTrack,
  disabled = false,
}) {
  const status = String(
    order.status || "unknown"
  ).toLowerCase();

  const statusLabel =
    STATUS_LABELS[status] || "Unknown";

  const placedOn = formatDate(order.placed_on);

  return (
    <article className="ai-order-card">
      <div className="ai-order-header">
        <div
          className="ai-order-icon"
          aria-hidden="true"
        >
          ▣
        </div>

        <div className="ai-order-info">
          <strong>Order #{order.order_id}</strong>

          {order.item_count != null && (
            <span className="ai-order-caption">
              {order.item_count}{" "}
              {Number(order.item_count) === 1
                ? "item"
                : "items"}
            </span>
          )}

          {placedOn && (
            <span className="ai-order-caption">
              Placed on {placedOn}
            </span>
          )}
        </div>

        <span
          className={`ai-order-status status-${status}`}
        >
          {statusLabel}
        </span>
      </div>

      <div className="ai-order-total">
        <span>Total amount</span>

        <strong>
          {formatPrice(order.total_amount)}
        </strong>
      </div>

      {detailed &&
        Array.isArray(order.items) &&
        order.items.length > 0 && (
          <div className="ai-order-items">
            <div className="ai-order-section-title">
              Ordered Products
            </div>

            {order.items.map((item, index) => (
              <div
                className="ai-order-item"
                key={index}
              >
                <span>{item.product_name}</span>

                <strong>× {item.quantity}</strong>
              </div>
            ))}
          </div>
        )}

      {detailed ? (
        <OrderTimeline status={status} />
      ) : (
        <button
          type="button"
          className="ai-track-order"
          disabled={disabled}
          onClick={() => onTrack(order.order_id)}
        >
          Track Order →
        </button>
      )}
    </article>
  );
}