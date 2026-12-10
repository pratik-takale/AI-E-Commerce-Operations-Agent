import { useState } from "react";
import DataTable from "../components/DataTable";
import ErrorMessage from "../components/ErrorMessage";
import FormField from "../components/FormField";
import Modal from "../components/Modal";
import PageHeader from "../components/PageHeader";
import Pagination from "../components/Pagination";
import StatusBadge from "../components/StatusBadge";
import { useToast } from "../context/ToastContext";
import { useFetch } from "../hooks/useFetch";
import { supportService } from "../services/supportService";
import {
  ACTIVE_TICKET_STATUSES, PAGE_SIZE, TICKET_PRIORITIES,
  TICKET_STATUSES, TICKET_TRANSITIONS, TICKET_TYPES,
} from "../utils/constants";
import { formatDate, humanize } from "../utils/format";
import PaymentPanel from "../components/PaymentPanel";
function TicketForm({ ticket, onClose, onSaved }) {
  const toast = useToast();
  const [status, setStatus] = useState(ticket.status);
  const [priority, setPriority] = useState(ticket.priority);
  const [reply, setReply] = useState(ticket.admin_reply || "");
  const [formError, setFormError] = useState(null);
  const [saving, setSaving] = useState(false);

  const returnTransitions = {
  open: ["in_progress", "rejected"],
  in_progress: ["rejected"],
  resolved: ["closed"],
};

  const nextStatuses =
  ticket.ticket_type === "return"
    ? returnTransitions[ticket.status] || []
    : TICKET_TRANSITIONS[ticket.status] || [];
  const isActive = ACTIVE_TICKET_STATUSES.includes(ticket.status);

  async function submit(event) {
    event.preventDefault();
    setFormError(null);

    // Send only what changed
    const body = {};
    if (status !== ticket.status) body.status = status;
    if (priority !== ticket.priority) body.priority = priority;
    if (reply.trim() !== (ticket.admin_reply || "")) body.admin_reply = reply.trim();

    if (!Object.keys(body).length) {
      onClose();
      return;
    }
    if (body.admin_reply !== undefined && body.admin_reply.length < 2) {
      setFormError(new Error("The reply must be at least 2 characters."));
      return;
    }
    if (["resolved", "rejected"].includes(body.status) && !(body.admin_reply || ticket.admin_reply)) {
      setFormError(new Error("Add a reply before resolving or rejecting a ticket."));
      return;
    }

    setSaving(true);
    try {
      await supportService.update(ticket.id, body);
      toast.success(`Ticket #${ticket.id} updated`);
      onSaved();
    } catch (err) {
      setFormError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      title={`Ticket #${ticket.id}`}
      onClose={onClose}
      wide
      footer={
        <>
          <button type="button" className="btn" onClick={onClose} disabled={saving}>Close</button>
          <button type="submit" form="ticket-form" className="btn btn-primary" disabled={saving}>{saving ? "Saving..." : "Save changes"}</button>
        </>
      }
    >
      <dl className="details">
        <div><dt>Type</dt><dd>{humanize(ticket.ticket_type)}</dd></div>
        <div><dt>Customer</dt><dd>#{ticket.user_id}</dd></div>
        <div><dt>Order</dt><dd>{ticket.order_id ? `#${ticket.order_id}` : "-"}</dd></div>
        <div><dt>Created</dt><dd>{formatDate(ticket.created_at)}</dd></div>
        <div className="full"><dt>Customer message</dt><dd className="pre">{ticket.issue}</dd></div>
      </dl>

      {ticket.status === "pending_approval" && (
        <p className="alert alert-info">
          To approve this cancellation, set the order status to Cancelled on the Orders page (stock is restored and this
          ticket is approved automatically). Here you can only reject it.
        </p>
      )}

      <form id="ticket-form" onSubmit={submit} noValidate>
        <ErrorMessage error={formError} />
        <div className="form-row">
          <FormField label="Status">
            <select value={status} onChange={(e) => setStatus(e.target.value)} disabled={nextStatuses.length === 0}>
              <option value={ticket.status}>{humanize(ticket.status)} (current)</option>
              {nextStatuses.map((s) => <option key={s} value={s}>{humanize(s)}</option>)}
            </select>
          </FormField>
          <FormField label="Priority" hint={isActive ? undefined : "Finished tickets cannot change priority"}>
            <select value={priority} onChange={(e) => setPriority(e.target.value)} disabled={!isActive}>
              {TICKET_PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
            </select>
          </FormField>
        </div>
        <FormField label="Reply to customer">
          <textarea rows={4} maxLength={1000} value={reply} onChange={(e) => setReply(e.target.value)} />
        </FormField>
      </form>

      {ticket.ticket_type === "return" &&
        ticket.order_id && (
          <PaymentPanel
            orderId={ticket.order_id}
            ticket={ticket}
            onChanged={onSaved}
          />
        )}


    </Modal>
  );
}

export default function SupportPage() {
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [ticketType, setTicketType] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState(null);

  const { data, loading, error, reload } = useFetch(
    (signal) => supportService.list({ status, priority, ticket_type: ticketType, page, page_size: PAGE_SIZE }, signal),
    [status, priority, ticketType, page]
  );

  const reset = (setter) => (e) => { setter(e.target.value); setPage(1); };

  const columns = [
    { key: "id", header: "Ticket", render: (t) => <strong>#{t.id}</strong> },
    { key: "ticket_type", header: "Type", render: (t) => humanize(t.ticket_type) },
    { key: "issue", header: "Issue", render: (t) => <span className="clamp">{t.issue}</span> },
    { key: "order_id", header: "Order", render: (t) => (t.order_id ? `#${t.order_id}` : "-") },
    { key: "priority", header: "Priority", render: (t) => <StatusBadge value={t.priority} /> },
    { key: "status", header: "Status", render: (t) => <StatusBadge value={t.status} /> },
    { key: "created_at", header: "Created", render: (t) => formatDate(t.created_at) },
  ];

  return (
    <>
      <PageHeader title="Support" subtitle="Tickets are sorted by priority, oldest first" />
      <div className="toolbar">
        <select value={status} onChange={reset(setStatus)}>
          <option value="">All statuses</option>
          {TICKET_STATUSES.map((s) => <option key={s} value={s}>{humanize(s)}</option>)}
        </select>
        <select value={priority} onChange={reset(setPriority)}>
          <option value="">All priorities</option>
          {TICKET_PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
        <select value={ticketType} onChange={reset(setTicketType)}>
          <option value="">All types</option>
          {TICKET_TYPES.map((t) => <option key={t} value={t}>{humanize(t)}</option>)}
        </select>
      </div>
      <ErrorMessage error={error} onRetry={reload} />
      <DataTable columns={columns} rows={data?.items || []} rowKey="id" loading={loading} onRowClick={setSelected} emptyText="No tickets match your filters" />
      {data && <Pagination page={data.page} totalPages={data.total_pages} total={data.total} onChange={setPage} />}
      {selected && <TicketForm key={selected.id} ticket={selected} onClose={() => setSelected(null)} onSaved={() => { setSelected(null); reload(); }} />}
    </>
  );
}
