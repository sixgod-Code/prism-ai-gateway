import asyncio
import csv
import hashlib
import hmac
import inspect
import io
import json
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from app.core import BudgetGuard, GatewayStore, SmartRouter, compute_cost_usd, validate_upstream_url


store = GatewayStore()
router = SmartRouter(store)
budget = BudgetGuard(store)
ADMIN_TOKEN = os.getenv("PRISM_ADMIN_TOKEN", "")
HEALTH_INTERVAL = float(os.getenv("PRISM_HEALTH_INTERVAL_SEC", "300"))
ROOT = Path(__file__).resolve().parent.parent


async def call(obj: Any, name: str, *args: Any, **kwargs: Any) -> Any:
    fn = getattr(obj, name, None)
    if fn is None:
        raise AttributeError(name)
    result = fn(*args, **kwargs)
    return await result if inspect.isawaitable(result) else result


async def first_call(obj: Any, names: tuple[str, ...], *args: Any, **kwargs: Any) -> Any:
    last = None
    for name in names:
        try:
            return await call(obj, name, *args, **kwargs)
        except AttributeError as exc:
            last = exc
    if last:
        raise last


def as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if hasattr(value, "dict"):
        return value.dict()
    if hasattr(value, "__dict__"):
        return {
            k: v for k, v in vars(value).items()
            if not k.startswith("_")
        }
    return {}


def rows(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, dict):
        value = value.get("items", value.get("data", [value]))
    if not isinstance(value, (list, tuple)):
        value = [value]
    return [as_dict(x) for x in value]


def enabled(item: dict[str, Any]) -> bool:
    return bool(item.get("enabled", item.get("is_enabled", True)))


def _mask_channel(ch: dict[str, Any]) -> dict[str, Any]:
    item = dict(ch)
    k = str(item.get("api_key", ""))
    item["api_key_masked"] = (k[:10] + "..." + k[-4:]) if len(k) > 16 else ("***" if k else "")
    item.pop("api_key", None)
    return item


def _sanitize_key(item: dict[str, Any]) -> dict[str, Any]:
    clean = dict(item)
    clean.pop("token", None)
    clean.pop("plaintext", None)
    clean.pop("key_hash", None)
    return clean


async def list_entities(kind: str) -> list[dict[str, Any]]:
    names = {
        "channels": ("list_channels", "get_channels"),
        "aliases": ("list_aliases", "get_aliases"),
        "keys": ("list_keys", "get_keys"),
        "logs": ("list_logs", "get_logs"),
    }[kind]
    return rows(await first_call(store, names))


async def get_entity(kind: str, ident: str) -> dict[str, Any] | None:
    singular = {
        "channels": ("get_channel",),
        "aliases": ("get_alias",),
        "keys": ("get_key", "get_virtual_key"),
    }[kind]
    for name in singular:
        try:
            result = await call(store, name, ident)
            return as_dict(result) if result else None
        except AttributeError:
            continue
    for item in await list_entities(kind):
        if str(item.get("id")) == str(ident) or item.get("name") == ident:
            return item
    return None


async def create_entity(kind: str, data: dict[str, Any]) -> Any:
    names = {
        "channels": ("create_channel", "add_channel"),
        "aliases": ("create_alias", "add_alias"),
        "keys": ("create_key", "add_key", "create_virtual_key"),
    }[kind]
    return await first_call(store, names, data)


async def update_entity(kind: str, ident: str, data: dict[str, Any]) -> Any:
    names = {
        "channels": ("update_channel",),
        "aliases": ("update_alias",),
        "keys": ("update_key", "update_virtual_key"),
    }[kind]
    return await first_call(store, names, ident, data)


async def delete_entity(kind: str, ident: str) -> Any:
    names = {
        "channels": ("delete_channel", "remove_channel"),
        "aliases": ("delete_alias", "remove_alias"),
        "keys": ("delete_key", "remove_key"),
    }[kind]
    return await first_call(store, names, ident)


def error(message: str, status: int, code: str = "invalid_request_error") -> JSONResponse:
    return JSONResponse(
        {"error": {"message": message, "type": "invalid_request_error", "code": code}},
        status_code=status,
    )


def bearer(value: str | None) -> str:
    if not value or not value.lower().startswith("bearer "):
        return ""
    return value[7:].strip()


