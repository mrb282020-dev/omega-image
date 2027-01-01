"""The whole Postgres schema, in one place, created at boot.

3.5.743 (Main 04:48): every table used to be created lazily - the first time a feature ran -
so on a fresh database (the Oregon project of 22 Dec) twelve features were dead for ten days
and the code swallowed the error, which made "no data" and "no table" look the same. The DDL
below is the code's own, collected here so it runs once at startup, idempotently, before the
app serves a request. A failure is logged at error level and named on /health.
"""

# 3.5.743: these six are the SQLite store's own tables (app/omega/db.py, init_db). They are NOT
# part of the Postgres schema, and the first version of this file listed them as if they were -
# /health then reported three of them "missing" on a database that was in perfect shape. A check
# that cries wolf is a check people stop reading.
LOCAL_ONLY = {"tasks", "approvals", "messages", "notes", "proposals", "audit_log"}

ALL_TABLES = (
    # --- acc_company ---
    """CREATE TABLE IF NOT EXISTS acc_company (
        id text PRIMARY KEY,
        owner_sub text NOT NULL,
        name text NOT NULL,
        currency text NOT NULL,
        created_at text NOT NULL)""",
    # --- acc_doc ---
    """CREATE TABLE IF NOT EXISTS acc_doc (
        id text PRIMARY KEY,
        company_id text NOT NULL,
        owner_sub text NOT NULL,
        filename text,
        sha256 text,
        mime text,
        source text,
        status text NOT NULL,
        text_excerpt text,
        fields_json text,
        note text,
        created_at text NOT NULL)""",
    # --- acc_entry ---
    """CREATE TABLE IF NOT EXISTS acc_entry (
        id text PRIMARY KEY,
        company_id text NOT NULL,
        doc_id text,
        direction text NOT NULL,
        party text NOT NULL,
        number text,
        issued_on text NOT NULL,
        due_on text,
        total_cents bigint NOT NULL,
        vat_cents bigint NOT NULL,
        note text,
        created_at text NOT NULL)""",
    # --- acc_pay ---
    """CREATE TABLE IF NOT EXISTS acc_pay (
        id text PRIMARY KEY,
        entry_id text NOT NULL,
        company_id text NOT NULL,
        amount_cents bigint NOT NULL,
        paid_on text NOT NULL,
        note text,
        created_at text NOT NULL)""",
    # --- approvals ---
    """CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT NOT NULL,
    fingerprint TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    requested_by TEXT NOT NULL,
    decided_by TEXT,
    consumed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at TEXT,
    expires_at TEXT
)""",
    # --- audit_log ---
    """CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor TEXT NOT NULL,
    event TEXT NOT NULL,
    details TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)""",
    # --- messages ---
    """CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)""",
    # --- notes ---
    """CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)""",
    # --- omega_anim_jobs ---
    """CREATE TABLE IF NOT EXISTS omega_anim_jobs (id text PRIMARY KEY, ts timestamptz DEFAULT now(), client_id text, ask text, scene jsonb, status text, reason text, mp4_url text, seconds real, updated timestamptz DEFAULT now())""",
    # --- omega_anon_messages ---
    """CREATE TABLE IF NOT EXISTS omega_anon_messages (client_id text NOT NULL, day date NOT NULL, n int NOT NULL DEFAULT 0, PRIMARY KEY (client_id, day))""",
    # --- omega_api_tokens ---
    """CREATE TABLE IF NOT EXISTS omega_api_tokens ( id text PRIMARY KEY, kind text NOT NULL, token_hash text NOT NULL UNIQUE, sub text NOT NULL, ident jsonb NOT NULL, family text, origin text, expires_at timestamptz NOT NULL, used_at timestamptz, revoked_at timestamptz, created_at timestamptz NOT NULL DEFAULT now())""",
    # --- omega_audit ---
    """CREATE TABLE IF NOT EXISTS omega_audit ( id text PRIMARY KEY, at_ms bigint NOT NULL, actor_sub text, actor_email text, role text, action text NOT NULL, subject text, detail text, ip_hash text, ua_hash text, prev text, hash text, ts timestamptz NOT NULL DEFAULT now())""",
    # --- omega_auth_sessions ---
    """CREATE TABLE IF NOT EXISTS omega_auth_sessions ( sid text PRIMARY KEY, uid text NOT NULL, dev text, dev_hash text, ip_hash text, new_dev boolean NOT NULL DEFAULT false, created bigint NOT NULL, seen bigint NOT NULL, revoked bigint)""",
    # --- omega_auth_throttle ---
    """CREATE TABLE IF NOT EXISTS omega_auth_throttle ( k text PRIMARY KEY, window_start timestamptz NOT NULL DEFAULT now(), n integer NOT NULL DEFAULT 0)""",
    # --- omega_auth_tokens ---
    """CREATE TABLE IF NOT EXISTS omega_auth_tokens ( id text PRIMARY KEY, kind text NOT NULL, user_id text NOT NULL, token_hash text NOT NULL UNIQUE, expires_at timestamptz NOT NULL, used_at timestamptz, created_at timestamptz NOT NULL DEFAULT now())""",
    # --- omega_auth_users ---
    """CREATE TABLE IF NOT EXISTS omega_auth_users ( id text PRIMARY KEY, email text NOT NULL, email_lc text NOT NULL UNIQUE, pass_hash text, google_sub text, name text, email_verified boolean NOT NULL DEFAULT false, pv integer NOT NULL DEFAULT 1, created_at timestamptz NOT NULL DEFAULT now(), last_login_at timestamptz)""",
    # --- omega_avatar ---
    """CREATE TABLE IF NOT EXISTS omega_avatar ( sub text PRIMARY KEY, profile jsonb NOT NULL, rev integer NOT NULL DEFAULT 1, updated_at timestamptz NOT NULL DEFAULT now())""",
    # --- omega_capture ---
    """CREATE TABLE IF NOT EXISTS omega_capture(id bigserial PRIMARY KEY, client_id text, session_id text, turn_no int,role text, text text, created timestamptz DEFAULT now(),notice_version text, notice_at timestamptz, deidentified int DEFAULT 1,reviewed int DEFAULT 0, reviewer text, reviewed_at timestamptz)""",
    # --- omega_diag_day ---
    """CREATE TABLE IF NOT EXISTS omega_diag_day (name text NOT NULL, day date NOT NULL, n int NOT NULL DEFAULT 0, PRIMARY KEY (name, day))""",
    # --- omega_doc_chunks ---
    """CREATE TABLE IF NOT EXISTS omega_doc_chunks (doc_id text NOT NULL, client_id text NOT NULL, page_no integer NOT NULL, chunk_no integer NOT NULL, body text NOT NULL, emb text NOT NULL)""",
    # --- omega_docs ---
    """CREATE TABLE IF NOT EXISTS omega_docs (id text PRIMARY KEY, client_id text NOT NULL, name text NOT NULL, kind text NOT NULL, pages integer NOT NULL DEFAULT 1, bytes integer NOT NULL DEFAULT 0, created_at timestamptz NOT NULL DEFAULT now())""",
    # --- omega_flags ---
    """CREATE TABLE IF NOT EXISTS omega_flags (name text PRIMARY KEY, value text, updated timestamptz NOT NULL DEFAULT now())""",
    # --- omega_kb_stats ---
    """CREATE TABLE IF NOT EXISTS omega_kb_stats (day date NOT NULL, kind text NOT NULL, kb_id text NOT NULL DEFAULT '', n bigint NOT NULL DEFAULT 0, secs double precision NOT NULL DEFAULT 0, PRIMARY KEY (day, kind, kb_id))""",
    # --- omega_know ---
    """CREATE TABLE IF NOT EXISTS omega_know (id text primary key, src text, title text, url text, published text, body text, norm text, added bigint)""",
    # --- omega_kv ---
    """CREATE TABLE IF NOT EXISTS omega_kv (k text PRIMARY KEY, v text)""",
    # --- omega_memory ---
    """CREATE TABLE IF NOT EXISTS omega_memory (client_id text NOT NULL, key text NOT NULL, value text NOT NULL,source text, created timestamptz NOT NULL DEFAULT now(),updated timestamptz NOT NULL DEFAULT now(),PRIMARY KEY (client_id, key))""",
    # --- omega_mfa ---
    """CREATE TABLE IF NOT EXISTS omega_mfa ( sub text PRIMARY KEY, secret text NOT NULL, enabled boolean NOT NULL DEFAULT false, last_step bigint NOT NULL DEFAULT 0, created_at timestamptz NOT NULL DEFAULT now(), confirmed_at timestamptz, cleared_at timestamptz)""",
    # --- omega_mfa_codes ---
    """CREATE TABLE IF NOT EXISTS omega_mfa_codes ( id text PRIMARY KEY, sub text NOT NULL, code_hash text NOT NULL UNIQUE, used_at timestamptz, created_at timestamptz NOT NULL DEFAULT now())""",
    # --- omega_model_usage ---
    """CREATE TABLE IF NOT EXISTS omega_model_usage (client_id text NOT NULL, day date NOT NULL, provider text NOT NULL, calls int NOT NULL DEFAULT 0, PRIMARY KEY (client_id, day, provider))""",
    # --- omega_msg_day ---
    """CREATE TABLE IF NOT EXISTS omega_msg_day (client_id text NOT NULL, day date NOT NULL, n int NOT NULL DEFAULT 0, PRIMARY KEY (client_id, day))""",
    # --- omega_roles ---
    """CREATE TABLE IF NOT EXISTS omega_roles ( sub text PRIMARY KEY, role text NOT NULL, granted_by text, granted_at timestamptz NOT NULL DEFAULT now())""",
    # --- omega_tool_usage ---
    """CREATE TABLE IF NOT EXISTS omega_tool_usage (client_id text NOT NULL, day date NOT NULL, tool text NOT NULL, calls int NOT NULL DEFAULT 0, PRIMARY KEY (client_id, day, tool))""",
    # --- omega_visits ---
    """CREATE TABLE IF NOT EXISTS omega_visits(day date NOT NULL, visitor text NOT NULL, bucket int NOT NULL, n int NOT NULL DEFAULT 0, first_at timestamptz DEFAULT now(), PRIMARY KEY(day, visitor, bucket))""",
    # --- proposals ---
    """CREATE TABLE IF NOT EXISTS proposals (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    rationale TEXT NOT NULL,
    target_path TEXT NOT NULL,
    new_content TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    proposed_by TEXT NOT NULL,
    decided_by TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at TEXT
)""",
    # --- tasks ---
    """CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    prompt TEXT NOT NULL,
    status TEXT NOT NULL,
    plan TEXT,
    report TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)""",
)


TABLES = tuple(t for t in ALL_TABLES
               if t.split("(")[0].split()[-1] not in LOCAL_ONLY)


def names():
    return [t.split("(")[0].split()[-1] for t in TABLES]
