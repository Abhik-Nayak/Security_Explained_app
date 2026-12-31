// Database architecture diagram (static SVG): 4 MongoDB collections + the browser cookies that point to them

type FieldTag = "PK" | "FK" | "UQ" | "TTL" | "IDX";

type Field = {
  name: string;
  type: string;
  tags?: FieldTag[];
  hashed?: boolean; // value is a hash / secret -> highlighted
};

type Entity = {
  title: string;
  subtitle: string;
  color: string;
  x: number;
  y: number;
  fields: Field[];
};

const BOX_WIDTH = 280;
const HEADER_HEIGHT = 40;
const ROW_HEIGHT = 24;

const USERS: Entity = {
  title: "users",
  subtitle: "1 row per account",
  color: "#2563eb",
  x: 360,
  y: 20,
  fields: [
    { name: "_id", type: "ObjectId", tags: ["PK"] },
    { name: "name", type: "string" },
    { name: "email", type: "string", tags: ["UQ"] },
    { name: "password_hash", type: "bcrypt | null", hashed: true },
    { name: "auth_providers[]", type: "local / google+sub", tags: ["UQ"] },
    { name: "is_active", type: "bool" },
    { name: "created_at", type: "date" },
    { name: "tokens_revoked_at", type: "date?" },
  ],
};

const SESSIONS: Entity = {
  title: "sessions",
  subtitle: "1 row per login",
  color: "#16a34a",
  x: 20,
  y: 330,
  fields: [
    { name: "_id", type: "ObjectId", tags: ["PK"] },
    { name: "user_id", type: "ObjectId", tags: ["FK"] },
    { name: "session_id_hash", type: "HMAC", tags: ["UQ"], hashed: true },
    { name: "created_at", type: "date" },
    { name: "expires_at", type: "date", tags: ["TTL"] },
    { name: "revoked", type: "bool" },
    { name: "revoked_at", type: "date?" },
    { name: "revoked_reason", type: "string?" },
  ],
};

const REFRESH_TOKENS: Entity = {
  title: "refresh_tokens",
  subtitle: "1 row per refresh token",
  color: "#7c3aed",
  x: 700,
  y: 330,
  fields: [
    { name: "_id", type: "ObjectId", tags: ["PK"] },
    { name: "user_id", type: "ObjectId", tags: ["FK", "IDX"] },
    { name: "token_hash", type: "HMAC", tags: ["UQ"], hashed: true },
    { name: "created_at", type: "date" },
    { name: "expires_at", type: "date", tags: ["TTL"] },
    { name: "revoked", type: "bool" },
    { name: "revoked_at", type: "date?" },
    { name: "revoked_reason", type: "rotated/logout/…" },
  ],
};

const GOOGLE_REQUESTS: Entity = {
  title: "google_login_requests",
  subtitle: "temporary (10 min)",
  color: "#ea580c",
  x: 360,
  y: 350,
  fields: [
    { name: "_id", type: "ObjectId", tags: ["PK"] },
    { name: "state", type: "random", tags: ["UQ"], hashed: true },
    { name: "nonce", type: "random", hashed: true },
    { name: "code_verifier", type: "PKCE secret", hashed: true },
    { name: "created_at", type: "date" },
    { name: "expires_at", type: "date", tags: ["TTL"] },
  ],
};

const ENTITIES = [USERS, SESSIONS, REFRESH_TOKENS, GOOGLE_REQUESTS];

const TAG_COLORS: Record<FieldTag, string> = {
  PK: "#1d4ed8",
  FK: "#15803d",
  UQ: "#b45309",
  TTL: "#be123c",
  IDX: "#475569",
};

function entityHeight(entity: Entity) {
  return HEADER_HEIGHT + entity.fields.length * ROW_HEIGHT + 6;
}

// y position (middle) of one field row
function fieldY(entity: Entity, fieldName: string) {
  const index = entity.fields.findIndex((field) => field.name === fieldName);
  return entity.y + HEADER_HEIGHT + index * ROW_HEIGHT + ROW_HEIGHT / 2;
}

function EntityBox({ entity }: { entity: Entity }) {
  return (
    <g>
      <rect x={entity.x} y={entity.y} width={BOX_WIDTH} height={entityHeight(entity)} rx="8" fill="#fff" stroke={entity.color} strokeWidth="2" />
      <path
        d={`M ${entity.x} ${entity.y + 8} a 8 8 0 0 1 8 -8 h ${BOX_WIDTH - 16} a 8 8 0 0 1 8 8 v ${HEADER_HEIGHT - 8} h ${-BOX_WIDTH} z`}
        fill={entity.color}
      />
      <text x={entity.x + 12} y={entity.y + 25} className="diagram-title">{entity.title}</text>
      <text x={entity.x + BOX_WIDTH - 12} y={entity.y + 25} className="diagram-subtitle" textAnchor="end">{entity.subtitle}</text>

      {entity.fields.map((field, index) => {
        const rowTop = entity.y + HEADER_HEIGHT + index * ROW_HEIGHT;
        return (
          <g key={field.name}>
            {field.hashed && <rect x={entity.x + 2} y={rowTop + 1} width={BOX_WIDTH - 4} height={ROW_HEIGHT - 2} fill="#fef3c7" />}
            <text x={entity.x + 12} y={rowTop + 16} className="diagram-field">{field.name}</text>
            <text x={entity.x + 135} y={rowTop + 16} className="diagram-type">{field.type}</text>
            {(field.tags ?? []).map((tag, tagIndex) => {
              const tagX = entity.x + BOX_WIDTH - 40 - tagIndex * 36;
              return (
                <g key={tag}>
                  <rect x={tagX} y={rowTop + 4} width="32" height="16" rx="3" fill={TAG_COLORS[tag]} />
                  <text x={tagX + 16} y={rowTop + 16} className="diagram-tag" textAnchor="middle">{tag}</text>
                </g>
              );
            })}
          </g>
        );
      })}
    </g>
  );
}