async def virtual_key(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    token = bearer(authorization)
    if not token.startswith("sk-prism-"):
        raise HTTPException(401, detail="Invalid API key")
    for name in ("get_key_by_token", "find_key", "authenticate_key", "validate_key"):
        try:
            result = await call(store, name, token)
            if result:
                key = as_dict(result)
                if enabled(key):
                    return key
        except AttributeError:
            continue
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    for key in await list_entities("keys"):
        if not enabled(key):
            continue
        stored_hash = str(key.get("key_hash", ""))
        if stored_hash and hmac.compare_digest(stored_hash, token_hash):
            return key
    raise HTTPException(401, detail="Invalid API key")


async def admin(request: Request, authorization: str | None = Header(default=None),
                x_admin_token: str | None = Header(default=None)) -> None:
    supplied = x_admin_token or bearer(authorization)
    if not ADMIN_TOKEN or not supplied or not hmac.compare_digest(supplied, ADMIN_TOKEN):
        raise HTTPException(401, detail="Invalid admin token")


def model_name(channel: dict[str, Any], model: Any) -> str:
    return str(model.get("id", model) if isinstance(model, dict) else model)


async def all_channels() -> list[dict[str, Any]]:
    return [x for x in await list_entities("channels") if enabled(x)]


async def public_models() -> list[dict[str, Any]]:
    names: set[str] = set()
    for channel in await all_channels():
        for model in channel.get("models", channel.get("model_names", [])) or []:
            names.add(model_name(channel, model))
    for alias in await list_entities("aliases"):
        if enabled(alias):
            names.add(str(alias.get("alias_name") or alias.get("name") or alias.get("alias") or ""))
    return [
        {"id": name, "object": "model", "created": 0, "owned_by": "prism"}
        for name in sorted(x for x in names if x)
    ]


def channel_url(channel: dict[str, Any]) -> str:
    return str(channel.get("base_url", channel.get("url", "")).rstrip("/"))


def channel_key(channel: dict[str, Any]) -> str:
    return str(channel.get("api_key", channel.get("key", channel.get("token", ""))))


def candidates(model: str, channel_list: list[dict[str, Any]]) -> list[tuple[dict[str, Any], str]]:
    result = []
    for channel in channel_list:
        for item in channel.get("models", channel.get("model_names", [])) or []:
            source = model_name(channel, item)
            public = item.get("alias", source) if isinstance(item, dict) else source
            if str(public) == model or source == model:
                result.append((channel, source))
    return result


async def route(model: str, channel_list: list[dict[str, Any]]) -> list[tuple[dict[str, Any], str]]:
    for name in ("route", "select", "candidates", "get_candidates"):
        try:
            result = await call(router, name, model, channel_list)
            found = []
            for item in result or []:
                if isinstance(item, (list, tuple)) and len(item) >= 2:
                    found.append((as_dict(item[0]), str(item[1])))
                else:
                    channel = as_dict(item)
                    found.append((channel, model))
            if found:
                return found
        except (AttributeError, TypeError):
            pass
    return candidates(model, channel_list)


async def enforce_budget(key: dict[str, Any], model: str = "*", estimated: float = 0) -> None:
    for name in ("check", "allow", "enforce", "check_budget"):
        try:
            if name == "check":
                result = await call(budget, name, key, model, estimated)
            else:
                result = await call(budget, name, key, estimated)
            if result is False:
                raise HTTPException(402, detail="Budget cap exceeded")
            if isinstance(result, dict) and not result.get("allowed", True):
                raise HTTPException(
                    int(result.get("status") or 402),
                    detail=result.get("reason", "Budget cap exceeded"),
                )
            return
        except AttributeError:
            continue


async def write_log(data: dict[str, Any]) -> None:
    for name in ("log_request", "create_request_log", "add_request_log", "write_log"):
        try:
            await call(store, name, data)
            return
        except AttributeError:
            continue


def usage_from_json(payload: dict[str, Any]) -> dict[str, int]:
    usage = payload.get("usage") or {}
    return {
        "prompt_tokens": int(usage.get("prompt_tokens", 0) or 0),
        "completion_tokens": int(usage.get("completion_tokens", 0) or 0),
        "total_tokens": int(usage.get("total_tokens", 0) or 0),
    }


def estimate_usage(body: dict[str, Any], text: str) -> dict[str, int]:
    prompt = json.dumps(body.get("messages", []), ensure_ascii=False)
    p = max(1, len(prompt) // 4)
    c = max(1, len(text) // 4)
    return {"prompt_tokens": p, "completion_tokens": c, "total_tokens": p + c}


def cost_for(channel: dict[str, Any], usage: dict[str, int]) -> float:
    return compute_cost_usd(
        int(usage.get("prompt_tokens", 0) or 0),
        int(usage.get("completion_tokens", 0) or 0),
        float(channel.get("input_price_per_1m", 0) or 0),
        float(channel.get("output_price_per_1m", 0) or 0),
    )


async def probe_channel(channel: dict[str, Any]) -> dict[str, Any]:
    models = channel.get("models", channel.get("model_names", [])) or []
    target = model_name(channel, models[0]) if models else "gpt-3.5-turbo"
    started = time.perf_counter()
    headers = {"User-Agent": "Mozilla/5.0"}
    if channel_key(channel):
        headers["Authorization"] = f"Bearer {channel_key(channel)}"
    async with httpx.AsyncClient(timeout=20, transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0")) as client:
        response = await client.post(
            f"{channel_url(channel)}/chat/completions",
            headers=headers,
            json={"model": target, "messages": [{"role": "user", "content": "ping"}],
                  "max_tokens": 1},
        )
    latency = round((time.perf_counter() - started) * 1000, 2)
    result = {"ok": response.status_code == 200, "status_code": response.status_code,
              "latency_ms": latency}
    for name in ("record_probe", "update_channel_health", "set_channel_health"):
        try:
            await call(store, name, channel.get("id"), result)
            break
        except AttributeError:
            continue
    return result


class ChannelBody(BaseModel):
    model_config = ConfigDict(extra="allow")
    name: str | None = None
    base_url: str | None = None
    api_key: str | None = None
    models: list[Any] = Field(default_factory=list)
    enabled: bool = True


class AliasBody(BaseModel):
    model_config = ConfigDict(extra="allow")
    name: str
    target: str | None = None
    model: str | None = None
    enabled: bool = True


class KeyBody(BaseModel):
    model_config = ConfigDict(extra="allow")
    name: str | None = None
    budget_usd: float | None = None
    enabled: bool = True


async def health_loop() -> None:
    while True:
        try:
            for channel in await all_channels():
                try:
                    await probe_channel(channel)
                except Exception:
                    pass
        finally:
            await asyncio.sleep(max(10, HEALTH_INTERVAL))


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(health_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="Prism AI Gateway", lifespan=lifespan)
if (ROOT / "static").exists():
    app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")


@app.get("/")
async def index():
    path = ROOT / "static" / "index.html"
    return FileResponse(path) if path.exists() else JSONResponse({"name": "Prism AI Gateway"})


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/v1/models")
async def models(_: dict[str, Any] = Depends(virtual_key)):
    return {"object": "list", "data": await public_models()}


@app.post("/v1/chat/completions")
async def completions(request: Request, key: dict[str, Any] = Depends(virtual_key)):
    try:
        body = await request.json()
    except Exception:
        return error("Invalid JSON body", 400)
    if not isinstance(body, dict):
        return error("JSON object body is required", 400)
    model = str(body.get("model", "")).strip()
    if not model:
        return error("model is required", 400)
    await enforce_budget(key, model=model)
    channel_list = await all_channels()
    options = await route(model, channel_list)
    if not options:
        return error("No healthy channel supports this model", 503)

    stream = bool(body.get("stream", False))
    unsupported = set()
    for channel, _ in options:
        unsupported.update(channel.get("strip_fields", channel.get("unsupported_fields", [])) or [])
    payload = {k: v for k, v in body.items() if k not in unsupported}
    last_error = "All upstream channels failed"

    for channel, upstream_model in options:
        if not channel_url(channel):
            continue
        outbound = dict(payload)
        outbound["model"] = upstream_model
        headers = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
        if channel_key(channel):
            headers["Authorization"] = f"Bearer {channel_key(channel)}"
        started = time.perf_counter()
        client = None
        response = None
        try:
            client = httpx.AsyncClient(
                timeout=httpx.Timeout(120, connect=10),
                transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"),
            )
            req = client.build_request(
                "POST", f"{channel_url(channel)}/chat/completions",
                headers=headers, json=outbound,
            )
            response = await client.send(req, stream=True)
            if response.status_code in (429, 502, 503, 504):
                last_error = f"Upstream returned {response.status_code}"
                router.report(int(channel["id"]), response.status_code, round((time.perf_counter() - started) * 1000))
                await response.aclose()
                await client.aclose()
                continue
            if response.status_code >= 400:
                detail = await response.aread()
                lat_ms = round((time.perf_counter() - started) * 1000)
                router.report(int(channel["id"]), response.status_code, lat_ms)
                await write_log({
                    "key_id": key.get("id"), "model": model, "actual_model": upstream_model,
                    "channel_id": channel.get("id"), "status_code": response.status_code,
                    "latency_ms": lat_ms, "error_msg": detail.decode("utf-8", "ignore")[:200], "stream": stream,
                })
                await response.aclose()
                await client.aclose()
                try:
                    err_content = json.loads(detail) if detail else {"error": {"message": "Upstream error"}}
                except json.JSONDecodeError:
                    err_content = {"error": {"message": detail.decode("utf-8", "ignore")[:500] or "Upstream error"}}
                return JSONResponse(
                    content=err_content,
                    status_code=response.status_code,
                )

            if stream:
                async def generate(resp=response, http_client=client, ch=channel, um=upstream_model, t0=started):
                    chunks: list[str] = []
                    usage: dict[str, int] = {}
                    try:
                        async for line in resp.aiter_lines():
                            if not line:
                                continue
                            chunks.append(line)
                            if line.startswith("data: "):
                                raw = line[6:]
                                if raw != "[DONE]":
                                    try:
                                        obj = json.loads(raw)
                                        u = usage_from_json(obj)
                                        if u.get("total_tokens"):
                                            usage.update(u)
                                    except json.JSONDecodeError:
                                        pass
                            yield (line + "\n\n").encode()
                    finally:
                        lat_ms = round((time.perf_counter() - t0) * 1000)
                        text = "\n".join(chunks)
                        if not usage.get("total_tokens"):
                            usage = estimate_usage(body, text)
                        router.report(int(ch["id"]), 200, lat_ms)
                        await write_log({
                            "key_id": key.get("id"), "model": model, "actual_model": um,
                            "channel_id": ch.get("id"), "usage": usage,
                            "cost_usd": cost_for(ch, usage), "latency_ms": lat_ms,
                            "status_code": 200, "stream": True,
                        })
                        await resp.aclose()
                        await http_client.aclose()

                return StreamingResponse(generate(), media_type="text/event-stream")

            raw = await response.aread()
            lat_ms = round((time.perf_counter() - started) * 1000)
            await response.aclose()
            await client.aclose()
            result = json.loads(raw)
            usage = usage_from_json(result)
            if not usage.get("total_tokens"):
                usage = estimate_usage(body, json.dumps(result))
                result["usage"] = usage
            cost = cost_for(channel, usage)
            router.report(int(channel["id"]), 200, lat_ms)
            await write_log({
                "key_id": key.get("id"), "model": model, "actual_model": upstream_model,
                "channel_id": channel.get("id"), "usage": usage, "cost_usd": cost,
                "latency_ms": lat_ms, "status_code": 200, "stream": False,
            })
            return JSONResponse(result)
        except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError) as exc:
            last_error = str(exc)
            router.report(int(channel["id"]), 502, round((time.perf_counter() - started) * 1000))
            if response is not None:
                try:
                    await response.aclose()
                except Exception:
                    pass
            if client is not None:
                try:
                    await client.aclose()
                except Exception:
                    pass
            continue
        except (json.JSONDecodeError, ValueError) as exc:
            last_error = str(exc)
            if response is not None:
                try:
                    await response.aclose()
                except Exception:
                    pass
            if client is not None:
                try:
                    await client.aclose()
                except Exception:
                    pass
            continue
    return error(last_error, 503)


@app.get("/admin/api/channels", dependencies=[Depends(admin)])
async def admin_channels():
    return [_mask_channel(ch) for ch in await list_entities("channels")]


@app.post("/admin/api/channels", dependencies=[Depends(admin)])
async def admin_create_channel(body: ChannelBody):
    data = body.model_dump(exclude_none=True)
    if not data.get("name") or not data.get("base_url"):
        raise HTTPException(400, detail="name and base_url are required")
    settings = store.get_settings()
    try:
        data["base_url"] = validate_upstream_url(data["base_url"], bool(settings.get("ssrf_protection", True)))
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc))
    try:
        return _mask_channel(as_dict(await create_entity("channels", data)))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, detail=f"Channel conflict: {exc}")


