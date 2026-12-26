# Prism AI Gateway v2.0

[![CI](https://github.com/sixgod-Code/prism-ai-gateway/actions/workflows/ci.yml/badge.svg)](https://github.com/sixgod-Code/prism-ai-gateway/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)

一款轻量、可自建、完全兼容 OpenAI 协议的 AI API 统一中转网关。内置**纯美元预算熔断**、**429/502 自动容灾切换**、**SSRF 安全防护**以及**现代化毛玻璃 Web 控制台**，在 $0–$5 小内存 VPS（256 MB 内存上限）或 HomeLab 上即可稳定运行。

---

## 一、核心特性

- **开箱即用 Web 控制台：** 浏览器访问 `/` 即可管理全部渠道、路由、令牌和日志，内置浅色毛玻璃 / 深色模式与中英文切换，无需任何前端构建步骤。
- **Chart.js 实时可视化分析：** 模型消耗环形分布图、输入/输出 Token 与成功率双轴趋势图（支持近 24 小时 / 7 天 / 30 天 / 全部历史，按小时或按天聚合）、平均与 P95 延迟统计以及上游通道健康面板。
- **内置对话测试台（Playground）：** 直接在网页选择模型或容灾别名发消息，实时查看命中渠道、实际模型、响应延迟、Token 消耗与美元花费。
- **6 大供应商一键模板：** 内置 **DbitToken**、**OpenAI 官方**、**DeepSeek**、**OpenRouter**、**硅基流动** 与 **本机 Ollama** 预设，支持 OpenAI / Anthropic 兼容 / Gemini 兼容协议。
- **智能路由与 429/502 自动容灾：** 支持按渠道优先级、权重、并发上限及模型别名回退链路（如 `smart-default`）自动调度；遇到 `429/502/503/504` 或网络异常自动触发阶梯冷却（`30s → 60s → 180s`）并无缝切换备用通道。
- **纯美元预算与虚拟令牌（`sk-prism-...`）：** 虚拟 Key 使用 SHA-256 哈希存储（绝不明文落库），支持单 Key 日/月美元上限、全局每日总上限、RPM 每分钟限流与模型白名单，永不泄露上游真实 Key。
- **CSV 账单导出与日志审计：** 支持按模型、状态与渠道筛选调用记录，一键导出完整 CSV 账单（`/admin/api/export/logs.csv`）。
- **SSRF 安全防护：** 默认拦截私网 IP、回环地址、CGNAT 网段、IPv6 映射内网地址、云元数据地址（`169.254.169.254`、`metadata.google.internal`）、`.local`/`.internal` 与非 HTTP(S) 协议；接入本机 Ollama 时可在「接入与设置」中按需关闭。
- **OpenAI 协议与 SSE 流式兼容：** 无缝接入 Cursor、Cherry Studio、LumenChat、OpenClaw 及任意 OpenAI SDK（完整支持 `/v1/models` 与 `/v1/chat/completions` 流式与非流式输出）。

---

## 二、快速部署（Docker Compose）

环境要求：已安装 Docker Engine 与 Docker Compose 插件。

```sh
git clone https://github.com/sixgod-Code/prism-ai-gateway.git
cd prism-ai-gateway

cp .env.example .env
```

编辑 `.env`，把 `PRISM_ADMIN_TOKEN` 改成一串高强度随机密码（不要用默认值）：

```dotenv
PRISM_ADMIN_TOKEN=change-me-to-a-long-random-token
PRISM_DB_PATH=/app/data/prism.db
PRISM_GLOBAL_DAILY_CAP_USD=20.0
PRISM_HEALTH_INTERVAL_SEC=300
```

一键构建并后台启动：

```sh
docker compose up -d --build
```

验证健康检查接口（返回 `{"status":"ok"}` 即启动成功）：

```sh
curl -fsS http://127.0.0.1:8088/health
```

> **安全端口绑定：** `docker-compose.yml` 默认仅绑定 `127.0.0.1:8088`，不会将明文端口直接暴露到公网。如需通过公网访问，请按第四节用 Caddy 反代自动签发 HTTPS 证书。

---

## 三、小白 3 分钟首次上手流程

服务启动后，按下面 5 步操作即可在 3 分钟内用上自己的统一 AI 网关：

### 第 1 步：打开控制台并登录

- 浏览器打开 `http://127.0.0.1:8088`（如果已配置 Caddy HTTPS 反代，打开 `https://你的域名`）。
- 在弹窗中输入 `.env` 里填写的 `PRISM_ADMIN_TOKEN`，点击 **「登录控制台」**。

### 第 2 步：添加上游 API Key（支持 6 大一键模板）

- 点击左侧导航 **「🔌 上游渠道」** → 右上角 **「＋ 新增渠道」**。
- 在弹窗顶部 **「快速套用供应商模板」** 中任选你要用的供应商（**DbitToken** / **OpenAI 官方** / **DeepSeek** / **OpenRouter** / **硅基流动** / **本机 Ollama**），粘贴你的上游 `API Key`，确认模型列表后点击 **「保存渠道」**。
- 回到列表点击 **「🩺 全部测活」** 看到状态正常即可。
- *（可选）* 到 **「🔀 模型与容灾路由」** 新建一个回退别名（如 `smart-default`），再到 **「🧪 对话测试台」** 发一句测试消息，实时查看命中渠道、延迟和美元花费。
- *（本机 Ollama 提示）* 如果要连接本机 `http://127.0.0.1:11434/v1`，请先到左侧 **「⚡ 接入与设置」** 取消勾选 **「启用 SSRF 防护」** 并点击 **「保存设置」**。

### 第 3 步：创建虚拟 Key 并设好每日美元上限

- 点击左侧导航 **「🔑 API 令牌」** → 右上角 **「＋ 创建新令牌」**。
- 填写令牌名称（如 `cherry-studio`），设置 **日预算上限 USD**（默认 `5`）、**月预算上限 USD**（默认 `50`）与 **RPM 每分钟限流**（默认 `30`），点击 **「立即生成」**。
- **务必立刻点击「复制」**保存生成的 `sk-prism-...` 密钥（系统只存 SHA-256 哈希，关闭弹窗后无法再次查看明文）。

### 第 4 步：在客户端或代码中填入网关地址和虚拟 Key

打开 **Cherry Studio / Cursor / LumenChat / OpenClaw** 或任意 OpenAI SDK，填入以下 3 项即可开始使用：

- **API 地址（Base URL）：** `https://你的域名/v1`（本机直接使用填 `http://127.0.0.1:8088/v1`）
- **API Key：** 刚才复制的 `sk-prism-...` 虚拟令牌
- **模型名称：** 你在上游渠道里配置的模型名，或容灾别名（如 `smart-default`）

Python (`openai` SDK) 调用示例（也可在左侧 **「⚡ 接入与设置」** 一键生成并复制 `cURL` 和 `Python` 代码）：

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:8088/v1",
    api_key="sk-prism-YOUR_VIRTUAL_KEY",
)

resp = client.chat.completions.create(
    model="smart-default",
    messages=[{"role": "user", "content": "你好，测试 Prism 网关！"}],
)
print(resp.choices[0].message.content)
```

### 第 5 步：常见报错排查（401 / 402 / 403 / 429 / 503）

| HTTP 状态码 | 常见原因 | 排查与解决方法 |
|---|---|---|
| **`401`** | 认证失败（`Invalid API key` / `Invalid admin token`） | 客户端调用：检查是否填成了上游真实 Key（网关只认 `sk-prism-...` 虚拟令牌），或该令牌已被禁用/删除；控制台登录：核对 `.env` 中的 `PRISM_ADMIN_TOKEN` 是否为空或输错 |
| **`402`** | 触发美元预算熔断（`daily/monthly/global budget exceeded`） | 该虚拟令牌达到了日/月美元上限，或触发了全局每日总预算上限；到 **「🔑 API 令牌」** 或 **「⚡ 接入与设置」** 调高上限（预算按 UTC 日/月自然重置） |
| **`403`** | 模型不在白名单（`model is not allowed`） | 该虚拟令牌配置了「允许模型白名单」且未包含当前请求的模型；在 **「🔑 API 令牌」** 编辑白名单或留空以允许全部模型 |
| **`429`** | 频率超限（`RPM limit exceeded`）或上游限流 | 若提示 `RPM limit exceeded`，到 **「🔑 API 令牌」** 调大 RPM（填 `0` 不限流）；若为上游返回 429，网关会自动让该渠道进入阶梯冷却（`30s → 60s → 180s`）并切备用渠道，可在 **「📋 调用日志」** 和 **「🔌 上游渠道」** 查看状态 |
| **`503`** | 无可用健康渠道（`No healthy channel supports this model`） | 检查请求的模型名是否与 **「🔌 上游渠道」** 或 **「🔀 模型与容灾路由」** 中填写的一致，以及对应渠道是否已启用且未处于冷却期 |

---

## 四、使用 Caddy 配置 HTTPS 域名访问

将仓库自带的 `Caddyfile.example` 复制到你的 Caddy 配置中，把 `prism.example.com` 替换为你已解析到本机公网 IP 的域名，Caddy 会自动申请并续签 HTTPS 证书：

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
		# 禁止缓冲 SSE 流式输出，确保打字机效果实时推送
		flush_interval -1
	}
}
```

---

## 五、环境变量说明

| 变量名 | 默认值 | 说明 |
|---|---|---|
| `PRISM_ADMIN_TOKEN` | *（空，管理接口拒绝访问）* | 登录控制台及调用 `/admin/api/*` 所需的管理员令牌（支持 `Authorization: Bearer` 或 `X-Admin-Token`）。 |
| `PRISM_DB_PATH` | `./data/prism.db`（Docker 中为 `/app/data/prism.db`） | SQLite 数据库文件路径（默认启用 WAL 模式，宿主机持久化在 `./data`）。 |
| `PRISM_GLOBAL_DAILY_CAP_USD` | `0`（`.env.example` 中为 `20.0`） | 全局 UTC 每日美元花费熔断上限（`0` 表示不限制，也可在控制台「⚡ 接入与设置」实时修改）。 |
| `PRISM_HEALTH_INTERVAL_SEC` | `300` | 后台定时探活上游渠道的间隔秒数（最小 `10`）。 |

---

## 六、本地运行与单元测试（非 Docker / 二次开发）

如果你想直接用本机 Python 调试或运行完整测试套件：

```sh
pip install -r requirements.txt
python -m py_compile app/core.py app/main.py tests/test_gateway.py
python -m unittest discover -s tests -v
```

使用 Uvicorn 在本地启动开发服务：

```sh
export PRISM_ADMIN_TOKEN="dev-local-token"
export PRISM_DB_PATH="./data/prism.db"
uvicorn app.main:app --host 127.0.0.1 --port 8088 --reload
```

测试套件已覆盖 `GatewayStore` 增删改查/日志/花费统计、`SmartRouter` 优先级/权重/别名/429/502 冷却容灾、`BudgetGuard` 日/月/全局美元熔断 + RPM + 白名单、`validate_upstream_url` 离线 SSRF 校验、`compute_cost_usd` 以及完整异步 FastAPI 接口（含 SSE 流式输出与 CSV 导出）。

---

## 七、安全建议

- 切勿提交 `.env` 或 `./data/*.db`（已在 `.gitignore` 中排除）。
- 务必设置足够长且随机的 `PRISM_ADMIN_TOKEN`。
- 虚拟令牌仅在创建时展示一次明文，数据库只存 SHA-256 哈希；管理接口返回的上游渠道 Key 均已脱敏。
- 始终保持 `8088` 仅监听 `127.0.0.1`，对外统一通过 Caddy 等可信 HTTPS 反向代理暴露。
- 生产环境建议保持 SSRF 防护开启，仅在需要接入本机 `127.0.0.1` Ollama 时关闭。
- 定期备份 `./data` 目录并妥善保管。

---

## 开源协议

MIT License — 详见 [`LICENSE`](LICENSE)。
