import StatusBadge from "../StatusBadge";
import ErrorMessage from "../ErrorMessage";
import Spinner from "../Spinner";
import { formatCurrency, formatDate } from "../../utils/format";

export default function OrderPaymentStatus({
  payments,
  loading,
  error,
  reload,
}) {
  return (
    <section className="tn-payment-section">
      <div className="tn-payment-heading">
        <h3>Payment & Refund Details</h3>

        <button
          type="button"
          className="btn"
          onClick={reload}
          disabled={loading}
        >
          Refresh
        </button>
      </div>

      <ErrorMessage error={error} onRetry={reload} />

      {loading && <Spinner />}

      {!loading && !error && payments?.length === 0 && (
        <p className="muted">
          No payment record available for this order.
        </p>
      )}

      {!error && payments?.map((payment) => (
        <div
          className="tn-payment-card"
          key={payment.payment_id}
        >
          <dl className="details">
            <div>
              <dt>Payment ID</dt>
              <dd>#{payment.payment_id}</dd>
            </div>

            <div>
              <dt>Payment Method</dt>
              <dd>
                {payment.payment_method === "cod"
                  ? "Cash on Delivery"
                  : payment.payment_method === "razorpay"
                    ? "Razorpay (Test Mode)"
                    : payment.payment_method}
              </dd>
            </div>

            <div>
              <dt>Payment Amount</dt>
              <dd>
                <strong>
                  {formatCurrency(payment.amount)}
                </strong>
              </dd>
            </div>

            <div>
              <dt>Payment Status</dt>
              <dd>
                <StatusBadge
                  value={payment.payment_status}
                />
              </dd>
            </div>

            {payment.paid_at && (
              <div>
                <dt>Paid On</dt>
                <dd>{formatDate(payment.paid_at)}</dd>
              </div>
            )}

            {payment.refunded_at && (
              <div>
                <dt>Refunded On</dt>
                <dd>
                  {formatDate(payment.refunded_at)}
                </dd>
              </div>
            )}
          </dl>

          {payment.payment_status === "refund_pending" && (
            <div className="tn-refund-pending">
              Your refund is being processed.
            </div>
          )}

          {payment.payment_status === "refunded" && (
            <div className="tn-refund-success">
              ✓ Refund completed:{" "}
              <strong>
                {formatCurrency(payment.amount)}
              </strong>
            </div>
          )}
        </div>
      ))}
    </section>
  );
}