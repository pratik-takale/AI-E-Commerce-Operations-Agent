/**
 * columns: [{ key, header, render?(row), className? }]
 * Rows can be clickable (mouse and keyboard).
 */
export default function DataTable({ columns, rows, rowKey, loading, emptyText = "No data found", onRowClick }) {
  return (
    <div className="table-wrap" aria-busy={loading}>
      {loading && <div className="table-loading" />}
      <table className="table">
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} className={c.className}>{c.header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && !loading && (
            <tr>
              <td colSpan={columns.length} className="empty">{emptyText}</td>
            </tr>
          )}
          {rows.map((row) => (
            <tr
              key={row[rowKey]}
              className={onRowClick ? "clickable" : undefined}
              tabIndex={onRowClick ? 0 : undefined}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
              onKeyDown={onRowClick ? (e) => e.key === "Enter" && onRowClick(row) : undefined}
            >
              {columns.map((c) => (
                <td key={c.key} className={c.className}>
                  {c.render ? c.render(row) : row[c.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}