import csv
import hashlib
import importlib.util
import io
import os
import socket
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

from app.core import (
    BudgetGuard,
    GatewayStore,
    SmartRouter,
    compute_cost_usd,
    validate_upstream_url,
)

HAS_FASTAPI = (
    importlib.util.find_spec("fastapi") is not None
    and importlib.util.find_spec("httpx") is not None
)
REQUIRE_API_TESTS = os.getenv("PRISM_REQUIRE_API_TESTS", "").strip() in ("1", "true", "yes")


def _fake_public_getaddrinfo(host, port, *args, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port or 443))]


def _fake_private_getaddrinfo(ip_addr):
    family = socket.AF_INET6 if ":" in ip_addr else socket.AF_INET

    def _resolver(host, port, *args, **kwargs):
        return [(family, socket.SOCK_STREAM, 6, "", (ip_addr, port or 443))]

    return _resolver


class CostComputationTests(unittest.TestCase):
    def test_compute_cost_usd_accuracy(self):
        # 1M prompt @ $2.50 + 500k completion @ $10.00 = $7.50
        self.assertEqual(compute_cost_usd(1_000_000, 500_000, 2.5, 10.0), 7.5)
        # Small token counts retain precision
        self.assertAlmostEqual(compute_cost_usd(1000, 2000, 1.0, 3.0), 0.007, places=10)
        # Zero and negative inputs clamp safely to zero
        self.assertEqual(compute_cost_usd(0, 0, 2.5, 10.0), 0.0)
        self.assertEqual(compute_cost_usd(-500, -100, 2.5, 10.0), 0.0)
        self.assertEqual(compute_cost_usd(1000, 1000, 0.0, 0.0), 0.0)


class UpstreamUrlValidationTests(unittest.TestCase):
    def test_allows_public_https_and_http_urls_offline(self):
        with patch("app.core.socket.getaddrinfo", side_effect=_fake_public_getaddrinfo):
            self.assertEqual(
                validate_upstream_url("https://api.openai.com/v1/"),
                "https://api.openai.com/v1",
            )
            self.assertEqual(
                validate_upstream_url("http://public-relay.example.com:8080/v1/"),
                "http://public-relay.example.com:8080/v1",
            )

    def test_blocks_private_loopback_metadata_and_non_global_ips(self):
        blocked_urls = [
            "http://127.0.0.1:8080/v1",
            "http://localhost:11434/v1",
            "http://sub.localhost/v1",
            "http://169.254.169.254/latest/meta-data",
            "http://metadata.google.internal/computeMetadata/v1",
            "http://host.docker.internal:11434/v1",
            "http://printer.local/v1",
            "http://10.0.0.5/v1",
            "http://172.16.0.10/v1",
            "http://192.168.1.50/v1",
            "http://100.64.0.1/v1",
            "http://0.0.0.0:8088/v1",
            "http://[::1]:8080/v1",
            "http://[fe80::1]/v1",
            "http://[fc00::1]/v1",
            "http://[::ffff:127.0.0.1]/v1",
            "http://[::ffff:169.254.169.254]/v1",
        ]
        for url in blocked_urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    validate_upstream_url(url, ssrf_protection=True)

    def test_blocks_dns_resolving_to_private_or_metadata_ip(self):
        for resolved_ip in ("127.0.0.1", "169.254.169.254", "10.1.2.3", "192.168.0.1", "::1", "::ffff:10.0.0.1"):
            with self.subTest(resolved_ip=resolved_ip):
                with patch("app.core.socket.getaddrinfo", side_effect=_fake_private_getaddrinfo(resolved_ip)):
                    with self.assertRaises(ValueError):
                        validate_upstream_url("https://rebind.example.com/v1", ssrf_protection=True)

    def test_blocks_invalid_schemes_userinfo_fragments_and_control_chars(self):
        invalid_urls = [
            "",
            "   ",
            "file:///etc/passwd",
            "ftp://example.com/v1",
            "gopher://example.com:70/1",
            "https://user:pass@api.openai.com/v1",
            "https://api.openai.com/v1#frag",
            "https://api.openai.com/v1\nX-Injected: true",
            "https:///no-host",
            "https://api.openai.com:99999/v1",
        ]
        for url in invalid_urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    validate_upstream_url(url, ssrf_protection=True)

    def test_allows_local_ollama_when_ssrf_protection_disabled(self):
        self.assertEqual(
            validate_upstream_url("http://127.0.0.1:11434/v1/", ssrf_protection=False),
            "http://127.0.0.1:11434/v1",
        )


class GatewayStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_prism.db")
        self.store = GatewayStore(self.db_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_channel_crud_and_probe_recording(self):
        ch = self.store.create_channel(
            name="Primary-OpenAI",
            base_url="https://api.openai.com/v1",
            api_key="sk-upstream-test-secret",
            provider_type="openai",
            models=["gpt-4o", "gpt-4o-mini"],
            priority=10,
            weight=5,
            max_concurrency=4,
            input_price_per_1m=2.5,
            output_price_per_1m=10.0,
        )
        self.assertEqual(ch["name"], "Primary-OpenAI")
        self.assertEqual(ch["models"], ["gpt-4o", "gpt-4o-mini"])
        self.assertEqual(ch["priority"], 10)
        self.assertEqual(ch["weight"], 5)
        self.assertEqual(ch["enabled"], 1)

        # Duplicate channel name raises IntegrityError
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.create_channel(
                name="Primary-OpenAI",
                base_url="https://api.openai.com/v1",
                api_key="sk-other",
            )

        fetched = self.store.get_channel(ch["id"])
        self.assertEqual(fetched["id"], ch["id"])

        updated = self.store.update_channel(ch["id"], priority=5, enabled=False, models=["gpt-4o"])
        self.assertEqual(updated["priority"], 5)
        self.assertEqual(updated["enabled"], 0)
        self.assertEqual(updated["models"], ["gpt-4o"])

        self.assertEqual(len(self.store.list_channels(enabled_only=True)), 0)
        self.assertEqual(len(self.store.list_channels(enabled_only=False)), 1)

        probed = self.store.record_probe(ch["id"], {"ok": True, "status_code": 200, "latency_ms": 123.7})
        self.assertEqual(probed["last_status"], "ok")
        self.assertEqual(probed["last_latency_ms"], 124)

        probed_fail = self.store.record_probe(ch["id"], {"ok": False, "status_code": 502, "latency_ms": 45.2})
        self.assertEqual(probed_fail["last_status"], "http_502")
        self.assertEqual(probed_fail["last_latency_ms"], 45)

        self.assertTrue(self.store.delete_channel(ch["id"]))
        self.assertFalse(self.store.delete_channel(ch["id"]))
        self.assertIsNone(self.store.get_channel(ch["id"]))

    def test_alias_crud_and_upsert(self):
        created = self.store.create_alias(name="smart-default", targets="gpt-4o, deepseek-chat", enabled=True)
        self.assertEqual(created["alias_name"], "smart-default")
        self.assertEqual(created["target_models"], ["gpt-4o", "deepseek-chat"])
        self.assertEqual(created["enabled"], 1)

        updated = self.store.update_alias("smart-default", target_models=["gpt-4o-mini"], enabled=False)
        self.assertEqual(updated["target_models"], ["gpt-4o-mini"])
        self.assertEqual(updated["enabled"], 0)
        self.assertEqual(len(self.store.list_aliases(enabled_only=True)), 0)
        self.assertEqual(len(self.store.list_aliases(enabled_only=False)), 1)

        self.assertTrue(self.store.delete_alias("smart-default"))
        self.assertFalse(self.store.delete_alias("smart-default"))
        self.assertIsNone(self.store.get_alias("smart-default"))

    def test_virtual_key_hashing_masking_lookup_and_enrichment(self):
        raw_key, key_row = self.store.create_virtual_key(
            "dev-team",
            allowed_models=["smart-default", "gpt-4o"],
            daily_budget_usd=5.0,
            monthly_budget_usd=50.0,
            rpm_limit=30,
        )
        self.assertTrue(raw_key.startswith("sk-prism-"))
        expected_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        self.assertEqual(key_row["key_hash"], expected_hash)
        self.assertNotEqual(key_row["key_hash"], raw_key)
        self.assertEqual(key_row["raw_key_masked"], raw_key[:14] + "..." + raw_key[-4:])
        self.assertEqual(key_row["allowed_models"], ["smart-default", "gpt-4o"])

        looked_up = self.store.lookup_virtual_key(raw_key)
        self.assertIsNotNone(looked_up)
        self.assertEqual(looked_up["id"], key_row["id"])
        self.assertIsNone(self.store.lookup_virtual_key("sk-prism-wrong-token"))

        # Log requests and verify enrichment + spend aggregation
        ch = self.store.create_channel(
            name="Ch1",
            base_url="https://api.example.com/v1",
            api_key="sk-1",
            models=["gpt-4o"],
        )
        self.store.log_request(
            virtual_key_id=key_row["id"],
            channel_id=ch["id"],
            requested_model="smart-default",
            actual_model="gpt-4o",
            status_code=200,
            latency_ms=150,
            prompt_tokens=100,
            completion_tokens=200,
            cost_usd=0.125,
            is_stream=False,
        )
        self.store.log_request(
            virtual_key_id=key_row["id"],
            channel_id=ch["id"],
            requested_model="smart-default",
            actual_model="gpt-4o",
            status_code=500,
            latency_ms=300,
            prompt_tokens=0,
            completion_tokens=0,
            cost_usd=0.0,
            error_msg="upstream boom",
            is_stream=True,
        )

        # Spend aggregation works immediately even within same timestamp tick
        now = time.time()
        self.assertAlmostEqual(self.store.spend(key_row["id"], now - 3600), 0.125, places=6)
        self.assertAlmostEqual(self.store.global_spend(now - 3600), 0.125, places=6)

        enriched = self.store.enrich_keys(self.store.list_virtual_keys())
        self.assertEqual(len(enriched), 1)
        self.assertEqual(enriched[0]["total_requests"], 2)
        self.assertEqual(enriched[0]["total_tokens"], 300)
        self.assertAlmostEqual(enriched[0]["today_spend_usd"], 0.125, places=6)
        self.assertAlmostEqual(enriched[0]["month_spend_usd"], 0.125, places=6)

        # Log filtering
        all_logs = self.store.get_logs(limit=10)
        self.assertEqual(len(all_logs), 2)
        self.assertEqual(all_logs[0]["channel_name"], "Ch1")
        self.assertEqual(all_logs[0]["key_name"], "dev-team")
        self.assertEqual(len(self.store.get_logs(status="ok")), 1)
        self.assertEqual(len(self.store.get_logs(status="error")), 1)
        self.assertEqual(len(self.store.get_logs(status="500")), 1)
        self.assertEqual(len(self.store.get_logs(model="gpt-4o")), 2)
        self.assertEqual(len(self.store.get_logs(channel_id=ch["id"])), 2)

        # Analytics & dashboard summary
        dash = self.store.dashboard_analytics("7d", "day")
        self.assertEqual(dash["summary"]["total_requests"], 2)
        self.assertEqual(dash["summary"]["success_requests"], 1)
        self.assertEqual(dash["summary"]["error_requests"], 1)
        self.assertEqual(dash["summary"]["total_tokens"], 300)
        self.assertAlmostEqual(dash["summary"]["today_cost_usd"], 0.125, places=6)
        self.assertEqual(len(dash["model_distribution"]), 1)
        self.assertEqual(len(dash["channels_health"]), 1)

        summary = self.store.analytics_summary()
        self.assertEqual(summary["24h"]["requests"], 2)
        self.assertAlmostEqual(summary["24h"]["error_rate"], 0.5, places=4)

        # Disabling virtual key prevents lookup
        self.store.update_virtual_key(key_row["id"], enabled=False)
        self.assertIsNone(self.store.lookup_virtual_key(raw_key))

        # Deleting virtual key
        self.assertTrue(self.store.delete_virtual_key(key_row["id"]))
        self.assertFalse(self.store.delete_virtual_key(key_row["id"]))

    def test_settings_persistence(self):
        defaults = self.store.get_settings()
        self.assertTrue(defaults["ssrf_protection"])
        self.assertEqual(defaults["gateway_name"], "Prism AI Gateway")

        updated = self.store.update_settings({
            "global_daily_cap_usd": 12.5,
            "ssrf_protection": False,
            "gateway_name": "My HomeLab Gateway",
            "ignored_unknown_key": "nope",
        })
        self.assertEqual(updated["global_daily_cap_usd"], 12.5)
        self.assertFalse(updated["ssrf_protection"])
        self.assertEqual(updated["gateway_name"], "My HomeLab Gateway")
        self.assertNotIn("ignored_unknown_key", updated)


class SmartRouterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.store = GatewayStore(os.path.join(self.tmpdir.name, "router.db"))
        self.router = SmartRouter(self.store)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_priority_and_weight_selection(self):
        c_low_prio = self.store.create_channel(
            name="Backup", base_url="https://b.example/v1", api_key="k",
            models=["gpt-4o"], priority=50, weight=10,
        )
        c_high_prio_light = self.store.create_channel(
            name="Primary-Light", base_url="https://p1.example/v1", api_key="k",
            models=["gpt-4o"], priority=10, weight=1,
        )
        c_high_prio_heavy = self.store.create_channel(
            name="Primary-Heavy", base_url="https://p2.example/v1", api_key="k",
            models=["gpt-4o"], priority=10, weight=5,
        )
        # Disabled channel must never be selected
        self.store.create_channel(
            name="Disabled", base_url="https://d.example/v1", api_key="k",
            models=["gpt-4o"], priority=1, weight=100, enabled=False,
        )

        selected = self.router.candidates("gpt-4o")
        names = [ch["name"] for ch, _ in selected]
        self.assertEqual(names, ["Primary-Heavy", "Primary-Light", "Backup"])
        self.assertEqual(selected[0][0]["id"], c_high_prio_heavy["id"])
        self.assertEqual(selected[1][0]["id"], c_high_prio_light["id"])
        self.assertEqual(selected[2][0]["id"], c_low_prio["id"])

    def test_model_alias_expansion_and_wildcard_channel(self):
        self.store.create_channel(
            name="Claude-Ch", base_url="https://c.example/v1", api_key="k",
            models=["claude-3.7-sonnet"], priority=20,
        )
        self.store.create_channel(
            name="GPT-Ch", base_url="https://g.example/v1", api_key="k",
            models=["gpt-4o"], priority=20,
        )
        self.store.create_channel(
            name="Wildcard-Ch", base_url="https://w.example/v1", api_key="k",
            models=["*"], priority=90,
        )
        self.store.upsert_alias("smart-default", ["gpt-4o", "claude-3.7-sonnet"], enabled=True)

        selected = self.router.candidates("smart-default")
        pairs = [(ch["name"], model) for ch, model in selected]
        self.assertEqual(pairs[0], ("GPT-Ch", "gpt-4o"))
        self.assertEqual(pairs[1], ("Wildcard-Ch", "gpt-4o"))
        self.assertEqual(pairs[2], ("Claude-Ch", "claude-3.7-sonnet"))
        self.assertEqual(pairs[3], ("Wildcard-Ch", "claude-3.7-sonnet"))

        # Disabled alias is NOT expanded
        self.store.upsert_alias("smart-default", ["gpt-4o"], enabled=False)
        disabled_pairs = [(ch["name"], model) for ch, model in self.router.candidates("smart-default")]
        self.assertEqual(disabled_pairs, [("Wildcard-Ch", "smart-default")])

    def test_429_and_502_cooldown_failover_and_expiry(self):
        primary = self.store.create_channel(
            name="Primary", base_url="https://p.example/v1", api_key="k",
            models=["gpt-4o"], priority=10,
        )
        backup = self.store.create_channel(
            name="Backup", base_url="https://b.example/v1", api_key="k",
            models=["gpt-4o"], priority=20,
        )

        # Report 429 on primary -> 1st failure -> 30s cooldown -> skipped in candidates
        self.router.report(primary["id"], 429, latency_ms=80)
        p_after_429 = self.store.get_channel(primary["id"])
        self.assertEqual(p_after_429["fail_count"], 1)
        self.assertEqual(p_after_429["last_status"], "429")
        self.assertGreater(p_after_429["cooldown_until"], time.time() + 20)

        cands = self.router.candidates("gpt-4o")
        self.assertEqual([ch["id"] for ch, _ in cands], [backup["id"]])

        # Report 502 on primary -> 2nd failure -> 60s cooldown; 3rd -> 180s cooldown
        self.router.report(primary["id"], 502, latency_ms=100)
        p_after_502 = self.store.get_channel(primary["id"])
        self.assertEqual(p_after_502["fail_count"], 2)
        self.assertGreater(p_after_502["cooldown_until"], time.time() + 50)

        self.router.report(primary["id"], 503, latency_ms=100)
        p_after_503 = self.store.get_channel(primary["id"])
        self.assertEqual(p_after_503["fail_count"], 3)
        self.assertGreater(p_after_503["cooldown_until"], time.time() + 170)

        # Simulate cooldown expiry -> primary becomes eligible again
        self.store.update_channel(primary["id"], cooldown_until=time.time() - 1)
        cands_after_expiry = self.router.candidates("gpt-4o")
        self.assertIn(primary["id"], [ch["id"] for ch, _ in cands_after_expiry])

        # Recovery resets fail_count and cooldown_until
        self.router.report(primary["id"], 200, latency_ms=42)
        recovered = self.store.get_channel(primary["id"])
        self.assertEqual(recovered["fail_count"], 0)
        self.assertEqual(recovered["cooldown_until"], 0)
        self.assertEqual(recovered["last_status"], "ok")
        self.assertEqual(recovered["last_latency_ms"], 42)
        self.assertEqual(self.router.candidates("gpt-4o")[0][0]["id"], primary["id"])

    async def test_acquire_route_and_lookup_error(self):
        self.store.create_channel(
            name="OnlyCh", base_url="https://o.example/v1", api_key="k",
            models=["gpt-4o"], priority=10, max_concurrency=2,
        )
        route = await self.router.acquire("gpt-4o")
        try:
            self.assertEqual(route.real_model, "gpt-4o")
            route.report(200, 55)
        finally:
            route.semaphore.release()

        with self.assertRaises(LookupError):
            await self.router.acquire("nonexistent-model")


class BudgetGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.store = GatewayStore(os.path.join(self.tmpdir.name, "budget.db"))
        self.ch = self.store.create_channel(
            name="Ch", base_url="https://api.example/v1", api_key="k", models=["gpt-4o", "gpt-4o-mini"],
        )

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_enforces_key_daily_and_monthly_caps(self):
        _, key = self.store.create_virtual_key(
            "capped-key", daily_budget_usd=1.0, monthly_budget_usd=2.5,
        )
        guard = BudgetGuard(self.store, global_daily_cap_usd=0.0)

        # Under cap allowed
        res = guard.check(key, "gpt-4o", 0.5)
        self.assertTrue(res["allowed"])

        # Spend $0.80 today
        self.store.log_request(
            virtual_key_id=key["id"], channel_id=self.ch["id"],
            requested_model="gpt-4o", actual_model="gpt-4o",
            status_code=200, cost_usd=0.80,
        )
        # Exact cap (0.80 + 0.20 = 1.00) allowed
        self.assertTrue(guard.check(key, "gpt-4o", 0.20)["allowed"])
        # Over daily cap (0.80 + 0.21 > 1.00) blocked with 402
        over_daily = guard.check(key, "gpt-4o", 0.21)
        self.assertFalse(over_daily["allowed"])
        self.assertEqual(over_daily["status"], 402)
        self.assertIn("daily budget", over_daily["reason"])

        # Raise daily cap to test monthly cap enforcement
        self.store.update_virtual_key(key["id"], daily_budget_usd=10.0)
        self.store.log_request(
            virtual_key_id=key["id"], channel_id=self.ch["id"],
            requested_model="gpt-4o", actual_model="gpt-4o",
            status_code=200, cost_usd=1.80,
        )
        # Monthly spend is now 2.60 > 2.50
        over_monthly = guard.check(key, "gpt-4o", 0.0)
        self.assertFalse(over_monthly["allowed"])
        self.assertEqual(over_monthly["status"], 402)
        self.assertIn("monthly budget", over_monthly["reason"])

    def test_enforces_global_daily_cap_from_settings_and_explicit_arg(self):
        _, key1 = self.store.create_virtual_key("k1", daily_budget_usd=100.0)
        _, key2 = self.store.create_virtual_key("k2", daily_budget_usd=100.0)
        self.store.update_settings({"global_daily_cap_usd": 1.5})

        # Loads persisted global cap from SQLite settings when arg is None
        guard = BudgetGuard(self.store)
        self.assertEqual(guard.global_daily_cap_usd, 1.5)

        self.store.log_request(
            virtual_key_id=key1["id"], channel_id=self.ch["id"],
            requested_model="gpt-4o", actual_model="gpt-4o",
            status_code=200, cost_usd=1.40,
        )
        # Key2 has $0 spend of its own, but global spend is $1.40 -> +$0.20 exceeds $1.50
        res = guard.check(key2, "gpt-4o", 0.20)
        self.assertFalse(res["allowed"])
        self.assertEqual(res["status"], 402)
        self.assertIn("global daily budget", res["reason"])

    def test_enforces_rpm_limit_and_window_expiry(self):
        _, key = self.store.create_virtual_key("rpm-key", rpm_limit=2)
        guard = BudgetGuard(self.store, global_daily_cap_usd=0.0)

        t0 = 1_700_000_000.0
        with patch("app.core._now", return_value=t0):
            self.assertTrue(guard.check(key, "gpt-4o")["allowed"])
            self.assertTrue(guard.check(key, "gpt-4o")["allowed"])
            blocked = guard.check(key, "gpt-4o")
            self.assertFalse(blocked["allowed"])
            self.assertEqual(blocked["status"], 429)
            self.assertIn("RPM", blocked["reason"])

        # After 61 seconds, window clears and requests are allowed again
        with patch("app.core._now", return_value=t0 + 61.0):
            self.assertTrue(guard.check(key, "gpt-4o")["allowed"])

    def test_enforces_allowed_models_and_disabled_keys(self):
        self.store.upsert_alias("smart-default", ["gpt-4o", "gpt-4o-mini"], enabled=True)
        _, key = self.store.create_virtual_key("restricted", allowed_models=["gpt-4o"])
        guard = BudgetGuard(self.store, global_daily_cap_usd=0.0)

        self.assertTrue(guard.check(key, "gpt-4o")["allowed"])
        # Alias whose target includes an allowed model is permitted
        self.assertTrue(guard.check(key, "smart-default")["allowed"])

        denied = guard.check(key, "claude-3.7-sonnet")
        self.assertFalse(denied["allowed"])
        self.assertEqual(denied["status"], 403)

        self.store.update_virtual_key(key["id"], enabled=False)
        disabled = guard.check(key, "gpt-4o")
        self.assertFalse(disabled["allowed"])
        self.assertEqual(disabled["status"], 403)


if HAS_FASTAPI:
    os.environ.setdefault(
        "PRISM_DB_PATH",
        os.path.join(tempfile.gettempdir(), "prism_test_bootstrap.db"),
    )
    import httpx
    import app.main as gateway_main

    _REAL_ASYNC_CLIENT = httpx.AsyncClient

    def _make_mock_upstream_factory(handler):
        def _factory(*args, **kwargs):
            return _REAL_ASYNC_CLIENT(transport=httpx.MockTransport(handler))

        return _factory

    class FastAPIGatewayTests(unittest.IsolatedAsyncioTestCase):
        def setUp(self):
            self.tmpdir = tempfile.TemporaryDirectory()
            self.db_path = os.path.join(self.tmpdir.name, "api_prism.db")
            self._orig_store = gateway_main.store
            self._orig_router = gateway_main.router
            self._orig_budget = gateway_main.budget
            self._orig_admin_token = gateway_main.ADMIN_TOKEN

            gateway_main.store = GatewayStore(self.db_path)
            gateway_main.router = SmartRouter(gateway_main.store)
            gateway_main.budget = BudgetGuard(gateway_main.store, global_daily_cap_usd=0.0)
            gateway_main.ADMIN_TOKEN = "test-admin-secret-token"
            self.admin_headers = {"Authorization": f"Bearer {gateway_main.ADMIN_TOKEN}"}

        def tearDown(self):
            gateway_main.store = self._orig_store
            gateway_main.router = self._orig_router
            gateway_main.budget = self._orig_budget
            gateway_main.ADMIN_TOKEN = self._orig_admin_token
            self.tmpdir.cleanup()

        def _client(self):
            return _REAL_ASYNC_CLIENT(
                transport=httpx.ASGITransport(app=gateway_main.app),
                base_url="http://test",
            )

        async def test_health_and_admin_auth_guards(self):
            async with self._client() as client:
                r = await client.get("/health")
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.json(), {"status": "ok"})

                # Missing / wrong admin token rejected
                self.assertEqual((await client.get("/admin/api/channels")).status_code, 401)
                self.assertEqual(
                    (await client.get("/admin/api/channels", headers={"Authorization": "Bearer wrong"})).status_code,
                    401,
                )

                # Valid Bearer or X-Admin-Token accepted
                self.assertEqual((await client.get("/admin/api/channels", headers=self.admin_headers)).status_code, 200)
                self.assertEqual(
                    (await client.get("/admin/api/channels", headers={"X-Admin-Token": gateway_main.ADMIN_TOKEN})).status_code,
                    200,
                )

                # Empty configured ADMIN_TOKEN must never grant access
                gateway_main.ADMIN_TOKEN = ""
                self.assertEqual(
                    (await client.get("/admin/api/channels", headers={"X-Admin-Token": ""})).status_code,
                    401,
                )

        async def test_admin_channels_crud_ssrf_and_masking(self):
            async with self._client() as client:
                # SSRF blocks cloud metadata URL
                r_ssrf = await client.post(
                    "/admin/api/channels",
                    headers=self.admin_headers,
                    json={
                        "name": "Evil-Metadata",
                        "base_url": "http://169.254.169.254/latest",
                        "api_key": "sk-evil",
                        "models": ["gpt-4o"],
                    },
                )
                self.assertEqual(r_ssrf.status_code, 400)

                # Missing required fields -> 400
                r_bad = await client.post("/admin/api/channels", headers=self.admin_headers, json={})
                self.assertEqual(r_bad.status_code, 400)

                with patch("app.core.socket.getaddrinfo", side_effect=_fake_public_getaddrinfo):
                    r_create = await client.post(
                        "/admin/api/channels",
                        headers=self.admin_headers,
                        json={
                            "name": "OpenAI-Main",
                            "base_url": "https://api.openai.com/v1/",
                            "api_key": "sk-upstream-1234567890abcdef",
                            "models": ["gpt-4o", "gpt-4o-mini"],
                            "priority": 10,
                            "input_price_per_1m": 2.5,
                            "output_price_per_1m": 10.0,
                        },
                    )
                self.assertEqual(r_create.status_code, 200)
                ch = r_create.json()
                self.assertNotIn("api_key", ch)
                self.assertIn("api_key_masked", ch)
                self.assertEqual(ch["base_url"], "https://api.openai.com/v1")

                # Duplicate name -> 409 Conflict
                with patch("app.core.socket.getaddrinfo", side_effect=_fake_public_getaddrinfo):
                    r_dup = await client.post(
                        "/admin/api/channels",
                        headers=self.admin_headers,
                        json={
                            "name": "OpenAI-Main",
                            "base_url": "https://api.openai.com/v1",
                            "api_key": "sk-other",
                            "models": ["gpt-4o"],
                        },
                    )
                self.assertEqual(r_dup.status_code, 409)

                # Partial PATCH must NOT wipe models or api_key
                r_patch = await client.patch(
                    f"/admin/api/channels/{ch['id']}",
                    headers=self.admin_headers,
                    json={"priority": 5},
                )
                self.assertEqual(r_patch.status_code, 200)
                patched = r_patch.json()
                self.assertEqual(patched["priority"], 5)
                self.assertEqual(patched["models"], ["gpt-4o", "gpt-4o-mini"])
                self.assertNotIn("api_key", patched)

                # Delete channel
                r_del = await client.delete(f"/admin/api/channels/{ch['id']}", headers=self.admin_headers)
                self.assertEqual(r_del.status_code, 200)
                self.assertEqual(r_del.json(), {"deleted": True})
                self.assertEqual(
                    (await client.delete(f"/admin/api/channels/{ch['id']}", headers=self.admin_headers)).status_code,
                    404,
                )

        async def test_aliases_keys_and_v1_models_visibility(self):
            async with self._client() as client:
                with patch("app.core.socket.getaddrinfo", side_effect=_fake_public_getaddrinfo):
                    await client.post(
                        "/admin/api/channels",
                        headers=self.admin_headers,
                        json={"name": "EnabledCh", "base_url": "https://a.example/v1", "models": ["gpt-4o"], "enabled": True},
                    )
                    await client.post(
                        "/admin/api/channels",
                        headers=self.admin_headers,
                        json={"name": "DisabledCh", "base_url": "https://b.example/v1", "models": ["secret-disabled-model"], "enabled": False},
                    )

                await client.post(
                    "/admin/api/aliases",
                    headers=self.admin_headers,
                    json={"name": "smart-default", "target_models": ["gpt-4o"], "enabled": True},
                )
                await client.post(
                    "/admin/api/aliases",
                    headers=self.admin_headers,
                    json={"name": "disabled-alias", "target_models": ["gpt-4o"], "enabled": False},
                )

                r_key = await client.post(
                    "/admin/api/keys",
                    headers=self.admin_headers,
                    json={"name": "app-key", "daily_budget_usd": 5.0},
                )
                self.assertEqual(r_key.status_code, 200)
                key_data = r_key.json()
                raw_token = key_data["key"]
                self.assertTrue(raw_token.startswith("sk-prism-"))
                self.assertNotIn("key_hash", key_data)

                # List keys must never leak plaintext key or key_hash
                listed_keys = (await client.get("/admin/api/keys", headers=self.admin_headers)).json()
                self.assertEqual(len(listed_keys), 1)
                self.assertNotIn("token", listed_keys[0])
                self.assertNotIn("key_hash", listed_keys[0])

                # /v1/models requires valid virtual key
                self.assertEqual((await client.get("/v1/models")).status_code, 401)
                r_models = await client.get("/v1/models", headers={"Authorization": f"Bearer {raw_token}"})
                self.assertEqual(r_models.status_code, 200)
                model_ids = [m["id"] for m in r_models.json()["data"]]
                self.assertIn("gpt-4o", model_ids)
                self.assertIn("smart-default", model_ids)
                self.assertNotIn("secret-disabled-model", model_ids)
                self.assertNotIn("disabled-alias", model_ids)

                # Disabling key immediately revokes access
                r_disable = await client.put(
                    f"/admin/api/keys/{key_data['id']}",
                    headers=self.admin_headers,
                    json={"enabled": False},
                )
                self.assertEqual(r_disable.status_code, 200)
                self.assertEqual(
                    (await client.get("/v1/models", headers={"Authorization": f"Bearer {raw_token}"})).status_code,
                    401,
                )

        async def test_chat_completions_failover_budget_allowlist_and_csv_export(self):
            gateway_main.store.create_channel(
                name="Primary", base_url="https://primary.example/v1", api_key="sk-p",
                models=["gpt-4o"], priority=10, input_price_per_1m=1.0, output_price_per_1m=2.0,
            )
            gateway_main.store.create_channel(
                name="Backup", base_url="https://backup.example/v1", api_key="sk-b",
                models=["gpt-4o"], priority=20, input_price_per_1m=1.0, output_price_per_1m=2.0,
            )
            raw_key, key_row = gateway_main.store.create_virtual_key(
                "client-key",
                allowed_models=["gpt-4o"],
                daily_budget_usd=0.05,
                rpm_limit=5,
            )
            vkey_headers = {"Authorization": f"Bearer {raw_key}"}

            calls = []

            def upstream_handler(request: httpx.Request) -> httpx.Response:
                calls.append(str(request.url))
                if "primary.example" in str(request.url):
                    return httpx.Response(429, json={"error": {"message": "rate limited"}})
                return httpx.Response(
                    200,
                    json={
                        "id": "chatcmpl-backup",
                        "object": "chat.completion",
                        "model": "gpt-4o",
                        "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok from backup"}}],
                        "usage": {"prompt_tokens": 1000, "completion_tokens": 2000, "total_tokens": 3000},
                    },
                )

            async with self._client() as client:
                # Model not in allowed_models -> 403
                r_denied = await client.post(
                    "/v1/chat/completions",
                    headers=vkey_headers,
                    json={"model": "claude-3.7-sonnet", "messages": [{"role": "user", "content": "hi"}]},
                )
                self.assertEqual(r_denied.status_code, 403)

                # Invalid JSON body -> 400
                r_bad_json = await client.post(
                    "/v1/chat/completions",
                    headers={**vkey_headers, "Content-Type": "application/json"},
                    content=b"{broken",
                )
                self.assertEqual(r_bad_json.status_code, 400)

                # Failover from Primary (429) to Backup (200)
                with patch("app.main.httpx.AsyncClient", side_effect=_make_mock_upstream_factory(upstream_handler)):
                    r_ok = await client.post(
                        "/v1/chat/completions",
                        headers=vkey_headers,
                        json={"model": "gpt-4o", "messages": [{"role": "user", "content": "hello"}]},
                    )
                self.assertEqual(r_ok.status_code, 200)
                self.assertEqual(r_ok.json()["id"], "chatcmpl-backup")
                self.assertEqual(len(calls), 2)
                self.assertIn("primary.example", calls[0])
                self.assertIn("backup.example", calls[1])

                # Non-JSON 400 error from upstream is returned cleanly (not 503)
                def bad_req_handler(request: httpx.Request) -> httpx.Response:
                    return httpx.Response(400, text="<html>Bad Request</html>")

                with patch("app.main.httpx.AsyncClient", side_effect=_make_mock_upstream_factory(bad_req_handler)):
                    r_400 = await client.post(
                        "/v1/chat/completions",
                        headers=vkey_headers,
                        json={"model": "gpt-4o", "messages": [{"role": "user", "content": "bad"}]},
                    )
                self.assertEqual(r_400.status_code, 400)
                self.assertIn("Bad Request", r_400.json()["error"]["message"])

                # Exceed daily budget -> 402
                gateway_main.store.log_request(
                    virtual_key_id=key_row["id"],
                    requested_model="gpt-4o",
                    actual_model="gpt-4o",
                    status_code=200,
                    cost_usd=0.06,
                )
                r_over = await client.post(
                    "/v1/chat/completions",
                    headers=vkey_headers,
                    json={"model": "gpt-4o", "messages": [{"role": "user", "content": "over"}]},
                )
                self.assertEqual(r_over.status_code, 402)

                # Dashboard, stats, logs, and CSV export
                r_dash = await client.get("/admin/api/dashboard?range=24h&granularity=hour", headers=self.admin_headers)
                self.assertEqual(r_dash.status_code, 200)
                self.assertGreaterEqual(r_dash.json()["summary"]["total_requests"], 2)

                r_stats = await client.get("/admin/api/stats", headers=self.admin_headers)
                self.assertEqual(r_stats.status_code, 200)
                self.assertIn("requests", r_stats.json())

                r_csv = await client.get("/admin/api/export/logs.csv", headers=self.admin_headers)
                self.assertEqual(r_csv.status_code, 200)
                self.assertIn("text/csv", r_csv.headers.get("content-type", ""))
                parsed_csv = list(csv.DictReader(io.StringIO(r_csv.text)))
                self.assertGreaterEqual(len(parsed_csv), 2)
                self.assertEqual(parsed_csv[0]["requested_model"], "gpt-4o")

        async def test_chat_completions_sse_streaming(self):
            gateway_main.store.create_channel(
                name="StreamCh", base_url="https://stream.example/v1", api_key="sk-s",
                models=["gpt-4o"], priority=10, input_price_per_1m=1.0, output_price_per_1m=2.0,
            )
            raw_key, _ = gateway_main.store.create_virtual_key("stream-key")

            sse_payload = (
                b'data: {"choices":[{"delta":{"content":"hello "}}]}\n\n'
                b'data: {"choices":[{"delta":{"content":"world"}}],"usage":{"prompt_tokens":10,"completion_tokens":5,"total_tokens":15}}\n\n'
                b'data: [DONE]\n\n'
            )

            def stream_handler(request: httpx.Request) -> httpx.Response:
                return httpx.Response(
                    200,
                    headers={"content-type": "text/event-stream"},
                    content=sse_payload,
                )

            async with self._client() as client:
                with patch("app.main.httpx.AsyncClient", side_effect=_make_mock_upstream_factory(stream_handler)):
                    resp = await client.post(
                        "/v1/chat/completions",
                        headers={"Authorization": f"Bearer {raw_key}"},
                        json={
                            "model": "gpt-4o",
                            "messages": [{"role": "user", "content": "hi"}],
                            "stream": True,
                        },
                    )
            self.assertEqual(resp.status_code, 200)
            self.assertIn("text/event-stream", resp.headers.get("content-type", ""))
            self.assertIn(b'"content":"hello "', resp.content)
            self.assertIn(b"data: [DONE]", resp.content)

            logs = gateway_main.store.get_logs(limit=5)
            self.assertEqual(len(logs), 1)
            self.assertEqual(logs[0]["is_stream"], 1)
            self.assertEqual(logs[0]["prompt_tokens"], 10)
            self.assertEqual(logs[0]["completion_tokens"], 5)

        async def test_settings_playground_and_probe(self):
            ch = gateway_main.store.create_channel(
                name="PlayCh", base_url="https://play.example/v1", api_key="sk-p",
                models=["gpt-4o"], priority=10, input_price_per_1m=1.0, output_price_per_1m=3.0,
            )
            gateway_main.store.upsert_alias("smart-default", ["gpt-4o"], enabled=True)

            def ok_handler(request: httpx.Request) -> httpx.Response:
                return httpx.Response(
                    200,
                    json={
                        "choices": [{"message": {"role": "assistant", "content": "pong"}}],
                        "usage": {"prompt_tokens": 50, "completion_tokens": 10, "total_tokens": 60},
                    },
                )

            async with self._client() as client:
                # Settings PUT updates persisted settings and live BudgetGuard cap
                r_set = await client.put(
                    "/admin/api/settings",
                    headers=self.admin_headers,
                    json={"global_daily_cap_usd": 42.0, "gateway_name": "Prism Test"},
                )
                self.assertEqual(r_set.status_code, 200)
                self.assertEqual(r_set.json()["global_daily_cap_usd"], 42.0)
                self.assertEqual(gateway_main.budget.global_daily_cap_usd, 42.0)

                # Probe channel
                with patch("app.core.socket.getaddrinfo", side_effect=_fake_public_getaddrinfo):
                    with patch("app.main.httpx.AsyncClient", side_effect=_make_mock_upstream_factory(ok_handler)):
                        r_probe = await client.post(
                            f"/admin/api/channels/{ch['id']}/probe",
                            headers=self.admin_headers,
                        )
                self.assertEqual(r_probe.status_code, 200)
                self.assertTrue(r_probe.json()["ok"])

                # Playground routes alias and logs usage
                with patch("app.main.httpx.AsyncClient", side_effect=_make_mock_upstream_factory(ok_handler)):
                    r_pg = await client.post(
                        "/admin/api/playground",
                        headers=self.admin_headers,
                        json={"model": "smart-default", "messages": [{"role": "user", "content": "ping"}]},
                    )
                self.assertEqual(r_pg.status_code, 200)
                pg = r_pg.json()
                self.assertTrue(pg["ok"])
                self.assertEqual(pg["content"], "pong")
                self.assertEqual(pg["actual_model"], "gpt-4o")
                self.assertEqual(pg["channel_name"], "PlayCh")

elif REQUIRE_API_TESTS:
    class FastAPIDependencyRequiredTest(unittest.TestCase):
        def test_fastapi_and_httpx_must_be_installed_in_ci(self):
            self.fail(
                "PRISM_REQUIRE_API_TESTS is enabled, but fastapi and/or httpx are not installed."
            )


if __name__ == "__main__":
    unittest.main()
