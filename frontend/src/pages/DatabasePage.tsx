import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import DatabaseDiagram from "../components/DatabaseDiagram";
import DatabaseTable from "../components/DatabaseTable";
import { useAuth } from "../context/AuthContext";
import { clearAllTables, getAllTables, type AdminTablesData } from "../services/adminService";

const CONFIRM_TEXT = "DELETE ALL";

type Tab = "tables" | "architecture";

// Protected page: see every auth table (live data) + the database architecture diagram
function DatabasePage() {
  const [activeTab, setActiveTab] = useState<Tab>("tables");
  const [tablesData, setTablesData] = useState<AdminTablesData | null>(null);
  const [selectedTableName, setSelectedTableName] = useState("users");
  const [errorMessage, setErrorMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [loadedAt, setLoadedAt] = useState<Date | null>(null);
  const [isClearing, setIsClearing] = useState(false);
  const { logout } = useAuth();
  const navigate = useNavigate();

  // Clear the whole database: ask to type "DELETE ALL" first, because this cannot be undone
  async function handleClearAllClick() {
    const typedText = window.prompt(
      "Delete ALL rows in ALL tables (users, sessions, refresh_tokens, google_login_requests)?\n" +
        "This cannot be undone, and you will be logged out (your account is deleted too).\n\n" +
        `Type ${CONFIRM_TEXT} to confirm:`,
    );
    if (typedText !== CONFIRM_TEXT) return; // cancelled or wrong text

    setIsClearing(true);
    setErrorMessage("");
    try {
      const response = await clearAllTables();
      if (!response.success) {
        setErrorMessage(`${response.status_code}: ${response.message}`);
        return;
      }
      // your user + session are gone -> log out and go to login
      await logout();
      navigate("/login", { state: { message: `${response.message}. Register again to continue.` } });
    } catch {
      setErrorMessage("Cannot reach the backend. Is it running on port 8000?");
    } finally {
      setIsClearing(false);
    }
  }

  async function loadTables() {
    setIsLoading(true);
    setErrorMessage("");
    try {
      const response = await getAllTables();
      if (response.success && response.data) {
        setTablesData(response.data);
        setLoadedAt(new Date());
      } else {
        setErrorMessage(`${response.status_code}: ${response.message}`);
      }
    } catch {
      setErrorMessage("Cannot reach the backend. Is it running on port 8000?");
    } finally {
      setIsLoading(false);
    }
  }

  // Load once when the page opens
  useEffect(() => {
    loadTables();
  }, []);

  const selectedTable = tablesData?.tables.find((table) => table.name === selectedTableName);

  return (
    <div className="db-page">
      <header className="db-page-header">
        <div>
          <Link to="/dashboard" className="db-back-link">← Back to dashboard</Link>
          <h1>🗄️ Database viewer</h1>
          <p className="db-muted">Read-only view of the MongoDB collections used for authentication.</p>
        </div>
        <div className="db-tabs">
          <button className={activeTab === "tables" ? "db-tab-active" : "db-tab"} onClick={() => setActiveTab("tables")}>
            Tables
          </button>
          <button className={activeTab === "architecture" ? "db-tab-active" : "db-tab"} onClick={() => setActiveTab("architecture")}>
            Architecture
          </button>
        </div>
      </header>

      {activeTab === "tables" && (
        <>
          <div className="db-toolbar">
            <div className="db-table-pills">
              {tablesData?.tables.map((table) => (
                <button
                  key={table.name}
                  className={table.name === selectedTableName ? "db-pill db-pill-active" : "db-pill"}
                  onClick={() => setSelectedTableName(table.name)}
                >
                  {table.name} <span>{table.total_rows}</span>
                </button>
              ))}
            </div>
            <div className="db-refresh">
              {loadedAt && <span className="db-muted">Loaded {loadedAt.toLocaleTimeString()}</span>}
              <button onClick={loadTables} disabled={isLoading}>
                {isLoading ? "Loading..." : "↻ Refresh"}
              </button>
              <button className="db-clear-button" onClick={handleClearAllClick} disabled={isClearing || !tablesData}>
                {isClearing ? "Clearing..." : "🗑 Clear entire database"}
              </button>
            </div>
          </div>

          {errorMessage && <p className="message error db-message">{errorMessage}</p>}

          {tablesData && selectedTable && (
            <DatabaseTable table={selectedTable} currentUserId={tablesData.current_user_id} />
          )}

          <p className="db-muted db-footnote">
            🟡 Highlighted rows = you / this browser. Hashes and secrets are shortened on purpose (first 12 characters).
            Tip: log in from another browser, click Refresh, and watch a new row appear in <b>sessions</b> and <b>refresh_tokens</b>.
          </p>
        </>
      )}

      {activeTab === "architecture" && (
        <>
          <DatabaseDiagram />
          <section className="db-flows">
            <h2>How the tables are used</h2>
            <ul>
              <li><b>Register:</b> insert into <code>users</code> (bcrypt password_hash).</li>
              <li><b>Email login:</b> find <code>users</code> by email → insert <code>sessions</code> + <code>refresh_tokens</code> → set cookies.</li>
              <li><b>Every request:</b> session cookie → hash → find <code>sessions</code> → find <code>users</code> by user_id.</li>
              <li><b>Google login:</b> insert <code>google_login_requests</code> → callback finds + deletes it by state → find / link / create <code>users</code> → insert <code>sessions</code> + <code>refresh_tokens</code>.</li>
              <li><b>Refresh JWT:</b> old <code>refresh_tokens</code> row → revoked "rotated", new row inserted.</li>
              <li><b>Logout:</b> this browser's <code>sessions</code> + <code>refresh_tokens</code> rows → revoked.</li>
              <li><b>Logout all devices:</b> all rows of the user revoked + <code>users.tokens_revoked_at</code> = now.</li>
              <li><b>Cleanup:</b> TTL indexes on expires_at delete old rows automatically.</li>
            </ul>
          </section>
        </>
      )}
    </div>
  );
}

export default DatabasePage;
