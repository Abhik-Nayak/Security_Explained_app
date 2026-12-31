import { sendRequest, type ApiResponse } from "./authService";

// ---------- Types (match GET /admin/tables) ----------

export type DbIndex = {
  name: string;
  fields: string[];
  unique: boolean;
  ttl_seconds: number | null; // not null = TTL index (MongoDB auto-deletes expired rows)
};

export type DbRow = Record<string, unknown>;

export type DbTable = {
  name: string;
  description: string;
  used_in: string;
  total_rows: number;
  shown_rows: number;
  columns: string[];
  indexes: DbIndex[];
  rows: DbRow[];
};

export type AdminTablesData = {
  current_user_id: string;
  max_rows_per_table: number;
  tables: DbTable[];
};

// ---------- Admin API (separate from /auth) ----------

// Read every auth collection (users, sessions, refresh_tokens, google_login_requests).
// Needs the session cookie -> credentials: "include"
export async function getAllTables(): Promise<ApiResponse<AdminTablesData>> {
  console.log("[ADMIN] GET /admin/tables");
  const response = await fetch("/admin/tables", { credentials: "include" });
  return response.json();
}

// Delete EVERY row of ALL tables. POST -> sendRequest adds the X-CSRF-Token header
export function clearAllTables() {
  console.log("[ADMIN] POST /admin/clear-all");
  return sendRequest<{ deleted_counts: Record<string, number>; total_deleted: number }>("/admin/clear-all", "POST");
}