@app.put("/admin/api/channels/{ident}", dependencies=[Depends(admin)])
@app.patch("/admin/api/channels/{ident}", dependencies=[Depends(admin)])
async def admin_update_channel(ident: str, body: ChannelBody):
    data = body.model_dump(exclude_unset=True, exclude_none=True)
    if not data.get("api_key"):
        data.pop("api_key", None)
    settings = store.get_settings()
    if data.get("base_url"):
        try:
            data["base_url"] = validate_upstream_url(data["base_url"], bool(settings.get("ssrf_protection", True)))
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc))
    try:
        updated = await update_entity("channels", ident, data)
    except ValueError:
        raise HTTPException(400, detail="Invalid channel ID")
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, detail=f"Channel conflict: {exc}")
    if not updated:
        raise HTTPException(404, detail="Channel not found")
    return _mask_channel(as_dict(updated))


@app.delete("/admin/api/channels/{ident}", dependencies=[Depends(admin)])
async def admin_delete_channel(ident: str):
    try:
        deleted = await delete_entity("channels", ident)
    except ValueError:
        raise HTTPException(400, detail="Invalid channel ID")
    if not deleted:
        raise HTTPException(404, detail="Channel not found")
    return {"deleted": True}


@app.post("/admin/api/channels/{ident}/probe", dependencies=[Depends(admin)])
async def admin_probe_channel(ident: str):
    try:
        channel = await get_entity("channels", ident)
    except ValueError:
        raise HTTPException(400, detail="Invalid channel ID")
    if not channel:
        raise HTTPException(404, "Channel not found")
    settings = store.get_settings()
    try:
        validate_upstream_url(channel_url(channel), bool(settings.get("ssrf_protection", True)))
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc))
    return await probe_channel(channel)


