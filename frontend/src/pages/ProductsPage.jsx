import { useRef, useState } from "react";
import ConfirmDialog from "../components/ConfirmDialog";
import DataTable from "../components/DataTable";
import ErrorMessage from "../components/ErrorMessage";
import FormField from "../components/FormField";
import PageHeader from "../components/PageHeader";
import { useToast } from "../context/ToastContext";
import { useFetch } from "../hooks/useFetch";
import { documentService } from "../services/documentService";
import { formatDate } from "../utils/format";

const SOURCES = ["policy", "faq", "manual", "product"];
const EXTENSIONS = [".pdf", ".txt", ".md"];
const MAX_BYTES = 5 * 1024 * 1024;   // same limit as the backend

function UploadCard({ onUploaded }) {
  const toast = useToast();
  const fileInput = useRef(null);
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");
  const [source, setSource] = useState("policy");
  const [agreed, setAgreed] = useState(false);
  const [error, setError] = useState(null);
  const [uploading, setUploading] = useState(false);

  function pick(event) {
    const chosen = event.target.files?.[0] || null;
    setError(null);
    if (chosen) {
      const lower = chosen.name.toLowerCase();
      if (!EXTENSIONS.some((ext) => lower.endsWith(ext))) {
        setError(new Error("Only PDF, TXT and MD files are supported."));
        event.target.value = "";
        setFile(null);
        return;
      }
      if (chosen.size > MAX_BYTES) {
        setError(new Error("The file must be 5 MB or smaller."));
        event.target.value = "";
        setFile(null);
        return;
      }
    }
    setFile(chosen);
  }

  async function submit(event) {
    event.preventDefault();
    if (!file) return setError(new Error("Choose a file first."));
    if (title.trim().length > 200) return setError(new Error("The title can have at most 200 characters."));
    if (!agreed) return setError(new Error("Please confirm that this document is meant for customers."));

    const form = new FormData();
    form.append("file", file);
    if (title.trim()) form.append("title", title.trim());
    form.append("source", source);

    setUploading(true);
    setError(null);
    try {
      const result = await documentService.upload(form);
      toast.success(`"${result.title}" indexed (${result.chunks} chunks)`);
      setFile(null);
      setTitle("");
      setAgreed(false);
      if (fileInput.current) fileInput.current.value = "";
      onUploaded();
    } catch (err) {
      setError(err);
    } finally {
      setUploading(false);
    }
  }

  return (
    <form className="card section" onSubmit={submit} noValidate>
      <h2>Upload a document</h2>
      <ErrorMessage error={error} />
      <div className="form-row">
        <FormField label="File (PDF, TXT or MD, up to 5 MB)">
          <input ref={fileInput} type="file" accept=".pdf,.txt,.md" onChange={pick} disabled={uploading} />
        </FormField>
        <FormField label="Type">
          <select value={source} onChange={(e) => setSource(e.target.value)} disabled={uploading}>
            {SOURCES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </FormField>
      </div>
      <FormField label="Title (optional)" hint="Shown in the sources of an answer. Defaults to the file name.">
        <input value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} disabled={uploading} />
      </FormField>
      <label className="check">
        <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} disabled={uploading} />
        This document is meant for customers. Its content can appear in answers (no internal or confidential files).
      </label>
      <button type="submit" className="btn btn-primary" disabled={uploading}>
        {uploading ? "Uploading and indexing... please wait" : "Upload and index"}
      </button>
    </form>
  );
}

