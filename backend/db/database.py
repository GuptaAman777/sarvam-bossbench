from __future__ import annotations

from pathlib import Path

import aiosqlite

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS api_cache (
    cache_key TEXT PRIMARY KEY,
    product TEXT NOT NULL,
    model TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    request_json TEXT NOT NULL,
    response_status INTEGER NOT NULL,
    response_headers_json TEXT NOT NULL,
    response_meta_json TEXT NOT NULL,
    audio_path TEXT,
    ttfa_ms REAL NOT NULL DEFAULT 0.0,
    total_latency_ms REAL NOT NULL DEFAULT 0.0,
    is_mock INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS credit_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cache_key TEXT NOT NULL,
    product TEXT NOT NULL,
    model TEXT NOT NULL,
    event_type TEXT NOT NULL,  -- 'live_call' | 'cache_hit' | 'mock_call'
    credits_delta INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS battle_runs (
    id TEXT PRIMARY KEY,
    boss_id TEXT NOT NULL,
    case_id TEXT NOT NULL,
    chaos_tier INTEGER NOT NULL,
    input_text TEXT NOT NULL,
    params_json TEXT NOT NULL,
    baseline_cache_key TEXT,
    beta_cache_key TEXT,
    baseline_metrics_json TEXT NOT NULL,
    beta_metrics_json TEXT NOT NULL,
    prism_verdict_json TEXT,
    winner TEXT NOT NULL,
    blind_human_vote TEXT,
    user_comment TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS drift_runs (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    model TEXT NOT NULL,
    hops_json TEXT NOT NULL,
    user_comment TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS burst_runs (
    id TEXT PRIMARY KEY,
    model TEXT NOT NULL,
    concurrency INTEGER NOT NULL,
    results_json TEXT NOT NULL,
    p50_ms REAL NOT NULL,
    p95_ms REAL NOT NULL,
    error_rate REAL NOT NULL,
    user_comment TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS drift_sessions (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    start_text TEXT NOT NULL,
    invariants_json TEXT NOT NULL,
    beta_json TEXT NOT NULL,
    baseline_json TEXT,
    human_vote TEXT,
    user_comment TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lang_sweep_runs (
    language_code TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    input_text TEXT NOT NULL,
    beta_metrics_json TEXT NOT NULL,
    baseline_metrics_json TEXT NOT NULL,
    winner TEXT NOT NULL,
    user_comment TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lang_sweep_prompts (
    language_code TEXT PRIMARY KEY,
    preset_id TEXT NOT NULL DEFAULT 'custom',
    text TEXT NOT NULL,
    invariants_json TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bug_tickets (
    id TEXT PRIMARY KEY,
    battle_run_id TEXT,
    severity TEXT NOT NULL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    repro_curl TEXT NOT NULL,
    expected_behavior TEXT NOT NULL,
    actual_behavior TEXT NOT NULL,
    audio_path TEXT,
    dsp_snapshot_json TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_battle_runs_boss ON battle_runs(boss_id, chaos_tier);
CREATE INDEX IF NOT EXISTS idx_battle_runs_created ON battle_runs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_bug_tickets_severity ON bug_tickets(severity);
CREATE INDEX IF NOT EXISTS idx_credit_ledger_event ON credit_ledger(event_type);
"""


async def open_db(db_path: Path) -> aiosqlite.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = await aiosqlite.connect(str(db_path))
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA journal_mode=WAL;")
    await conn.execute("PRAGMA busy_timeout=5000;")
    return conn


async def _ensure_column(conn: aiosqlite.Connection, table: str, column: str, ddl: str) -> None:
    cur = await conn.execute(f"PRAGMA table_info({table})")
    cols = {row["name"] for row in await cur.fetchall()}
    if column not in cols:
        await conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


async def init_db(db_path: Path, audio_dir: Path | None = None) -> None:
    if audio_dir is not None:
        audio_dir.mkdir(parents=True, exist_ok=True)
    conn = await open_db(db_path)
    try:
        await conn.executescript(SCHEMA_SQL)
        # Safe migrations for existing databases created before comments were added
        await _ensure_column(conn, "battle_runs", "user_comment", "TEXT DEFAULT ''")
        await _ensure_column(conn, "drift_runs", "user_comment", "TEXT DEFAULT ''")
        await _ensure_column(conn, "burst_runs", "user_comment", "TEXT DEFAULT ''")
        await conn.commit()
    finally:
        await conn.close()