@app.post("/admin/api/channels/probe-all", dependencies=[Depends(admin)])
async def admin_probe_all():
    result = []
    for channel in await all_channels():
        try:
            result.append({"id": channel.get("id"), **await probe_channel(channel)})
        except Exception as exc:
            result.append({"id": channel.get("id"), "ok": False, "error": str(exc)})
    return result


@app.get("/admin/api/aliases", dependencies=[Depends(admin)])
async def admin_aliases():
    return await list_entities("aliases")


@app.post("/admin/api/aliases", dependencies=[Depends(admin)])
async def admin_create_alias(body: AliasBody):
    return as_dict(await create_entity("aliases", body.model_dump(exclude_none=True)))


@app.put("/admin/api/aliases/{ident}", dependencies=[Depends(admin)])
@app.patch("/admin/api/aliases/{ident}", dependencies=[Depends(admin)])
async def admin_update_alias(ident: str, body: AliasBody):
    return as_dict(await update_entity("aliases", ident, body.model_dump(exclude_none=True)))


@app.delete("/admin/api/aliases/{ident}", dependencies=[Depends(admin)])
async def admin_delete_alias(ident: str):
    await delete_entity("aliases", ident)
    return {"deleted": True}


@app.get("/admin/api/keys", dependencies=[Depends(admin)])
async def admin_keys():
    return [_sanitize_key(item) for item in store.enrich_keys(await list_entities("keys"))]


