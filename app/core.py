import asyncio
import hashlib
import json
import os
import secrets
import sqlite3
import threading
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable, Optional


SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    base_url TEXT NOT NULL,
    api_key TEXT NOT NULL,
    provider_type TEXT NOT NULL CHECK(provider_type IN ('openai', 'gemini_compat', 'anthropic_compat')),
    models_json TEXT NOT NULL DEFAULT '[]',
    priority INTEGER NOT NULL DEFAULT 100,
    weight INTEGER NOT NULL DEFAULT 1,
    max_concurrency INTEGER NOT NULL DEFAULT 8,
    input_price_per_1m REAL NOT NULL DEFAULT 0,
    output_price_per_1m REAL NOT NULL DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1,
    cooldown_until REAL NOT NULL DEFAULT 0,
    last_status TEXT NOT NULL DEFAULT 'unknown',
    last_latency_ms INTEGER NOT NULL DEFAULT 0,
    fail_count INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS model_aliases (
    alias_name TEXT PRIMARY KEY,
    target_models_json TEXT NOT NULL DEFAULT '[]',
    enabled INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS virtual_keys (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    key_hash TEXT NOT NULL UNIQUE,
    key_prefix TEXT NOT NULL,
    raw_key_masked TEXT NOT NULL,
    allowed_models_json TEXT NOT NULL DEFAULT '[]',
    daily_budget_usd REAL NOT NULL DEFAULT 0,
    monthly_budget_usd REAL NOT NULL DEFAULT 0,
    rpm_limit INTEGER NOT NULL DEFAULT 0,
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS request_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    virtual_key_id INTEGER,
    channel_id INTEGER,
    requested_model TEXT NOT NULL,
    actual_model TEXT,
    status_code INTEGER NOT NULL,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd REAL NOT NULL DEFAULT 0,
    error_msg TEXT,
    is_stream INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY(virtual_key_id) REFERENCES virtual_keys(id) ON DELETE SET NULL,
    FOREIGN KEY(channel_id) REFERENCES channels(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_request_logs_ts ON request_logs(ts);
CREATE INDEX IF NOT EXISTS idx_request_logs_key_ts ON request_logs(virtual_key_id, ts);
CREATE INDEX IF NOT EXISTS idx_request_logs_channel_ts ON request_logs(channel_id, ts);
CREATE INDEX IF NOT EXISTS idx_channels_enabled ON channels(enabled, priority);
"""


def _json_load(value: Any, default: Any) -> Any:
    if value is None:
        return default
    if isinstance(value, (list, dict)):
        return value
    try:
        result = json.loads(value)
        return result if result is not None else default
    except (TypeError, ValueError):
        return default


def _json_dump(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value if value is not None else [], separators=(",", ":"))


def _now() -> float:
    return time.time()


def _utc_day_start(ts: Optional[float] = None) -> float:
    dt = datetime.fromtimestamp(ts or _now(), timezone.utc)
    return dt.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def _utc_month_start(ts: Optional[float] = None) -> float:
    dt = datetime.fromtimestamp(ts or _now(), timezone.utc)
    return dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp()


def init_db(db_path: str) -> None:
    directory = os.path.dirname(os.path.abspath(db_path))
    os.makedirs(directory, exist_ok=True)
    connection = sqlite3.connect(db_path, timeout=30)
    try:
        connection.executescript(SCHEMA)
        connection.commit()
    finally:
        connection.close()


def compute_cost_usd(
    prompt_tokens: int,
    completion_tokens: int,
    in_price: float,
    out_price: float,
) -> float:
    return round(
        max(0, int(prompt_tokens or 0)) * float(in_price or 0) / 1_000_000
        + max(0, int(completion_tokens or 0)) * float(out_price or 0) / 1_000_000,
        10,
    )


class GatewayStore:
    def __init__(self, db_path: str = None):
        db_path = db_path or os.getenv("PRISM_DB_PATH", "/opt/prism-ai-gateway/data/prism.db")
        self.db_path = db_path
        init_db(db_path)
        self._lock = threading.RLock()

    @contextmanager
    def connection(self):
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=30000")
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _row(row: Optional[sqlite3.Row]) -> Optional[dict[str, Any]]:
        if row is None:
            return None
        result = dict(row)
        for field in ("models_json", "target_models_json", "allowed_models_json"):
            if field in result:
                result[field[:-5] if field.endswith("_json") else field] = _json_load(
                    result[field], []
                )
        return result

    def create_channel(self, data: Optional[dict[str, Any]] = None, **fields: Any) -> dict[str, Any]:
        if isinstance(data, dict):
            fields = {**data, **fields}
        now = _now()
        models = fields.pop("models", fields.pop("models_json", []))
        values = {
            "name": fields["name"],
            "base_url": fields["base_url"],
            "api_key": fields.get("api_key", ""),
            "provider_type": fields.get("provider_type", "openai"),
            "models_json": _json_dump(models),
            "priority": int(fields.get("priority", 100)),
            "weight": int(fields.get("weight", 1)),
            "max_concurrency": max(1, int(fields.get("max_concurrency", 8))),
            "input_price_per_1m": float(fields.get("input_price_per_1m", 0)),
            "output_price_per_1m": float(fields.get("output_price_per_1m", 0)),
            "enabled": int(bool(fields.get("enabled", 1))),
            "created_at": now,
        }
        with self.connection() as db:
            cursor = db.execute(
                """
                INSERT INTO channels
                (name, base_url, api_key, provider_type, models_json, priority, weight,
                 max_concurrency, input_price_per_1m, output_price_per_1m, enabled, created_at)
                VALUES (:name, :base_url, :api_key, :provider_type, :models_json, :priority,
                        :weight, :max_concurrency, :input_price_per_1m, :output_price_per_1m,
                        :enabled, :created_at)
                """,
                values,
            )
            return self._row(
                db.execute("SELECT * FROM channels WHERE id = ?", (cursor.lastrowid,)).fetchone()
            )

    def get_channel(self, channel_id: int) -> Optional[dict[str, Any]]:
        with self.connection() as db:
            return self._row(db.execute("SELECT * FROM channels WHERE id = ?", (channel_id,)).fetchone())

    def list_channels(self, enabled_only: bool = False) -> list[dict[str, Any]]:
        query = "SELECT * FROM channels"
        if enabled_only:
            query += " WHERE enabled = 1"
        query += " ORDER BY priority ASC, id ASC"
        with self.connection() as db:
            return [self._row(row) for row in db.execute(query)]

    def update_channel(self, channel_id: Any, data: Optional[dict[str, Any]] = None, **fields: Any) -> Optional[dict[str, Any]]:
        channel_id = int(channel_id)
        if isinstance(data, dict):
            fields = {**data, **fields}
        allowed = {
            "name", "base_url", "api_key", "provider_type", "priority", "weight",
            "max_concurrency", "input_price_per_1m", "output_price_per_1m", "enabled",
            "cooldown_until", "last_status", "last_latency_ms", "fail_count",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        if "models" in fields:
            updates["models_json"] = _json_dump(fields["models"])
        if "models_json" in fields:
            updates["models_json"] = _json_dump(fields["models_json"])
        if "max_concurrency" in updates:
            updates["max_concurrency"] = max(1, int(updates["max_concurrency"]))
        if not updates:
            return self.get_channel(channel_id)
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.connection() as db:
            db.execute(
                f"UPDATE channels SET {assignments} WHERE id = ?",
                (*updates.values(), channel_id),
            )
        return self.get_channel(channel_id)

    def delete_channel(self, channel_id: Any) -> bool:
        with self.connection() as db:
            cursor = db.execute("DELETE FROM channels WHERE id = ?", (int(channel_id),))
            return cursor.rowcount > 0

    def record_probe(self, channel_id: Any, result: dict[str, Any]) -> Optional[dict[str, Any]]:
        return self.update_channel(
            int(channel_id),
            last_status="ok" if result.get("ok") else f"http_{result.get('status_code', 'err')}",
            last_latency_ms=float(result.get("latency_ms", 0)),
        )

    def create_alias(self, data: Optional[dict[str, Any]] = None, **fields: Any) -> dict[str, Any]:
        if isinstance(data, dict):
            fields = {**data, **fields}
        alias_name = fields.get("alias_name") or fields.get("name") or ""
        targets = fields.get("target_models") or fields.get("targets") or fields.get("target") or fields.get("model") or []
        if isinstance(targets, str):
            targets = [t.strip() for t in targets.split(",") if t.strip()]
        row = self.upsert_alias(alias_name, targets, bool(fields.get("enabled", True)))
        if row:
            row["name"] = row.get("alias_name")
        return row

    def update_alias(self, ident: str, data: Optional[dict[str, Any]] = None, **fields: Any) -> dict[str, Any]:
        if isinstance(data, dict):
            fields = {**data, **fields}
        fields.setdefault("alias_name", ident)
        return self.create_alias(fields)

    def upsert_alias(
        self, alias_name: str, target_models: Iterable[str], enabled: bool = True
    ) -> dict[str, Any]:
        with self.connection() as db:
            db.execute(
                """
                INSERT INTO model_aliases(alias_name, target_models_json, enabled)
                VALUES (?, ?, ?)
                ON CONFLICT(alias_name) DO UPDATE SET
                    target_models_json = excluded.target_models_json,
                    enabled = excluded.enabled
                """,
                (alias_name, _json_dump(list(target_models)), int(enabled)),
            )
            return self._row(
                db.execute(
                    "SELECT * FROM model_aliases WHERE alias_name = ?", (alias_name,)
                ).fetchone()
            )

    def get_alias(self, alias_name: str) -> Optional[dict[str, Any]]:
        with self.connection() as db:
            return self._row(
                db.execute(
                    "SELECT * FROM model_aliases WHERE alias_name = ?", (alias_name,)
                ).fetchone()
            )

    def list_aliases(self, enabled_only: bool = False) -> list[dict[str, Any]]:
        query = "SELECT * FROM model_aliases"
        if enabled_only:
            query += " WHERE enabled = 1"
        query += " ORDER BY alias_name"
        with self.connection() as db:
            out = []
            for row in db.execute(query):
                d = self._row(row)
                if d:
                    d["name"] = d.get("alias_name")
                    out.append(d)
            return out

    def delete_alias(self, alias_name: str) -> bool:
        with self.connection() as db:
            cursor = db.execute("DELETE FROM model_aliases WHERE alias_name = ?", (alias_name,))
            return cursor.rowcount > 0

    def create_virtual_key(self, name: str, **fields: Any) -> tuple[str, dict[str, Any]]:
        raw_key = "sk-prism-" + secrets.token_urlsafe(32)
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        prefix = raw_key[:14]
        masked = raw_key[:14] + "..." + raw_key[-4:]
        allowed = fields.get("allowed_models", fields.get("allowed_models_json", []))
        values = (
            name,
            key_hash,
            prefix,
            masked,
            _json_dump(allowed),
            float(fields.get("daily_budget_usd", 0)),
            float(fields.get("monthly_budget_usd", 0)),
            int(fields.get("rpm_limit", 0)),
            int(bool(fields.get("enabled", 1))),
            _now(),
        )
        with self.connection() as db:
            cursor = db.execute(
                """
                INSERT INTO virtual_keys
                (name, key_hash, key_prefix, raw_key_masked, allowed_models_json,
                 daily_budget_usd, monthly_budget_usd, rpm_limit, enabled, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                values,
            )
            row = db.execute(
                "SELECT * FROM virtual_keys WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return raw_key, self._row(row)

    def create_key(self, data: Optional[dict[str, Any]] = None, **fields: Any) -> dict[str, Any]:
        if isinstance(data, dict):
            fields = {**data, **fields}
        raw_key = fields.get("token") or ("sk-prism-" + secrets.token_urlsafe(32))
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        prefix = raw_key[:14]
        masked = raw_key[:14] + "..." + raw_key[-4:]
        allowed = fields.get("allowed_models", fields.get("allowed_models_json", []))
        monthly = float(fields.get("monthly_budget_usd", fields.get("budget_usd", 0)) or 0)
        daily = float(fields.get("daily_budget_usd", 0) or 0)
        values = (
            fields.get("name") or "default-key",
            key_hash,
            prefix,
            masked,
            _json_dump(allowed),
            daily,
            monthly,
            int(fields.get("rpm_limit", 0) or 0),
            int(bool(fields.get("enabled", 1))),
            _now(),
        )
        with self.connection() as db:
            cursor = db.execute(
                """
                INSERT INTO virtual_keys
                (name, key_hash, key_prefix, raw_key_masked, allowed_models_json,
                 daily_budget_usd, monthly_budget_usd, rpm_limit, enabled, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                values,
            )
            row = db.execute("SELECT * FROM virtual_keys WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return self._row(row)

    def get_key_by_token(self, raw_key: str) -> Optional[dict[str, Any]]:
        return self.lookup_virtual_key(raw_key)

    def update_key(self, key_id: Any, data: Optional[dict[str, Any]] = None, **fields: Any) -> Optional[dict[str, Any]]:
        if isinstance(data, dict):
            fields = {**data, **fields}
        if "budget_usd" in fields and "monthly_budget_usd" not in fields:
            fields["monthly_budget_usd"] = fields["budget_usd"]
        return self.update_virtual_key(int(key_id), **fields)

    def delete_key(self, key_id: Any) -> bool:
        return self.delete_virtual_key(int(key_id))

    def lookup_virtual_key(self, raw_key: str) -> Optional[dict[str, Any]]:
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        with self.connection() as db:
            return self._row(
                db.execute(
                    "SELECT * FROM virtual_keys WHERE key_hash = ? AND enabled = 1",
                    (key_hash,),
                ).fetchone()
            )

    def list_keys(self, enabled_only: bool = False):
        return self.list_virtual_keys(enabled_only=enabled_only)

    def list_virtual_keys(self, enabled_only: bool = False) -> list[dict[str, Any]]:
        query = "SELECT * FROM virtual_keys"
        if enabled_only:
            query += " WHERE enabled = 1"
        query += " ORDER BY id"
        with self.connection() as db:
            return [self._row(row) for row in db.execute(query)]

    def update_virtual_key(self, key_id: int, **fields: Any) -> Optional[dict[str, Any]]:
        allowed = {
            "name", "daily_budget_usd", "monthly_budget_usd", "rpm_limit", "enabled"
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        if "allowed_models" in fields:
            updates["allowed_models_json"] = _json_dump(fields["allowed_models"])
        if "allowed_models_json" in fields:
            updates["allowed_models_json"] = _json_dump(fields["allowed_models_json"])
        if not updates:
            with self.connection() as db:
                return self._row(
                    db.execute("SELECT * FROM virtual_keys WHERE id = ?", (key_id,)).fetchone()
                )
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.connection() as db:
            db.execute(
                f"UPDATE virtual_keys SET {assignments} WHERE id = ?",
                (*updates.values(), key_id),
            )
        with self.connection() as db:
            return self._row(
                db.execute("SELECT * FROM virtual_keys WHERE id = ?", (key_id,)).fetchone()
            )

    def delete_virtual_key(self, key_id: int) -> bool:
        with self.connection() as db:
            cursor = db.execute("DELETE FROM virtual_keys WHERE id = ?", (key_id,))
            return cursor.rowcount > 0

    def spend(self, virtual_key_id: Optional[int], start_ts: float, end_ts: Optional[float] = None) -> float:
        end_ts = end_ts or _now()
        with self.connection() as db:
            row = db.execute(
                """
                SELECT COALESCE(SUM(cost_usd), 0) AS total
                FROM request_logs
                WHERE virtual_key_id = ? AND ts >= ? AND ts < ?
                """,
                (virtual_key_id, start_ts, end_ts),
            ).fetchone()
            return float(row["total"])

    def global_spend(self, start_ts: float, end_ts: Optional[float] = None) -> float:
        end_ts = end_ts or _now()
        with self.connection() as db:
            row = db.execute(
                "SELECT COALESCE(SUM(cost_usd), 0) AS total FROM request_logs WHERE ts >= ? AND ts < ?",
                (start_ts, end_ts),
            ).fetchone()
            return float(row["total"])

    def get_logs(self, limit: int = 100):
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM request_logs ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
            return [dict(r) for r in rows]

    def log_request(self, data: Optional[dict[str, Any]] = None, **entry: Any) -> int:
        if isinstance(data, dict):
            entry = {**data, **entry}
        usage = entry.get("usage") if isinstance(entry.get("usage"), dict) else {}
        fields = {
            "ts": _now(),
            "virtual_key_id": entry.get("virtual_key_id", entry.get("key_id")),
            "channel_id": entry.get("channel_id"),
            "requested_model": entry.get("requested_model", entry.get("model", "")),
            "actual_model": entry.get("actual_model", entry.get("model")),
            "status_code": int(entry.get("status_code", entry.get("status", 200)) or 200),
            "latency_ms": int(entry.get("latency_ms", 0) or 0),
            "prompt_tokens": int(entry.get("prompt_tokens", usage.get("prompt_tokens", 0)) or 0),
            "completion_tokens": int(entry.get("completion_tokens", usage.get("completion_tokens", 0)) or 0),
            "cost_usd": float(entry.get("cost_usd", 0) or 0),
            "error_msg": entry.get("error_msg", entry.get("error")),
            "is_stream": int(bool(entry.get("is_stream", entry.get("stream", 0)))),
        }
        with self.connection() as db:
            cursor = db.execute(
                """
                INSERT INTO request_logs
                (ts, virtual_key_id, channel_id, requested_model, actual_model, status_code,
                 latency_ms, prompt_tokens, completion_tokens, cost_usd, error_msg, is_stream)
                VALUES (:ts, :virtual_key_id, :channel_id, :requested_model, :actual_model,
                        :status_code, :latency_ms, :prompt_tokens, :completion_tokens,
                        :cost_usd, :error_msg, :is_stream)
                """,
                fields,
            )
            return int(cursor.lastrowid)

    def analytics_summary(self) -> dict[str, Any]:
        now = _now()
        windows = {"24h": now - 86400, "30d": now - 30 * 86400}
        result: dict[str, Any] = {}
        with self.connection() as db:
            for name, start in windows.items():
                rows = db.execute(
                    """
                    SELECT cost_usd, status_code, latency_ms
                    FROM request_logs WHERE ts >= ?
                    """,
                    (start,),
                ).fetchall()
                costs = [float(row["cost_usd"]) for row in rows]
                latencies = sorted(
                    int(row["latency_ms"]) for row in rows if row["latency_ms"] is not None
                )
                errors = sum(1 for row in rows if int(row["status_code"]) >= 400)

                def percentile(percent: float) -> Optional[int]:
                    if not latencies:
                        return None
                    index = min(len(latencies) - 1, round((len(latencies) - 1) * percent))
                    return latencies[index]

                result[name] = {
                    "requests": len(rows),
                    "spend_usd": round(sum(costs), 10),
                    "error_rate": errors / len(rows) if rows else 0.0,
                    "p50_latency_ms": percentile(0.50),
                    "p95_latency_ms": percentile(0.95),
                }

            health_rows = db.execute(
                """
                SELECT c.id, c.name, c.enabled, c.last_status, c.last_latency_ms,
                       c.fail_count, c.cooldown_until,
                       COUNT(r.id) AS requests,
                       COALESCE(SUM(r.cost_usd), 0) AS spend_usd,
                       COALESCE(SUM(CASE WHEN r.status_code >= 400 THEN 1 ELSE 0 END), 0)
                       AS errors
                FROM channels c
                LEFT JOIN request_logs r ON r.channel_id = c.id AND r.ts >= ?
                GROUP BY c.id
                ORDER BY c.priority, c.id
                """,
                (now - 86400,),
            ).fetchall()
            result["channels"] = []
            for row in health_rows:
                requests = int(row["requests"])
                result["channels"].append(
                    {
                        "id": row["id"],
                        "name": row["name"],
                        "enabled": bool(row["enabled"]),
                        "last_status": row["last_status"],
                        "last_latency_ms": row["last_latency_ms"],
                        "fail_count": row["fail_count"],
                        "cooldown_until": row["cooldown_until"],
                        "requests_24h": requests,
                        "spend_24h_usd": float(row["spend_usd"]),
                        "error_rate_24h": int(row["errors"]) / requests if requests else 0.0,
                    }
                )
        return result


@dataclass
class Route:
    channel: dict[str, Any]
    real_model: str
    semaphore: asyncio.Semaphore
    router: "SmartRouter"

    async def __aenter__(self) -> "Route":
        await self.semaphore.acquire()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.semaphore.release()

    def report(self, status_code: int, latency_ms: int = 0) -> None:
        self.router.report(self.channel["id"], status_code, latency_ms)


class SmartRouter:
    def __init__(self, store: GatewayStore):
        self.store = store
        self._semaphores: dict[int, tuple[int, asyncio.Semaphore]] = {}
        self._lock = threading.RLock()

    def _semaphore(self, channel: dict[str, Any]) -> asyncio.Semaphore:
        channel_id = int(channel["id"])
        limit = max(1, int(channel.get("max_concurrency", 1)))
        with self._lock:
            existing = self._semaphores.get(channel_id)
            if existing is None or existing[0] != limit:
                self._semaphores[channel_id] = (limit, asyncio.Semaphore(limit))
            return self._semaphores[channel_id][1]

    def candidates(self, requested_model: str, _channels: Any = None) -> list[tuple[dict[str, Any], str]]:
        alias = self.store.get_alias(requested_model)
        models = _json_load(alias["target_models_json"], []) if alias and alias["enabled"] else [requested_model]
        now = _now()
        candidates = []
        for channel in self.store.list_channels(enabled_only=True):
            if float(channel["cooldown_until"]) > now:
                continue
            available = {str(model) for model in _json_load(channel["models_json"], [])}
            for model in models:
                if model in available or "*" in available:
                    candidates.append((channel, str(model)))
        candidates.sort(
            key=lambda item: (
                0 if item[0]["last_status"] in {"ok", "200", "success"} else 1,
                int(item[0]["priority"]),
                -int(item[0]["weight"]),
                int(item[0]["fail_count"]),
                int(item[0]["id"]),
            )
        )
        return candidates

    async def acquire(self, requested_model: str) -> Route:
        candidates = self.candidates(requested_model)
        if not candidates:
            raise LookupError(f"no healthy channel supports model {requested_model!r}")
        channel, model = candidates[0]
        route = Route(channel, model, self._semaphore(channel), self)
        await route.semaphore.acquire()
        return route

    def report(self, channel_id: int, status_code: int, latency_ms: int = 0) -> None:
        status = int(status_code)
        channel = self.store.get_channel(channel_id)
        if not channel:
            return
        transient = status == 429 or status == 502 or status == 503 or status >= 500
        if transient:
            failures = int(channel["fail_count"]) + 1
            delay = 30 if failures <= 1 else 60 if failures == 2 else 180
            self.store.update_channel(
                channel_id,
                last_status=str(status),
                last_latency_ms=max(0, int(latency_ms)),
                fail_count=failures,
                cooldown_until=_now() + delay,
            )
        else:
            self.store.update_channel(
                channel_id,
                last_status="ok" if 200 <= status < 400 else str(status),
                last_latency_ms=max(0, int(latency_ms)),
                fail_count=0,
                cooldown_until=0,
            )


class BudgetGuard:
    def __init__(self, store: GatewayStore, global_daily_cap_usd: Optional[float] = None):
        self.store = store
        configured = os.getenv("PRISM_GLOBAL_DAILY_CAP_USD", "")
        self.global_daily_cap_usd = (
            float(global_daily_cap_usd)
            if global_daily_cap_usd is not None
            else (float(configured) if configured.strip() else 0.0)
        )
        self._rpm: dict[int, deque[float]] = defaultdict(deque)
        self._lock = threading.RLock()

    def authorize(self, virtual_key_id: int, requested_model: str, estimated_cost_usd: float = 0.0) -> None:
        key = next(
            (item for item in self.store.list_virtual_keys() if item["id"] == virtual_key_id),
            None,
        )
        if not key or not key["enabled"]:
            raise PermissionError("virtual key is disabled or unknown")

        allowed = _json_load(key["allowed_models_json"], [])
        if allowed and requested_model != "*" and requested_model not in allowed and "*" not in allowed:
            alias = self.store.get_alias(requested_model)
            alias_models = _json_load(alias["target_models_json"], []) if alias else []
            if not any(model in allowed for model in alias_models):
                raise PermissionError("model is not allowed for this virtual key")

        now = _now()
        estimate = max(0.0, float(estimated_cost_usd))
        with self._lock:
            bucket = self._rpm[virtual_key_id]
            cutoff = now - 60
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            rpm_limit = int(key["rpm_limit"])
            if rpm_limit > 0 and len(bucket) >= rpm_limit:
                raise RuntimeError("RPM limit exceeded")

            daily = self.store.spend(virtual_key_id, _utc_day_start(now)) + estimate
            monthly = self.store.spend(virtual_key_id, _utc_month_start(now)) + estimate
            global_daily = self.store.global_spend(_utc_day_start(now)) + estimate
            if float(key["daily_budget_usd"]) > 0 and daily > float(key["daily_budget_usd"]):
                raise RuntimeError("daily budget exceeded")
            if float(key["monthly_budget_usd"]) > 0 and monthly > float(key["monthly_budget_usd"]):
                raise RuntimeError("monthly budget exceeded")
            if self.global_daily_cap_usd > 0 and global_daily > self.global_daily_cap_usd:
                raise RuntimeError("global daily budget exceeded")
            bucket.append(now)

    def check(self, virtual_key_id: Any, requested_model: Any = "*", estimated_cost_usd: float = 0.0) -> dict[str, Any]:
        if isinstance(virtual_key_id, dict):
            virtual_key_id = int(virtual_key_id["id"])
        if isinstance(requested_model, (int, float)):
            estimated_cost_usd = float(requested_model)
            requested_model = "*"
        try:
            self.authorize(int(virtual_key_id), str(requested_model or "*"), float(estimated_cost_usd or 0.0))
            return {"allowed": True}
        except PermissionError as exc:
            return {"allowed": False, "reason": str(exc), "status": 403}
        except RuntimeError as exc:
            msg = str(exc)
            return {"allowed": False, "reason": msg, "status": 429 if "RPM" in msg else 402}
