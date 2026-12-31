import type { DbRow, DbTable } from "../services/adminService";

const ISO_DATE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/;

// "in 12 min" / "in 3 h" / "expired"
function timeLeft(isoDate: string): string {
  const minutes = Math.round((new Date(isoDate).getTime() - Date.now()) / 60000);
  if (minutes < 0) return "expired";
  if (minutes < 60) return `in ${minutes} min`;
  if (minutes < 48 * 60) return `in ${Math.round(minutes / 60)} h`;
  return `in ${Math.round(minutes / 1440)} days`;
}

// Rows with expires_at (sessions, refresh_tokens, google_login_requests) get a status
function getRowStatus(row: DbRow): { label: string; kind: "good" | "bad" | "muted" } {
  if (row.revoked === true) {
    return { label: row.revoked_reason ? `revoked (${row.revoked_reason})` : "revoked", kind: "bad" };
  }
  if (typeof row.expires_at === "string" && new Date(row.expires_at) < new Date()) {
    return { label: "expired", kind: "muted" };
  }
  return { label: "active", kind: "good" };
}

// Show one cell nicely: dates, booleans, null, nested objects, "you"
function renderCell(column: string, value: unknown, currentUserId: string) {
  if (value === undefined) return <span className="db-muted">—</span>;
  if (value === null) return <span className="db-muted">null</span>;
  if (typeof value === "boolean") {
    return <span className={`db-badge ${value ? "db-badge-true" : "db-badge-false"}`}>{String(value)}</span>;
  }
  if (typeof value === "object") {
    return <code className="db-json">{JSON.stringify(value, null, 1)}</code>;
  }

  const text = String(value);
  if (ISO_DATE.test(text)) {
    return (
      <span title={text}>
        {new Date(text).toLocaleString()}
        {column === "expires_at" && <span className="db-muted"> ({timeLeft(text)})</span>}
      </span>
    );
  }
  if ((column === "_id" || column === "user_id") && text === currentUserId) {
    return (
      <>
        <code>{text}</code> <span className="db-badge db-badge-you">you</span>
      </>
    );
  }
  if (text.endsWith("...")) {
    return <code className="db-secret" title="Shortened on purpose - secrets are never shown in full">{text}</code>;
  }
  return <span>{text}</span>;
}

type DatabaseTableProps = {
  table: DbTable;
  currentUserId: string;
};

// One MongoDB collection shown as a table
function DatabaseTable({ table, currentUserId }: DatabaseTableProps) {
  const hasStatus = table.columns.includes("expires_at");

  return (
    <section className="db-table-card">
      <div className="db-table-header">
        <h2>
          {table.name} <span className="db-count">{table.total_rows} rows</span>
        </h2>
        <p>{table.description}</p>
        <p className="db-muted">Used in: {table.used_in}</p>
        <div className="db-indexes">
          {table.indexes.map((index) => (
            <span key={index.name} className="db-index-chip" title={`index name: ${index.name}`}>
              🔑 {index.fields.join(", ")}
              {index.unique && <b> UNIQUE</b>}
              {index.ttl_seconds !== null && <b> TTL</b>}
            </span>
          ))}
        </div>
        {table.total_rows > table.shown_rows && (
          <p className="db-muted">Showing the newest {table.shown_rows} of {table.total_rows} rows.</p>
        )}
      </div>

      {table.rows.length === 0 ? (
        <p className="db-empty">No rows yet.</p>
      ) : (
        <div className="db-scroll">
          <table className="db-table">
            <thead>
              <tr>
                {hasStatus && <th>status</th>}
                {table.columns.map((column) => (
                  <th key={column}>{column}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row) => {
                const isCurrentSession = row._is_current_session === true;
                const isMe = table.name === "users" && row._id === currentUserId;
                const status = hasStatus ? getRowStatus(row) : null;
                return (
                  <tr key={String(row._id)} className={isCurrentSession || isMe ? "db-row-mine" : ""}>
                    {status && (
                      <td>
                        <span className={`db-status db-status-${status.kind}`}>{status.label}</span>
                        {isCurrentSession && <span className="db-badge db-badge-you">this browser</span>}
                      </td>
                    )}
                    {table.columns.map((column) => (
                      <td key={column}>{renderCell(column, row[column], currentUserId)}</td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default DatabaseTable;