@app.post("/admin/api/keys", dependencies=[Depends(admin)])
async def admin_create_key(body: KeyBody):
    token = "sk-prism-" + secrets.token_urlsafe(32)
    data = body.model_dump(exclude_none=True)
    data["token"] = token
    try:
        created = _sanitize_key(as_dict(await create_entity("keys", data)))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, detail=f"Key conflict: {exc}")
    created["key"] = token
    created["token"] = token
    return created


@app.put("/admin/api/keys/{ident}", dependencies=[Depends(admin)])
@app.patch("/admin/api/keys/{ident}", dependencies=[Depends(admin)])
async def admin_update_key(ident: str, body: KeyBody):
    try:
        updated = await update_entity("keys", ident, body.model_dump(exclude_unset=True, exclude_none=True))
    except ValueError:
        raise HTTPException(400, detail="Invalid key ID")
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, detail=f"Key conflict: {exc}")
    if not updated:
        raise HTTPException(404, detail="Key not found")
    return _sanitize_key(as_dict(updated))


@app.delete("/admin/api/keys/{ident}", dependencies=[Depends(admin)])
async def admin_delete_key(ident: str):
    try:
        deleted = await delete_entity("keys", ident)
    except ValueError:
        raise HTTPException(400, detail="Invalid key ID")
    if not deleted:
        raise HTTPException(404, detail="Key not found")
    return {"deleted": True}


