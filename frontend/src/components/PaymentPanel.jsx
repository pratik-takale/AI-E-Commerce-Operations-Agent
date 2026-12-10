
import { useRef, useState } from "react";
import { paymentService } from "../services/paymentService";
import { supportService } from "../services/supportService";
import { useFetch } from "../hooks/useFetch";
import { useToast } from "../context/ToastContext";
import { formatCurrency, humanize } from "../utils/format";
import ErrorMessage from "./ErrorMessage";
import Spinner from "./Spinner";
import StatusBadge from "./StatusBadge";

export default function PaymentPanel({
  orderId,
  orderStatus,
  ticket = null,
  onChanged,
}) {
  const toast = useToast();

  const {
    data,
    loading,
    error,
    reload,
  } = useFetch(
    (signal) =>
      orderId
        ? paymentService.getByOrder(orderId, signal)
        : Promise.resolve([]),
    [orderId]
  );

  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [received, setReceived] = useState(false);
  const [cashRefunded, setCashRefunded] = useState(false);
  const [restock, setRestock] = useState(false);
  const [reason, setReason] = useState("");

  const actionLock = useRef(false);

  const payments = Array.isArray(data) ? data : [];

  const isAcceptedReturn =
    ticket?.ticket_type === "return" &&
    ticket?.status === "in_progress";

  const canCompleteReturn =
    isAcceptedReturn &&
    payments.some(
      (p) => p.payment_status === "refunded"
    ) &&
    payments.every((p) =>
      ["refunded", "cancelled"].includes(
        p.payment_status
      )
    );

  async function runAction(action, message) {
    if (actionLock.current) return;

    actionLock.current = true;
    setBusy(true);
    setActionError(null);

    try {
      const result = await action();

      toast.success(result?.message || message);

      reload();
      onChanged?.();
    } catch (err) {
      setActionError(err);
      reload();
    } finally {
      actionLock.current = false;
      setBusy(false);
    }
  }

  function confirmCod(payment) {
    if (
      !window.confirm(
        "Confirm that the COD payment has been collected?"
      )
    ) return;

    return runAction(
      () => paymentService.confirmCod(payment.id),
      "COD payment confirmed."
    );
  }

  function processRefund(payment) {
    if (!received || reason.trim().length < 10) {
      setActionError(
        new Error(
          "Confirm product receipt and enter a valid refund reason."
        )
      );
      return;
    }

    const body = {
      reason: reason.trim(),
      ticket_id: ticket.id,
      product_received: true,
    };

    if (payment.payment_method === "cod") {
      if (!cashRefunded) {
        setActionError(
          new Error(
            "Confirm that the manual COD refund has been completed."
          )
        );
        return;
      }

      if (!window.confirm("Record the completed COD refund?")) {
        return;
      }

      return runAction(
        () => paymentService.refundCod(payment.id, body),
        "Manual COD refund recorded."
      );
    }

    if (payment.payment_method === "razorpay") {
      if (!window.confirm("Initiate the Razorpay test refund?")) {
        return;
      }

      return runAction(
        () => paymentService.refund(payment.id, body),
        "Refund request submitted."
      );
    }
  }

  function completeReturn() {
    if (!received || !canCompleteReturn) return;

    if (
      !window.confirm(
        restock
          ? "Complete return and restore products to inventory?"
          : "Complete return without restoring inventory?"
      )
    ) return;

    return runAction(
      () =>
        supportService.completeReturn(ticket.id, {
          product_received: true,
          restock,
        }),
      "Return completed successfully."
    );
  }

  return (
    <div className="status-box">
      <h3>
        {ticket
          ? "Return & Refund Management"
          : "Payment Details"}
      </h3>

      <ErrorMessage error={error} onRetry={reload} />
      <ErrorMessage error={actionError} />

      {loading && <Spinner />}

      {!loading && !error && payments.length === 0 && (
        <p className="alert alert-warn">
          No payment record found. This order requires
          manual review.
        </p>
      )}

      {isAcceptedReturn && payments.length > 0 && (
        <div style={{ marginBottom: 16 }}>
          <label>
            <input
              type="checkbox"
              checked={received}
              disabled={busy}
              onChange={(e) =>
                setReceived(e.target.checked)
              }
            />
            {" "}Product received and inspected
          </label>

          {payments.some(
            (p) => p.payment_status === "paid"
          ) && (
            <>
              <div style={{ marginTop: 12 }}>
                <label>Refund reason</label>

                <textarea
                  rows={3}
                  maxLength={500}
                  value={reason}
                  disabled={busy}
                  placeholder="Enter refund reason"
                  onChange={(e) =>
                    setReason(e.target.value)
                  }
                  style={{ width: "100%" }}
                />
              </div>

              {payments.some(
                (p) =>
                  p.payment_method === "cod" &&
                  p.payment_status === "paid"
              ) && (
                <label>
                  <input
                    type="checkbox"
                    checked={cashRefunded}
                    disabled={busy}
                    onChange={(e) =>
                      setCashRefunded(e.target.checked)
                    }
                  />
                  {" "}Manual COD refund completed
                </label>
              )}
            </>
          )}
        </div>
      )}

      {payments.map((payment) => (
        <div
          key={payment.id}
          style={{
            borderTop: "1px solid #e5e7eb",
            padding: "12px 0",
          }}
        >
          <dl className="details">
            <div>
              <dt>Payment ID</dt>
              <dd>#{payment.id}</dd>
            </div>

            <div>
              <dt>Method</dt>
              <dd>
                {payment.payment_method === "cod"
                  ? "Cash on Delivery"
                  : humanize(payment.payment_method)}
              </dd>
            </div>

            <div>
              <dt>Payment status</dt>
              <dd>
                <StatusBadge
                  value={payment.payment_status}
                />
              </dd>
            </div>

            <div>
              <dt>Amount</dt>
              <dd>
                <strong>
                  {formatCurrency(Number(payment.amount))}
                </strong>
              </dd>
            </div>
          </dl>

          {!ticket &&
            orderStatus === "delivered" &&
            payment.payment_method === "cod" &&
            payment.payment_status === "pending" && (
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy || loading || !!error}
                onClick={() => confirmCod(payment)}
              >
                Confirm COD Payment
              </button>
            )}

          {isAcceptedReturn &&
            payment.payment_status === "paid" &&
            ["cod", "razorpay"].includes(
              payment.payment_method
            ) && (
              <button
                type="button"
                className="btn btn-primary"
                disabled={
                  busy ||
                  loading ||
                  !!error ||
                  !received ||
                  reason.trim().length < 10 ||
                  (
                    payment.payment_method === "cod" &&
                    !cashRefunded
                  )
                }
                onClick={() => processRefund(payment)}
              >
                {payment.payment_method === "cod"
                  ? "Record COD Refund"
                  : "Process Razorpay Refund"}
              </button>
            )}

          {payment.payment_method === "razorpay" &&
            payment.payment_status === "refund_pending" && (
              payment.razorpay_refund_id ? (
                <button
                  type="button"
                  className="btn"
                  disabled={busy || loading || !!error}
                  onClick={() =>
                    runAction(
                      () =>
                        paymentService.refreshRefund(
                          payment.id
                        ),
                      "Refund status checked."
                    )
                  }
                >
                  Refresh Refund Status
                </button>
              ) : (
                <p className="alert alert-warn">
                  Refund requires manual gateway reconciliation.
                  Do not retry the refund.
                </p>
              )
            )}
        </div>
      ))}

      {canCompleteReturn && (
        <div style={{ marginTop: 16 }}>
          <p className="alert alert-info">
            Refund completed. You can now resolve
            the return request.
          </p>

          <label>
            <input
              type="checkbox"
              checked={restock}
              disabled={busy}
              onChange={(e) =>
                setRestock(e.target.checked)
              }
            />
            {" "}Restore resellable products to inventory
          </label>

          <div style={{ marginTop: 12 }}>
            <button
              type="button"
              className="btn btn-primary"
              disabled={
                busy || loading || !!error || !received
              }
              onClick={completeReturn}
            >
              Complete Return
            </button>
          </div>
        </div>
      )}

      {busy && (
        <p className="muted">Processing request...</p>
      )}
    </div>
  );
}

