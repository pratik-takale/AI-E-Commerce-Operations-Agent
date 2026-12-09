import { useEffect, useState } from "react";
import DataTable from "../components/DataTable";
import ErrorMessage from "../components/ErrorMessage";
import PageHeader from "../components/PageHeader";
import Pagination from "../components/Pagination";
import Spinner from "../components/Spinner";
import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";
import { useFetch } from "../hooks/useFetch";
import { monitoringService } from "../services/monitoringService";
import { PAGE_SIZE } from "../utils/constants";
import { formatDate, formatNumber, humanize } from "../utils/format";

const PERIODS = [[1, "Last hour"], [24, "Last 24 hours"], [168, "Last 7 days"], [720, "Last 30 days"]];
const STATUSES = ["failures", "error", "timeout", "success", "needs_info", "needs_confirmation", "rejected", "skipped"];
const AGENTS = ["product", "inventory", "order", "support", "orchestrator"];
const ms = (value) => `${Math.round(value || 0)} ms`;

function Timeline({ points, bucket }) {
  if (points.length === 0) return <p className="muted">No activity in this period.</p>;
  const max = Math.max(1, ...points.map((p) => p.requests));
  return (
    <>
      <div className="timeline" role="img" aria-label="Chat messages over time">
        {points.map((p) => (
          <div className="tl-col" key={p.bucket}
            title={`${formatDate(p.bucket)}: ${p.requests} messages, ${p.failures} failed`}>
            <div className="tl-bar" style={{ height: `${(p.requests / max) * 100}%` }}>
              <div className="tl-fail" style={{ height: `${(p.failures / p.requests) * 100}%` }} />
            </div>
          </div>
        ))}
      </div>
      <p className="muted small">One bar per {bucket}. Red part = messages with an error or timeout.</p>
    </>
  );
}