function TestPanel() {
  const [question, setQuestion] = useState("");
  const [minSimilarity, setMinSimilarity] = useState("0");
  const [mode, setMode] = useState(null);       // "search" | "ask"
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  async function run(kind) {
    const text = question.trim();
    if (text.length < 3) return setError(new Error("Type at least 3 characters."));
    const threshold = Number(minSimilarity);
    if (kind === "search" && (!Number.isFinite(threshold) || threshold < 0 || threshold > 1)) {
      return setError(new Error("Minimum similarity must be between 0 and 1."));
    }
    setBusy(true);
    setError(null);
    try {
      const data = kind === "search"
        ? await documentService.search({ query: text, top_k: 5, min_similarity: threshold })
        : await documentService.ask(text);
      setMode(kind);
      setResult(data);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card section">
      <h2>Test the knowledge base</h2>
      <p className="muted small">
        "Search chunks" shows the closest passages with their scores (use 0 to see every score and decide
        RAG_MIN_SIMILARITY). "Ask" shows exactly what a customer would get.
      </p>
      <ErrorMessage error={error} />
      <FormField label="Question">
        <input value={question} maxLength={500} placeholder="How many days do I have to request a refund?"
          onChange={(e) => setQuestion(e.target.value)} onKeyDown={(e) => e.key === "Enter" && run("ask")} />
      </FormField>
      <div className="inline-form">
        <button type="button" className="btn btn-primary" disabled={busy} onClick={() => run("ask")}>Ask</button>
        <button type="button" className="btn" disabled={busy} onClick={() => run("search")}>Search chunks</button>
        <input type="number" min="0" max="1" step="0.05" value={minSimilarity} style={{ width: 110 }}
          onChange={(e) => setMinSimilarity(e.target.value)} aria-label="Minimum similarity for chunk search" />
      </div>
      {busy && <p className="muted">Working...</p>}

      {result && mode === "ask" && (
        <div className="result-item">
          <div>
            <span className={result.found ? "badge badge-ok" : "badge badge-warn"}>{result.found ? "Answer found" : "Not found"}</span>{" "}
            <span className="badge badge-muted">{result.mode}</span>
          </div>
          <div className="pre">{result.answer}</div>
        </div>
      )}
      {result && mode === "search" && (
        <>
          <p className="muted small">Minimum similarity used: {result.threshold}. Results: {result.results.length}</p>
          {result.results.length === 0 && <p className="muted">No passage above this score.</p>}
          {result.results.map((r) => (
            <div className="result-item" key={`${r.doc_id}-${r.chunk_index}`}>
              <strong>{r.title}</strong>{" "}
              <span className="badge badge-info">score {r.similarity.toFixed(3)}</span>{" "}
              <span className="muted small">{r.filename}{r.page_number != null ? `, page ${r.page_number}` : ""}, chunk {r.chunk_index}</span>
              <div className="pre small">{r.text.length > 500 ? `${r.text.slice(0, 500)}...` : r.text}</div>
            </div>
          ))}
        </>
      )}
    </section>
  );
}

export default function DocumentsPage() {
  const toast = useToast();
  const { data, loading, error, reload } = useFetch((signal) => documentService.list(signal), []);
  const [deleting, setDeleting] = useState(null);
  const [busy, setBusy] = useState(false);

  async function confirmDelete() {
    setBusy(true);
    try {
      await documentService.remove(deleting.doc_id);
      toast.success("Document deleted");
      setDeleting(null);
      reload();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  }

  const columns = [
    { key: "title", header: "Title", render: (d) => <strong>{d.title}</strong> },
    { key: "filename", header: "File", render: (d) => d.filename || "-" },
    { key: "source", header: "Type", render: (d) => <span className="badge badge-muted">{d.source}</span> },
    {
      key: "chunks", header: "Chunks", className: "num",
      render: (d) => (
        <span title="Chunks with an embedding / all chunks">
          {d.embedded_chunks}/{d.chunks}
          {d.embedded_chunks < d.chunks && <span className="badge badge-warn"> not indexed</span>}
        </span>
      ),
    },
    { key: "embedding_model", header: "Model", render: (d) => <span className="muted small">{d.embedding_model || "-"}</span> },
    { key: "created_at", header: "Uploaded", render: (d) => formatDate(d.created_at) },
    { key: "actions", header: "", className: "actions", render: (d) => <button type="button" className="btn btn-small btn-danger-outline" onClick={() => setDeleting(d)}>Delete</button> },
  ];

  return (
    <>
      <PageHeader title="Documents" subtitle="Policies, FAQs and manuals the assistant answers from (RAG)" />
      <UploadCard onUploaded={reload} />
      <ErrorMessage error={error} onRetry={reload} />
      <DataTable columns={columns} rows={data?.items || []} rowKey="doc_id" loading={loading} emptyText="No documents yet. Upload one above." />
      <div style={{ height: 20 }} />
      <TestPanel />
      {deleting && (
        <ConfirmDialog
          title="Delete document"
          message={`Delete "${deleting.title}" and its ${deleting.chunks} chunks? The assistant will stop answering from it. This cannot be undone.`}
          confirmLabel="Delete"
          danger
          busy={busy}
          onConfirm={confirmDelete}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  );
}