# Prism AI Gateway v2.0

[![CI](https://github.com/sixgod-Code/prism-ai-gateway/actions/workflows/ci.yml/badge.svg)](https://github.com/sixgod-Code/prism-ai-gateway/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)

A lightweight, self-hosted, OpenAI-compatible AI API gateway with **plain USD budgets**, **automatic 429/502 failover**, **SSRF protection**, and a **bilingual glassmorphism admin console** — built to run smoothly on a $0–$5 VPS or HomeLab (256 MB RAM).

> [中文文档请向下滚动 / Scroll down for Chinese documentation](#prism-ai-gateway-v20中文)

---

## Features

- **Bilingual Admin Console (Default Chinese + English Toggle):** Built-in light glassmorphism & dark mode UI at `/` with no separate frontend build step.
- **Real-Time Chart.js Analytics:** Model distribution donut chart, input/output token & success-rate trend lines (24h / 7d / 30d / all-time, hourly or daily granularity), average & P95 latency, and live channel health table.
- **Built-In Chat Playground:** Test any model or failover alias directly in the browser and inspect routed channel, actual model, latency, token usage, and USD cost per message.
- **6 Provider Presets:** One-click templates for DbitToken, OpenAI, DeepSeek, OpenRouter, SiliconFlow, and Local Ollama, plus custom OpenAI / Anthropic-compat / Gemini-compat channels.
- **Smart Routing & 429/502 Failover:** Route by channel priority, weight, concurrency limit, and ordered model alias chains (e.g. `smart-default`). Channels returning HTTP `429/502/503/504` or network errors enter escalating cooldown (`30s → 60s → 180s`) and fail over automatically.
- **Plain USD Budgets & Virtual Keys (`sk-prism-...`):** Issue virtual API keys stored as SHA-256 hashes (never plaintext) with per-key daily/monthly USD caps, global daily cap, RPM rate limiting, and per-key model allowlists.
- **CSV Billing & Audit Export:** Filter request logs by model, status, or channel and export billing records to CSV (`/admin/api/export/logs.csv`).
- **SSRF Protection:** Blocks loopback, private RFC1918/CGNAT ranges, IPv6-mapped private IPs, cloud metadata (`169.254.169.254`, `metadata.google.internal`), `.local`/`.internal`, non-HTTP(S) schemes, and DNS rebinding — toggleable in Settings when connecting to local Ollama.
- **Full OpenAI Compatibility & SSE Streaming:** Drop-in `/v1/models` and `/v1/chat/completions` (streaming & non-streaming) for Cursor, Cherry Studio, OpenClaw, and any OpenAI SDK.

---

## Quick Start (Docker Compose)

Requirements: Docker Engine and Docker Compose plugin.

```sh
git clone https://github.com/sixgod-Code/prism-ai-gateway.git
cd prism-ai-gateway

cp .env.example .env
```

Edit `.env` and set a strong random `PRISM_ADMIN_TOKEN`:

```dotenv
PRISM_ADMIN_TOKEN=change-me-to-a-long-random-token
PRISM_DB_PATH=/app/data/prism.db
PRISM_GLOBAL_DAILY_CAP_USD=20.0
PRISM_HEALTH_INTERVAL_SEC=300
```

Start the gateway:

```sh
docker compose up -d --build
```

Verify the health endpoint:

```sh
curl -fsS http://127.0.0.1:8088/health
```

Open `http://127.0.0.1:8088` (or your reverse-proxied HTTPS domain) and sign in with `PRISM_ADMIN_TOKEN`.

> **Network binding:** `docker-compose.yml` binds port `8088` exclusively to `127.0.0.1` so the gateway is never exposed directly to the public internet without TLS.

---

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `PRISM_ADMIN_TOKEN` | *(empty — admin API locked)* | Secret bearer / `X-Admin-Token` required to access the web console and `/admin/api/*`. |
| `PRISM_DB_PATH` | `./data/prism.db` (`/app/data/prism.db` in Docker) | SQLite database file path (WAL mode enabled). |
| `PRISM_GLOBAL_DAILY_CAP_USD` | `0` (`20.0` in `.env.example`) | Default global UTC daily USD spending circuit breaker (`0` = unlimited; can also be updated live in Settings). |
| `PRISM_HEALTH_INTERVAL_SEC` | `300` | Background upstream channel health probe interval in seconds (minimum `10`). |

---

## HTTPS with Caddy

Copy `Caddyfile.example` into your Caddy configuration and replace `prism.example.com` with your domain:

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

---

## Calling the Gateway

Create a virtual key (`sk-prism-...`) in **API Keys**, then point any OpenAI client to `https://prism.example.com/v1`:

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:8088/v1",
    api_key="sk-prism-YOUR_VIRTUAL_KEY",
)

resp = client.chat.completions.create(
    model="smart-default",
    messages=[{"role": "user", "content": "Hello from Prism!"}],
)
print(resp.choices[0].message.content)
```

---

## Local Development & Running Tests

Install dependencies and run syntax checks + the full `unittest` suite:

```sh
pip install -r requirements.txt
python -m py_compile app/core.py app/main.py tests/test_gateway.py
python -m unittest discover -s tests -v
```

Run locally with Uvicorn:

```sh
export PRISM_ADMIN_TOKEN="dev-local-token"
export PRISM_DB_PATH="./data/prism.db"
uvicorn app.main:app --host 127.0.0.1 --port 8088 --reload
```

The test suite covers `GatewayStore` CRUD/logs/spend/analytics, `SmartRouter` priority/weight/aliases/429/502 cooldown & failover, `BudgetGuard` daily/monthly/global USD caps + RPM + model allowlists, deterministic offline `validate_upstream_url` SSRF checks, `compute_cost_usd`, and full async FastAPI endpoint tests (including SSE streaming and CSV export).

---

## Security Notes

- Never commit `.env` or `./data/*.db` (both are gitignored).
- Use a long, high-entropy `PRISM_ADMIN_TOKEN`.
- Virtual keys are hashed with SHA-256 and displayed only once at creation time; upstream channel keys are masked in admin API responses.
- Keep port `8088` behind Caddy or another trusted TLS reverse proxy.
- Leave SSRF protection enabled unless you explicitly need to reach a local Ollama instance on `127.0.0.1`.

---

# Prism AI Gateway v2.0（中文）

一款轻量、可自建、完全兼容 OpenAI 协议的 AI API 统一中转网关。内置**纯美元预算熔断**、**429/502 自动容灾切换**、**SSRF 安全防护**以及**中英双语毛玻璃控制台**，在 $0–$5 小内存 VPS（256 MB 内存上限）或 HomeLab 上即可稳定运行。

## 核心特性

- **中英双语现代控制台：** 默认中文界面，支持一键切换英文，内置**浅色毛玻璃 / 深色模式**切换，开箱即用无需前端构建。
- **Chart.js 实时可视化分析：** 模型消耗环形分布图、输入/输出 Token 与成功率双轴趋势图（支持 24 小时 / 7 天 / 30 天 / 全部历史，按小时或按天聚合）、平均与 P95 延迟统计以及上游通道健康面板。
- **内置在线对话测试台（Playground）：** 直接在网页选择模型或容灾别名发消息，实时查看命中渠道、实际模型、响应延迟、Token 消耗与美元花费。
- **6 大供应商一键模板：** 内置 DbitToken、OpenAI 官方、DeepSeek、OpenRouter、硅基流动（SiliconFlow）与本机 Ollama 快速预设，支持 OpenAI / Anthropic 兼容 / Gemini 兼容协议。
- **智能路由与 429/502 自动容灾：** 支持按渠道优先级、权重、并发上限及模型别名回退链路（如 `smart-default`）自动调度；遇到 `429/502/503/504` 或网络异常自动触发阶梯冷却（`30s → 60s → 180s`）并无缝切换备用通道。
- **纯美元预算与虚拟令牌（`sk-prism-...`）：** 虚拟 Key 使用 SHA-256 哈希存储（绝不明文落库），支持单 Key 日/月美元上限、全局每日总上限、RPM 每分钟限流与模型白名单，永不泄露上游真实 Key。
- **CSV 账单导出与日志审计：** 支持按模型、状态与渠道筛选调用记录，一键导出完整 CSV 账单（`/admin/api/export/logs.csv`）。
- **SSRF 安全防护：** 默认拦截私网 IP、回环地址、CGNAT 网段、IPv6 映射内网地址、云元数据地址（`169.254.169.254`、`metadata.google.internal`）、`.local`/`.internal` 与非 HTTP(S) 协议；接入本机 Ollama 时可在「接入与设置」中按需关闭。
- **OpenAI 协议与 SSE 流式兼容：** 无缝接入 Cursor、Cherry Studio、OpenClaw 及任意 OpenAI SDK。

## 快速部署（Docker Compose）

环境要求：已安装 Docker Engine 与 Docker Compose 插件。

```sh
git clone https://github.com/sixgod-Code/prism-ai-gateway.git
cd prism-ai-gateway

cp .env.example .env
```

编辑 `.env`，设置高强度随机 `PRISM_ADMIN_TOKEN`：

```dotenv
PRISM_ADMIN_TOKEN=change-me-to-a-long-random-token
PRISM_DB_PATH=/app/data/prism.db
PRISM_GLOBAL_DAILY_CAP_USD=20.0
PRISM_HEALTH_INTERVAL_SEC=300
```

一键构建并启动：

```sh
docker compose up -d --build
```

验证健康检查接口：

```sh
curl -fsS http://127.0.0.1:8088/health
```

> **安全端口绑定：** `docker-compose.yml` 默认仅绑定 `127.0.0.1:8088`，不会将明文端口暴露到公网。对外提供服务请配合 Caddy 反代自动签发 HTTPS 证书。

## 使用 Caddy 配置 HTTPS

参考 `Caddyfile.example`，将 `prism.example.com` 替换为你的域名即可自动获取与续签 HTTPS 证书；配置中已启用 `flush_interval -1` 以避免反向代理缓冲 SSE 流式输出。

## 环境变量说明

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `PRISM_ADMIN_TOKEN` | *（空，管理接口拒绝访问）* | 登录控制台及调用 `/admin/api/*` 所需的管理员令牌。 |
| `PRISM_DB_PATH` | `./data/prism.db`（Docker 中为 `/app/data/prism.db`） | SQLite 数据库文件路径（默认启用 WAL 模式，宿主机持久化在 `./data`）。 |
| `PRISM_GLOBAL_DAILY_CAP_USD` | `0`（`.env.example` 中为 `20.0`） | 全局 UTC 每日美元花费熔断上限（`0` 表示不限制，也可在控制台设置页实时修改）。 |
| `PRISM_HEALTH_INTERVAL_SEC` | `300` | 后台定时探活上游渠道的间隔秒数（最小 `10`）。 |

## 运行测试

安装依赖后运行语法检查与完整 `unittest` 测试套件：

```sh
pip install -r requirements.txt
python -m py_compile app/core.py app/main.py tests/test_gateway.py
python -m unittest discover -s tests -v
```

## 安全建议

- 切勿提交 `.env` 或 `./data/` 中的数据库文件。
- 使用足够长且随机的 `PRISM_ADMIN_TOKEN`。
- 定期备份 `./data` 目录并妥善保管。
- 生产环境建议始终开启 SSRF 防护，仅在需要连接本机 Ollama 时关闭。
