import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import DataTable from "../../components/DataTable";
import ErrorMessage from "../../components/ErrorMessage";
import FormField from "../../components/FormField";
import Modal from "../../components/Modal";
import Pagination from "../../components/Pagination";
import Spinner from "../../components/Spinner";
import StatusBadge from "../../components/StatusBadge";
import { useToast } from "../../context/ToastContext";
import { useFetch } from "../../hooks/useFetch";
import { orderService } from "../../services/orderService";
import { formatCurrency, formatDate } from "../../utils/format";
import { request } from "../../services/api";
import OrderPaymentStatus from "../../components/store/OrderPaymentStatus";
import { paymentService } from "../../services/paymentService";
import { supportService } from "../../services/supportService";
function OrderDetail({ orderId, onClose, onChanged }) {
  const toast = useToast();

  const {
    data: order,
    loading,
    error,
    reload,
  } = useFetch(
    (signal) => orderService.get(orderId, signal),
    [orderId]
  );

  const [showCancel, setShowCancel] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState(null);

  const [showReturn, setShowReturn] = useState(false);
  const [returnReason, setReturnReason] = useState("");
  const {
  data: payments,
  loading: paymentsLoading,
  error: paymentsError,
  reload: reloadPayments,
} = useFetch(
  (signal) =>
    paymentService.getMyOrderPayments(orderId, signal),
  [orderId]
);

const {
  data: savedReturn,
  loading: returnLoading,
  error: returnError,
  reload: reloadReturn,
} = useFetch(
  (signal) =>
    supportService.getMyOrderReturn(orderId, signal),
  [orderId]
);

const [submittedReturn, setSubmittedReturn] =
  useState(null);

const returnTicket =
  savedReturn
    ? {
        ...savedReturn,
        ticket_id: savedReturn.id,
      }
    : submittedReturn;

const returnBlocked =
  returnLoading || !!returnError;

  const actionLock = useRef(false);

  const canTryCancel =
    order &&
    !["delivered", "cancelled"].includes(order.status);

  const canReturn = order?.status === "delivered";

  // Cancel order
  async function cancel() {
    if (actionLock.current || !canTryCancel || loading || error) return;

    const cancellationReason = reason.trim();
    if (cancellationReason.length < 3 || cancellationReason.length > 500) {
      setFormError(new Error("Please enter a reason between 3 and 500 characters."));
      return;
    }

    actionLock.current = true;
    setBusy(true);
    setFormError(null);

    try {
      const result = await orderService.cancel(
        orderId,
        cancellationReason
      );

      toast.success(result.message);

      setShowCancel(false);
      setReason("");

      reload();
      reloadPayments();
      onChanged();
    } catch (err) {
      setFormError(err);
    } finally {
      actionLock.current = false;
      setBusy(false);
    }
  }

  // Manual return request
  async function requestReturn() {
    if (
      actionLock.current ||
      !canReturn ||
      returnTicket ||
      returnBlocked ||
      loading ||
      error
    ) return;

    const issue = returnReason.trim();

    if (issue.length < 10 || issue.length > 1000) {
      setFormError(
        new Error(
          "Please enter a return reason between 10 and 1000 characters."
        )
      );
      return;
    }

    actionLock.current = true;
    setBusy(true);
    setFormError(null);

    try {
      const result = await request("/support/tickets", {
        method: "POST",
        body: {
          ticket_type: "return",
          order_id: orderId,
          issue,
        },
      });

      setSubmittedReturn(result);
      reloadReturn();
      reloadPayments();
      setShowReturn(false);
      setReturnReason("");

      toast.success(
        result.duplicate
          ? `Return request #${result.ticket_id} already exists.`
          : `Return request #${result.ticket_id} submitted successfully.`
      );

      reload();
      onChanged();
    } catch (err) {
      setFormError(err);
    } finally {
      actionLock.current = false;
      setBusy(false);
    }
  }

  const columns = [
    {
      key: "product_name",
      header: "Product",
    },
    {
      key: "quantity",
      header: "Qty",
      className: "num",
    },
    {
      key: "unit_price",
      header: "Price",
      className: "num",
      render: (i) => formatCurrency(i.unit_price),
    },
    {
      key: "line_total",
      header: "Total",
      className: "num",
      render: (i) => formatCurrency(i.line_total),
    },
  ];

  return (
    <Modal
      title={`Order #${orderId}`}
      onClose={() => {
        if (!actionLock.current) onClose();
      }}
      wide
    >
      {loading && !order && <Spinner />}

      <ErrorMessage error={error} onRetry={reload} />

      {order && (
        <>
          <dl className="details">
            <div>
              <dt>Status</dt>
              <dd>
                <StatusBadge value={order.status} />
              </dd>
            </div>

            <div>
              <dt>Placed</dt>
              <dd>{formatDate(order.created_at)}</dd>
            </div>

            <div>
              <dt>Total</dt>
              <dd>
                <strong>
                  {formatCurrency(order.total_amount)}
                </strong>
              </dd>
            </div>

            <div className="full">
              <dt>Delivery address</dt>
              <dd>{order.shipping_address || "-"}</dd>
            </div>
          </dl>

          <DataTable
            columns={columns}
            rows={order.items}
            rowKey="product_id"
          />
        <OrderPaymentStatus
  payments={payments}
  loading={paymentsLoading}
  error={paymentsError}
  reload={reloadPayments}
/>
          {/* Delivered order: Return section */}
          {canReturn && (
            <div className="status-box">
              <h3>Return & Refund</h3>
              <div className="tn-return-actions">
  <button
    type="button"
    className="btn"
    disabled={returnLoading || busy}
    onClick={() => {
      reloadReturn();
      reloadPayments();
    }}
  >
    Refresh Status
  </button>
</div>

{returnLoading && <Spinner />}

<ErrorMessage
  error={returnError}
  onRetry={reloadReturn}
/>

              <p className="muted">
                Delivered orders cannot be cancelled.
                You can submit a return request for review.
              </p>

              <ErrorMessage error={formError} />

              {/* Return request submitted */}
              {returnTicket && (
                <>
                  <p className="alert alert-info">
                    {"Return request recorded. See the latest available status below."}
                  </p>

                  <dl className="details">
                    <div>
                      <dt>Return Ticket</dt>
                      <dd>
                        <strong>
                          #{returnTicket.ticket_id}
                        </strong>
                      </dd>
                    </div>

                    <div>
                      <dt>{returnBlocked || !savedReturn ? "Last Known Return Status" : "Current Return Status"}</dt>
                      <dd>
                        <StatusBadge
                          value={returnTicket.status}
                        />
                      </dd>
                    </div>
                  </dl>

                  <p className="muted">
  {returnTicket.status === "open"
    ? "Your return request is awaiting review."
    : returnTicket.status === "in_progress"
      ? "Your return request is being processed."
      : returnTicket.status === "resolved"
        ? "Your return has been completed."
        : returnTicket.status === "rejected"
          ? "Your return request has been rejected."
          : `Return status: ${returnTicket.status}`}
</p>

{returnTicket.admin_reply && (
  <div className="tn-admin-reply">
    <strong>Support Team Response</strong>
    <p>{returnTicket.admin_reply}</p>
  </div>
)}
                </>
              )}

              {/* Request Return button */}
              {!showReturn && !returnTicket && !returnBlocked && (
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={busy || loading || !!error}
                  onClick={() => {
                    setFormError(null);
                    setShowReturn(true);
                  }}
                >
                  Request Return
                </button>
              )}

              {/* Return reason form */}
              {showReturn && !returnTicket && !returnBlocked && (
                <>
                  <FormField
                    label="Reason for return"
                    hint="Please enter at least 10 characters"
                  >
                    <textarea
                      rows={4}
                      maxLength={1000}
                      value={returnReason}
                      disabled={busy}
                      placeholder="Describe why you want to return this product..."
                      onChange={(e) =>
                        setReturnReason(e.target.value)
                      }
                    />
                  </FormField>

                  <p className="muted small">
                    {returnReason.length}/1000 characters
                  </p>

                  <div className="inline-form">
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={requestReturn}
                      disabled={
                        busy ||
                        loading ||
                        !!error ||
                        returnReason.trim().length < 10
                      }
                    >
                      {busy
                        ? "Submitting..."
                        : "Submit Return Request"}
                    </button>

                    <button
                      type="button"
                      className="btn"
                      disabled={busy}
                      onClick={() => {
                        setShowReturn(false);
                        setReturnReason("");
                        setFormError(null);
                      }}
                    >
                      Cancel
                    </button>
                  </div>
                </>
              )}

              <p
                className="alert alert-info"
                style={{ marginTop: 16 }}
              >
                You can also ask the AI assistant:
                {" "}
                "return order #{orderId}".
              </p>
            </div>
          )}

          {/* Cancel order button */}
          {canTryCancel && !showCancel && (
            <button
              type="button"
              className="btn btn-danger-outline"
              disabled={busy || loading || !!error}
              onClick={() => {
                setFormError(null);
                setShowCancel(true);
              }}
            >
              Cancel this order
            </button>
          )}

          {/* Cancellation form */}
          {canTryCancel && showCancel && (
            <div className="status-box">
              <ErrorMessage error={formError} />

              <FormField
                label="Reason for cancellation"
                hint="Processing or shipped orders need approval from our team"
              >
                <textarea
                  rows={3}
                  maxLength={500}
                  value={reason}
                  disabled={busy}
                  onChange={(e) =>
                    setReason(e.target.value)
                  }
                />
              </FormField>

              <div className="inline-form">
                <button
                  type="button"
                  className="btn btn-danger"
                  onClick={cancel}
                  disabled={busy || loading || !!error}
                >
                  {busy
                    ? "Please wait..."
                    : "Confirm cancellation"}
                </button>

                <button
                  type="button"
                  className="btn"
                  disabled={busy}
                  onClick={() => {
                    setShowCancel(false);
                    setFormError(null);
                  }}
                >
                  Keep order
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </Modal>
  );
}

export default function MyOrdersPage() {
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState(null);

  const {
    data,
    loading,
    error,
    reload,
  } = useFetch(
    (signal) =>
      orderService.my(
        { page, page_size: 10 },
        signal
      ),
    [page]
  );

  const columns = [
    {
      key: "id",
      header: "Order",
      render: (o) => <strong>#{o.id}</strong>,
    },
    {
      key: "created_at",
      header: "Placed",
      render: (o) => formatDate(o.created_at),
    },
    {
      key: "item_count",
      header: "Items",
      className: "num",
    },
    {
      key: "total_amount",
      header: "Total",
      className: "num",
      render: (o) =>
        formatCurrency(o.total_amount),
    },
    {
      key: "status",
      header: "Status",
      render: (o) => (
        <StatusBadge value={o.status} />
      ),
    },
  ];

  return (
    <>
      <h1>My orders</h1>

      <ErrorMessage error={error} onRetry={reload} />

      <DataTable
        columns={columns}
        rows={data?.items || []}
        rowKey="id"
        loading={loading}
        onRowClick={(o) => setSelectedId(o.id)}
        emptyText="You have no orders yet"
      />

      {data && (
        <Pagination
          page={data.page}
          totalPages={data.total_pages}
          total={data.total}
          onChange={setPage}
        />
      )}

      {data && data.total === 0 && (
        <p>
          <Link to="/products">Start shopping</Link>
        </p>
      )}

      {selectedId && (
        <OrderDetail
          key={selectedId}
          orderId={selectedId}
          onClose={() => setSelectedId(null)}
          onChanged={reload}
        />
      )}
    </>
  );
}
