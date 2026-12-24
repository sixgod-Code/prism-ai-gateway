import hashlib
import time
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from app.main import BudgetGuard, SmartRouter, app, hash_virtual_key


class SmartRouterTests(unittest.IsolatedAsyncioTestCase):
    async def test_fails_over_on_429_and_502(self):
        """
        Contract: route(model, payload) tries configured providers in order.
        A failed provider is skipped and the next provider is attempted.
        """
        router = SmartRouter(
            providers=[
                {"name": "primary", "base_url": "https://primary.invalid"},
                {"name": "backup", "base_url": "https://backup.invalid"},
            ],
            cooldown_seconds=30,
        )

        responses = [
            httpx.Response(429, request=httpx.Request("POST", "https://primary.invalid")),
            httpx.Response(200, json={"id": "backup-result"},
                           request=httpx.Request("POST", "https://backup.invalid")),
        ]

        with patch.object(router, "_send", new=AsyncMock(side_effect=responses)) as send:
            result = await router.route("test-model", {"messages": []})

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["id"], "backup-result")
        self.assertEqual(send.await_count, 2)

        # A 502 response also causes failover to the next configured provider.
        router = SmartRouter(
            providers=[
                {"name": "primary", "base_url": "https://primary.invalid"},
                {"name": "backup", "base_url": "https://backup.invalid"},
            ],
            cooldown_seconds=30,
        )
        responses = [
            httpx.Response(502, request=httpx.Request("POST", "https://primary.invalid")),
            httpx.Response(200, json={"id": "backup-result"},
                           request=httpx.Request("POST", "https://backup.invalid")),
        ]

        with patch.object(router, "_send", new=AsyncMock(side_effect=responses)) as send:
            result = await router.route("test-model", {"messages": []})

        self.assertEqual(result.status_code, 200)
        self.assertEqual(send.await_count, 2)

    async def test_provider_becomes_eligible_after_cooldown(self):
        """
        Contract: failed providers are temporarily cooled down; after expiry
        they can be selected again.
        """
        router = SmartRouter(
            providers=[
                {"name": "primary", "base_url": "https://primary.invalid"},
                {"name": "backup", "base_url": "https://backup.invalid"},
            ],
            cooldown_seconds=10,
        )

        now = time.monotonic()
        router._cooldowns["primary"] = now + 10

        eligible = router._eligible_providers(now=now)
        self.assertNotIn("primary", [provider["name"] for provider in eligible])

        eligible_after_expiry = router._eligible_providers(now=now + 11)
        self.assertIn("primary", [provider["name"] for provider in eligible_after_expiry])


class BudgetGuardTests(unittest.TestCase):
    def test_enforces_daily_usd_cap(self):
        """
        Contract: allow_spend(amount_usd) reserves/records spend and raises
        when the UTC daily cap would be exceeded.
        """
        guard = BudgetGuard(daily_cap_usd=1.00)

        guard.allow_spend(0.60)
        with self.assertRaises(Exception):
            guard.allow_spend(0.41)

        # Spending exactly up to the cap remains allowed.
        exact_cap = BudgetGuard(daily_cap_usd=1.00)
        exact_cap.allow_spend(1.00)


class VirtualKeyTests(unittest.TestCase):
    def test_virtual_key_is_hashed_not_stored_as_plaintext(self):
        key = "prism_test_virtual_key_123"
        digest = hash_virtual_key(key)

        self.assertIsInstance(digest, str)
        self.assertNotEqual(digest, key)
        self.assertEqual(digest, hash_virtual_key(key))
        self.assertEqual(digest, hashlib.sha256(key.encode("utf-8")).hexdigest())


class ChatCompletionStreamingTests(unittest.IsolatedAsyncioTestCase):
    async def test_chat_completions_streaming_response(self):
        """
        Contract: /v1/chat/completions accepts OpenAI-compatible streaming
        requests and relays SSE chunks without converting them to JSON.
        """
        upstream_body = (
            b'data: {"choices":[{"delta":{"content":"hello"}}]}\n\n'
            b'data: [DONE]\n\n'
        )

        async def mock_send(*args, **kwargs):
            request = httpx.Request("POST", "https://provider.invalid/v1/chat/completions")
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                content=upstream_body,
                request=request,
            )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            with patch("app.main.httpx.AsyncClient.post", new=AsyncMock(side_effect=mock_send)):
                response = await client.post(
                    "/v1/chat/completions",
                    json={
                        "model": "test-model",
                        "messages": [{"role": "user", "content": "hello"}],
                        "stream": True,
                    },
                )

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response.headers.get("content-type", ""))
        self.assertIn(b"data: [DONE]", response.content)
        self.assertIn(b'"content":"hello"', response.content)


if __name__ == "__main__":
    unittest.main()
