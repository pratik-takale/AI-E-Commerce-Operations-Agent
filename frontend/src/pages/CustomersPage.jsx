import { useState } from "react";
import DataTable from "../components/DataTable";
import ErrorMessage from "../components/ErrorMessage";
import PageHeader from "../components/PageHeader";
import Pagination from "../components/Pagination";
import { useDebounce } from "../hooks/useDebounce";
import { useFetch } from "../hooks/useFetch";
import { adminService } from "../services/adminService";
import { PAGE_SIZE } from "../utils/constants";
import { formatCurrency, formatDate } from "../utils/format";

export default function CustomersPage() {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const q = useDebounce(search.trim(), 400);

  const { data, loading, error, reload } = useFetch(
    (signal) => adminService.customers({ q, page, page_size: PAGE_SIZE }, signal),
    [q, page]
  );

  const columns = [
    { key: "id", header: "ID", render: (c) => `#${c.id}` },
    { key: "name", header: "Name", render: (c) => <strong>{c.name}</strong> },
    { key: "email", header: "Email" },
    { key: "orders_count", header: "Orders", className: "num" },
    { key: "total_spent", header: "Total spent", className: "num", render: (c) => formatCurrency(c.total_spent) },
    { key: "created_at", header: "Joined", render: (c) => formatDate(c.created_at) },
  ];

  return (
    <>
      <PageHeader title="Customers" subtitle="Registered customer accounts (cancelled orders are not counted in total spent)" />
      <div className="toolbar">
        <input className="search" placeholder="Search by name or email" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
      </div>
      <ErrorMessage error={error} onRetry={reload} />
      <DataTable columns={columns} rows={data?.items || []} rowKey="id" loading={loading} emptyText="No customers found" />
      {data && <Pagination page={data.page} totalPages={data.total_pages} total={data.total} onChange={setPage} />}
    </>
  );
}