export default function MonitoringPage() {
  const [hours, setHours] = useState(24);
  const [status, setStatus] = useState("");
  const [agent, setAgent] = useState("");
  const [page, setPage] = useState(1);
  const [auto, setAuto] = useState(false);

  const summary = useFetch((signal) => monitoringService.summary({ hours }, signal), [hours]);
  const logs = useFetch(
    (signal) => monitoringService.logs({ hours, status, agent, page, page_size: PAGE_SIZE }, signal),
    [hours, status, agent, page]
  );

  // Optional refresh every 30 seconds
  useEffect(() => {
    if (!auto) return undefined;
    const timer = setInterval(() => { summary.reload(); logs.reload(); }, 30000);
    return () => clearInterval(timer);
  }, [auto, summary.reload, logs.reload]);

  const s = summary.data;
  const maxIntent = Math.max(1, ...(s?.by_intent || []).map((i) => i.count));

  const agentColumns = [
    { key: "agent", header: "Agent", render: (a) => <strong>{a.agent}</strong> },
    { key: "steps", header: "Steps", className: "num", render: (a) => formatNumber(a.steps) },
    { key: "failures", header: "Failures", className: "num", render: (a) => (a.failures ? <span className="badge badge-danger">{a.failures}</span> : 0) },
    { key: "avg_ms", header: "Avg", className: "num", render: (a) => ms(a.avg_ms) },
    { key: "p95_ms", header: "P95", className: "num", render: (a) => ms(a.p95_ms) },
  ];
  const logColumns = [
    { key: "created_at", header: "Time", render: (l) => formatDate(l.created_at) },
    { key: "request_id", header: "Request", render: (l) => <code title={l.request_id}>{l.request_id.slice(0, 8)}</code> },
    { key: "agent", header: "Agent" },
    { key: "intent", header: "Intent", render: (l) => humanize(l.intent) },
    { key: "status", header: "Status", render: (l) => <StatusBadge value={l.status} /> },
    { key: "latency_ms", header: "Step", className: "num", render: (l) => ms(l.latency_ms) },
    { key: "total_ms", header: "Message", className: "num", render: (l) => ms(l.total_ms) },
    { key: "error", header: "Error", render: (l) => l.error || "-" },
  ];

  return (
    <>
      <PageHeader
        title="Monitoring"
        subtitle="How the AI agents are performing. Customer messages are not stored in these logs."
        actions={
          <>
            <label className="check" style={{ margin: 0 }}>
              <input type="checkbox" checked={auto} onChange={(e) => setAuto(e.target.checked)} /> Auto refresh (30 s)
            </label>
            <select value={hours} onChange={(e) => { setHours(Number(e.target.value)); setPage(1); }} aria-label="Period">
              {PERIODS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            <button type="button" className="btn" onClick={() => { summary.reload(); logs.reload(); }}>Refresh</button>
          </>
        }
      />

      <ErrorMessage error={summary.error} onRetry={summary.reload} />
      {summary.loading && !s && <Spinner label="Loading statistics..." />}

      {s && (
        <>
          <div className="grid-cards">
            <StatCard label="Chat messages" value={formatNumber(s.requests)} hint={`${formatNumber(s.steps)} agent steps`} tone="primary" />
            <StatCard label="Failed messages" value={formatNumber(s.failed_requests)} hint={`${s.failure_rate}% of messages`} tone={s.failed_requests ? "danger" : "default"} />
            <StatCard label="Avg response time" value={ms(s.avg_response_ms)} />
            <StatCard label="P95 response time" value={ms(s.p95_response_ms)} hint="95% of messages are faster" />
            <StatCard label="Timeouts" value={formatNumber(s.timeouts)} tone={s.timeouts ? "warn" : "default"} />
            <StatCard label="Not understood" value={formatNumber(s.unknown_intents)} hint="Unknown intent" tone={s.unknown_intents ? "warn" : "default"} />
          </div>

          <div className="two-col">
            <section className="card">
              <h2>Messages over time</h2>
              <Timeline points={s.timeline} bucket={s.bucket} />
              <h2 style={{ marginTop: 16 }}>Step outcomes</h2>
              <div>
                {Object.keys(s.by_status).length === 0 && <span className="muted">No data</span>}
                {Object.entries(s.by_status).map(([name, count]) => (
                  <span key={name} style={{ marginRight: 10 }}><StatusBadge value={name} /> {count}</span>
                ))}
              </div>
            </section>
            <section className="card">
              <h2>Top intents</h2>
              <div className="bars">
                {s.by_intent.length === 0 && <span className="muted">No data</span>}
                {s.by_intent.map((i) => (
                  <div className="bar-row" key={i.intent}>
                    <span className="bar-label small">{humanize(i.intent)}</span>
                    <div className="bar-track"><div className="bar-fill" style={{ width: `${(i.count / maxIntent) * 100}%` }} /></div>
                    <span className="bar-count">{i.count}</span>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <h2 style={{ margin: "16px 0 8px" }}>Agents</h2>
          <DataTable columns={agentColumns} rows={s.by_agent} rowKey="agent" emptyText="No agent activity in this period" />
        </>
      )}

      <h2 style={{ margin: "20px 0 8px" }}>Recent logs</h2>
      <div className="toolbar">
        <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status filter">
          <option value="">All statuses</option>
          {STATUSES.map((v) => <option key={v} value={v}>{humanize(v)}</option>)}
        </select>
        <select value={agent} onChange={(e) => { setAgent(e.target.value); setPage(1); }} aria-label="Agent filter">
          <option value="">All agents</option>
          {AGENTS.map((v) => <option key={v} value={v}>{v}</option>)}
        </select>
      </div>
      <ErrorMessage error={logs.error} onRetry={logs.reload} />
      <DataTable columns={logColumns} rows={logs.data?.items || []} rowKey="id" loading={logs.loading} emptyText="No logs match your filters" />
      {logs.data && <Pagination page={logs.data.page} totalPages={logs.data.total_pages} total={logs.data.total} onChange={setPage} />}
    </>
  );
}