type CookieBoxProps = { x: number; title: string; subtitle: string; targetY: number; label: string };

// A browser cookie (bottom row) with a dashed arrow up to the collection that stores its hash / value
function CookieBox({ x, title, subtitle, targetY, label }: CookieBoxProps) {
  const centerX = x + BOX_WIDTH / 2;
  return (
    <g>
      <line x1={centerX} y1={630} x2={centerX} y2={targetY + 4} stroke="#64748b" strokeWidth="1.5" strokeDasharray="5 4" markerEnd="url(#arrow-grey)" />
      <text x={centerX + 8} y={(630 + targetY) / 2 + 4} className="diagram-label">{label}</text>
      <rect x={x} y={630} width={BOX_WIDTH} height={50} rx="8" fill="#f1f5f9" stroke="#64748b" strokeDasharray="4 3" />
      <text x={centerX} y={651} className="diagram-cookie" textAnchor="middle">🍪 {title}</text>
      <text x={centerX} y={669} className="diagram-type" textAnchor="middle">{subtitle}</text>
    </g>
  );
}

function DatabaseDiagram() {
  const usersIdY = fieldY(USERS, "_id");
  const sessionsUserIdY = fieldY(SESSIONS, "user_id");
  const refreshUserIdY = fieldY(REFRESH_TOKENS, "user_id");

  return (
    <div className="diagram-wrapper">
      <svg viewBox="0 0 1000 750" className="diagram-svg" role="img" aria-label="Authentication database architecture">
        <defs>
          <marker id="arrow-dark" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#334155" />
          </marker>
          <marker id="arrow-grey" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#64748b" />
          </marker>
        </defs>

        {/* sessions.user_id  ->  users._id   (many sessions : 1 user) */}
        <path d={`M ${SESSIONS.x + BOX_WIDTH} ${sessionsUserIdY} H 330 V ${usersIdY} H ${USERS.x}`} fill="none" stroke="#334155" strokeWidth="2" markerEnd="url(#arrow-dark)" />
        <text x={SESSIONS.x + BOX_WIDTH + 4} y={sessionsUserIdY - 6} className="diagram-cardinality">N</text>
        <text x={USERS.x - 14} y={usersIdY - 6} className="diagram-cardinality">1</text>
        <text x={322} y={230} className="diagram-label" transform="rotate(-90 322 230)" textAnchor="middle">sessions.user_id → users._id</text>

        {/* refresh_tokens.user_id  ->  users._id   (many refresh tokens : 1 user) */}
        <path d={`M ${REFRESH_TOKENS.x} ${refreshUserIdY} H 670 V ${usersIdY} H ${USERS.x + BOX_WIDTH}`} fill="none" stroke="#334155" strokeWidth="2" markerEnd="url(#arrow-dark)" />
        <text x={REFRESH_TOKENS.x - 14} y={refreshUserIdY - 6} className="diagram-cardinality">N</text>
        <text x={USERS.x + BOX_WIDTH + 6} y={usersIdY - 6} className="diagram-cardinality">1</text>
        <text x={684} y={230} className="diagram-label" transform="rotate(90 684 230)" textAnchor="middle">refresh_tokens.user_id → users._id</text>

        {ENTITIES.map((entity) => (
          <EntityBox key={entity.title} entity={entity} />
        ))}

        {/* Browser cookies -> which row they find */}
        <CookieBox x={SESSIONS.x} title="my_cookie (HttpOnly)" subtitle="raw session ID" targetY={SESSIONS.y + entityHeight(SESSIONS)} label="HMAC → session_id_hash" />
        <CookieBox x={GOOGLE_REQUESTS.x} title="google_oauth_state" subtitle="raw state (10 min)" targetY={GOOGLE_REQUESTS.y + entityHeight(GOOGLE_REQUESTS)} label="same value → state" />
        <CookieBox x={REFRESH_TOKENS.x} title="refresh_token (HttpOnly)" subtitle="raw refresh token, path /auth" targetY={REFRESH_TOKENS.y + entityHeight(REFRESH_TOKENS)} label="HMAC → token_hash" />

        <text x={20} y={712} className="diagram-note">
          Not stored in MongoDB: access token (JWT, in React memory, checked by signature + users.tokens_revoked_at) · csrf_token cookie (double-submit, compared with the X-CSRF-Token header)
        </text>
        <text x={20} y={735} className="diagram-note">
          google_login_requests has no user_id: the user is unknown until Google answers. After the callback the row is deleted and users is found / linked / created by Google "sub".
        </text>
      </svg>

      <div className="diagram-legend">
        <span><b style={{ background: TAG_COLORS.PK }}>PK</b> primary key</span>
        <span><b style={{ background: TAG_COLORS.FK }}>FK</b> points to users._id</span>
        <span><b style={{ background: TAG_COLORS.UQ }}>UQ</b> unique index</span>
        <span><b style={{ background: TAG_COLORS.TTL }}>TTL</b> auto-deleted when expired</span>
        <span><b style={{ background: TAG_COLORS.IDX }}>IDX</b> normal index</span>
        <span><i className="legend-hash" /> hash / secret value</span>
      </div>
    </div>
  );
}

export default DatabaseDiagram;