@app.get("/admin/api/stats", dependencies=[Depends(admin)])
async def admin_stats():
    dash = store.dashboard_analytics("7d", "day")
    s = dash["summary"]
    return {
        "requests": s["total_requests"],
        "channels": s["total_channels"],
        "aliases": s["total_aliases"],
        "keys": s["total_keys"],
        **s,
    }


@app.get("/admin/api/dashboard", dependencies=[Depends(admin)])
async def admin_dashboard(range: str = "7d", granularity: str = "day"):
    return store.dashboard_analytics(range, granularity)


@app.get("/admin/api/settings", dependencies=[Depends(admin)])
async def admin_get_settings():
    return store.get_settings()


@app.put("/admin/api/settings", dependencies=[Depends(admin)])
async def admin_put_settings(request: Request):
    data = await request.json()
    updated = store.update_settings(data if isinstance(data, dict) else {})
    budget.global_daily_cap_usd = float(updated.get("global_daily_cap_usd", 0) or 0)
    return updated


@app.post("/admin/api/playground", dependencies=[Depends(admin)])
async def admin_playground(request: Request):
    body = await request.json()
    model = str(body.get("model", "")).strip()
    messages = body.get("messages") or []
    if not model or not messages:
        raise HTTPException(400, detail="model and messages are required")
    channel_list = await all_channels()
    options = await route(model, channel_list)
    if not options:
        raise HTTPException(503, detail="No healthy channel supports this model")

    max_tokens = int(body.get("max_tokens", 1024) or 1024)
    temperature = body.get("temperature")
    last_err = "All channels failed"
    for channel, upstream_model in options:
        if not channel_url(channel):
            continue
        outbound: dict[str, Any] = {
            "model": upstream_model,
            "messages": messages,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if temperature is not None:
            outbound["temperature"] = float(temperature)
        headers = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
        if channel_key(channel):
            headers["Authorization"] = f"Bearer {channel_key(channel)}"
        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(120, connect=10),
                transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"),
            ) as client:
                resp = await client.post(f"{channel_url(channel)}/chat/completions", headers=headers, json=outbound)
            lat_ms = round((time.perf_counter() - started) * 1000)
            if resp.status_code in (429, 502, 503, 504):
                last_err = f"HTTP {resp.status_code}"
                router.report(int(channel["id"]), resp.status_code, lat_ms)
                continue
            if resp.status_code >= 400:
                last_err = f"HTTP {resp.status_code}: {resp.text[:160]}"
                router.report(int(channel["id"]), resp.status_code, lat_ms)
                continue
            data = resp.json()
            usage = usage_from_json(data)
            reply = ((data.get("choices") or [{}])[0].get("message") or {}).get("content", "")
            if not usage.get("total_tokens"):
                usage = estimate_usage(outbound, reply)
            cost = cost_for(channel, usage)
            router.report(int(channel["id"]), 200, lat_ms)
            await write_log({
                "key_id": None, "model": model, "actual_model": upstream_model,
                "channel_id": channel.get("id"), "usage": usage, "cost_usd": cost,
                "latency_ms": lat_ms, "status_code": 200, "stream": False,
            })
            return {
                "ok": True,
                "content": reply,
                "channel_name": channel.get("name"),
                "requested_model": model,
                "actual_model": upstream_model,
                "latency_ms": lat_ms,
                "usage": usage,
                "cost_usd": cost,
            }
        except Exception as exc:
            last_err = str(exc)
            continue
    raise HTTPException(503, detail=last_err)


@app.get("/admin/api/export/logs.csv", dependencies=[Depends(admin)])
async def admin_export_logs_csv(limit: int = 1000):
    items = store.get_logs(limit=min(max(limit, 1), 5000))
    buf = io.StringIO()
    cols = ["id", "ts", "channel_name", "key_name", "requested_model", "actual_model", "status_code", "latency_ms", "prompt_tokens", "completion_tokens", "cost_usd", "is_stream", "error_msg"]
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    writer.writeheader()
    for row in items:
        writer.writerow(row)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=prism-gateway-logs.csv"},
    )


@app.get("/admin/api/logs", dependencies=[Depends(admin)])
async def admin_logs(limit: int = 100, model: str = "", status: str = "", channel_id: int | None = None):
    return store.get_logs(limit=min(max(limit, 1), 1000), model=model, status=status, channel_id=channel_id)
