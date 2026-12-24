## `requirements.txt`

```text
fastapi
uvicorn[standard]
httpx
pydantic
```

## `Dockerfile`

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN addgroup --system prism \
    && adduser --system --ingroup prism --home /app prism

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=prism:prism . .

RUN mkdir -p /app/data \
    && chown -R prism:prism /app

USER prism

EXPOSE 8088

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8088/health', timeout=3).read()" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8088"]
```

## `docker-compose.yml`

```yaml
services:
  prism:
    build:
      context: .
      dockerfile: Dockerfile
    restart: unless-stopped
    env_file:
      - .env
    ports:
      - "127.0.0.1:8088:8088"
    mem_limit: 256m
    volumes:
      - ./data:/app/data
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8088/health', timeout=3).read()"
      interval: 30s
      timeout: 5s
      start_period: 10s
      retries: 3
```

## `.env.example`

```dotenv
# Copy to .env and set a long, private value before starting Prism.
PRISM_SECRET_KEY=replace-with-a-long-random-secret

# Prism's SQLite database should live on the mounted data volume.
DATABASE_URL=sqlite:////app/data/prism.db

# Add provider credentials and configuration required by your Prism setup.
# OPENAI_API_KEY=
# ANTHROPIC_API_KEY=
```

## `Caddyfile.example`

Replace `prism.example.com` with a DNS name pointing at this server. Caddy obtains and renews HTTPS certificates automatically.

```caddyfile
prism.example.com {
	encode zstd gzip

	header {
		Strict-Transport-Security "max-age=31536000; includeSubDomains; preload"
		X-Content-Type-Options "nosniff"
		X-Frame-Options "DENY"
		Referrer-Policy "no-referrer"
		-Server
	}

	reverse_proxy 127.0.0.1:8088 {
		# Do not buffer SSE: forward each event as soon as it arrives.
		flush_interval -1
	}
}
```

## `tests/test_gateway.py`

The tests below use a small, explicit public contract: `app.main` exports `app`, `SmartRouter`, `BudgetGuard`, and `hash_virtual_key`. Adjust the imports or constructor arguments if the repository exposes these components under different names.

```python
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
```

## `README.md`

```markdown
# Prism AI Gateway

A small, self-hosted gateway for AI APIs. Prism replaces messy legacy relays with **plain USD budgets**, **automatic provider failover**, and a **one-command deployment** you can run on a $0–$5 VPS or a HomeLab.

Prism is designed to sit between your apps and AI providers. Keep your applications pointed at one OpenAI-compatible endpoint while you manage provider access and spending in one place.

## Why Prism?

- **Clear budgets:** Think in USD, with a daily cap instead of opaque relay credits.
- **Automatic failover:** Keep requests moving when a provider is rate-limited or unavailable.
- **Self-hosted:** Run the gateway on infrastructure you control.
- **Low overhead:** A modest VPS or HomeLab machine is enough for a lightweight gateway.

## Quick start

Requirements: Docker Engine and the Docker Compose plugin.

```sh
git clone https://github.com/sixgod-Code/prism-ai-gateway.git
cd prism-ai-gateway

cp .env.example .env
```

Edit `.env` and set a unique `PRISM_SECRET_KEY`. Add the provider credentials and configuration required by your deployment. Then start Prism:

```sh
docker compose up -d --build
```

Check the local health endpoint:

```sh
curl -fsS http://127.0.0.1:8088/health
```

The container port is **bound only to `127.0.0.1`**. It is not exposed directly to the public internet. Put Caddy or another trusted reverse proxy in front of it when you need remote access.

## HTTPS with Caddy

Copy `Caddyfile.example` to your Caddy configuration, replace `prism.example.com` with your DNS name, and configure Caddy to load it. Ensure the hostname resolves to your server and ports 80 and 443 are reachable.

The example includes security headers and disables reverse-proxy buffering for Server-Sent Events with `flush_interval -1`, so streamed output is forwarded without Caddy’s normal flush delay.

## Persistent data

SQLite data is stored in `./data` on the host and mounted at `/app/data` in the container. Back up this directory using your normal host backup process.

## Run tests

From the repository root, with the project dependencies and `pytest` installed:

```sh
python -m pytest -q
```

The gateway tests cover provider failover on HTTP 429 and 502, cooldown expiry, daily USD budget enforcement, virtual-key hashing, and streaming chat completions.

## Security notes

- Keep `.env` private; do not commit it.
- Use a long, random `PRISM_SECRET_KEY`.
- Keep port 8088 behind a trusted reverse proxy or private network.
- Back up `./data` and protect backups like credentials.
- Configure provider keys and access controls according to your deployment requirements.

---

# Prism AI Gateway（中文）

一个轻量、可自行托管的 AI API 网关。Prism 用**清晰的美元预算**、**自动故障切换**和**一条命令即可启动的部署方式**，替代混乱的旧式中转服务。它适合运行在 $0–$5 的 VPS 或 HomeLab 上。

Prism 位于应用与 AI 服务商之间。应用只需连接一个兼容 OpenAI 的接口，服务商接入与预算管理则集中在网关侧完成。

## 为什么使用 Prism？

- **预算清晰：** 直接以美元设置每日上限，不依赖难以理解的中转积分。
- **自动切换：** 服务商限流或不可用时，自动尝试其他服务商。
- **自行托管：** 在自己控制的服务器或 HomeLab 上运行。
- **资源占用低：** 小型 VPS 或家用设备即可运行轻量网关。

## 快速启动

需要安装 Docker Engine 和 Docker Compose 插件。

```sh
git clone https://github.com/sixgod-Code/prism-ai-gateway.git
cd prism-ai-gateway

cp .env.example .env
```

编辑 `.env`，设置唯一且足够随机的 `PRISM_SECRET_KEY`，并按部署需要添加服务商凭据与配置。然后启动：

```sh
docker compose up -d --build
```

检查本机健康接口：

```sh
curl -fsS http://127.0.0.1:8088/health
```

容器端口**仅绑定到 `127.0.0.1`**，不会直接暴露到公网。需要远程访问时，请在前面配置 Caddy 或其他可信反向代理。

## 使用 Caddy 配置 HTTPS

将 `Caddyfile.example` 复制到 Caddy 配置中，把 `prism.example.com` 替换为自己的域名，并让 Caddy 加载该配置。确保域名解析到服务器，且服务器可通过 80 和 443 端口访问。

示例配置包含安全响应头，并使用 `flush_interval -1` 关闭 SSE 代理缓冲，避免 Caddy 的常规刷新延迟影响流式输出。

## 数据持久化

SQLite 数据保存在宿主机的 `./data` 目录，并挂载到容器内的 `/app/data`。请按常规主机备份流程备份此目录。

## 运行测试

在仓库根目录安装项目依赖及 `pytest` 后运行：

```sh
python -m pytest -q
```

测试覆盖 429/502 错误时的服务商切换、冷却期到期、每日美元预算限制、虚拟密钥哈希以及聊天补全 SSE 流式响应。

## 安全提示

- 妥善保管 `.env`，不要提交到版本库。
- 使用足够长且随机的 `PRISM_SECRET_KEY`。
- 将 8088 端口限制在可信反向代理或私有网络后。
- 定期备份 `./data`，并像保护凭据一样保护备份。
- 根据部署环境配置服务商密钥和访问控制。
```