(() => {
  const I18N = {
    zh: {
      auth_sub: "自建高性能 OpenAI 兼容 AI 中转控制台",
      auth_token_label: "管理员令牌（Admin Token）",
      auth_login_btn: "登录控制台",
      brand_sub: "AI 统一网关 · v2.0",
      nav_dashboard: "仪表盘",
      nav_playground: "对话测试台",
      nav_channels: "上游渠道",
      nav_aliases: "模型与容灾路由",
      nav_keys: "API 令牌",
      nav_logs: "调用日志",
      nav_quickstart: "接入与设置",
      status_online: "网关运行正常",
      logout: "退出登录",
      dash_welcome: "欢迎回来！这里是您自建 AI 中转网关的实时概览。",
      btn_docs: "接入文档",
      theme_light: "浅色",
      theme_dark: "深色",
      role_owner: "管理员",
      time_range: "时间范围",
      range_24h: "近 24 小时",
      range_7d: "近 7 天",
      range_30d: "近 30 天",
      range_all: "全部历史",
      btn_refresh: "刷新",
      granularity: "粒度",
      gran_day: "按天",
      gran_hour: "按小时",
      kpi_requests: "总请求数",
      kpi_tokens: "Token 总消耗",
      kpi_cost: "区间费用 (USD)",
      kpi_latency: "通道健康 / 平均延迟",
      model_dist: "模型分布",
      model_dist_sub: "按 Token 消耗与美元花费实时统计",
      token_trend: "Token 使用趋势",
      token_trend_sub: "输入 / 输出 Token 曲线与请求成功率",
      ch_health_title: "上游通道实时健康状态",
      ch_health_sub: "支持 429/502 自动冷却熔断与一键测活",
      btn_probe_all: "一键全部测活",
      pg_config: "对话参数",
      pg_model: "选择模型 / 容灾别名",
      pg_sys: "系统提示词（可选）",
      pg_clear: "清空对话记录",
      pg_welcome: "你好！我是 Prism 在线测试台。选择左侧模型或容灾别名（如 smart-default），直接发送消息即可实时验证上游通道、延迟和花费。",
      pg_send: "发送",
      ch_manage: "上游渠道管理",
      ch_manage_sub: "统一纳管多个供应商 API，按优先级、权重与并发自动调度",
      btn_add_channel: "新增渠道",
      alias_manage: "模型别名与容灾路由",
      alias_manage_sub: "客户端只需填统一别名（如 smart-default），遇到 429/502/503 自动按顺序秒切备用模型",
      btn_add_alias: "新增路由别名",
      key_manage: "虚拟 API 令牌（sk-prism-...）",
      key_manage_sub: "支持独立日/月美元预算熔断、RPM 限流与模型白名单，永不暴露上游真实 Key",
      btn_add_key: "创建新令牌",
      logs_title: "调用日志与账单审计",
      logs_sub: "每次请求的模型命中、延迟、Token 消耗与美元成本全记录",
      btn_filter: "筛选",
      qs_title: "一键接入代码（OpenAI 协议完全兼容）",
      qs_sub: "支持 Cherry Studio、Cursor、OpenClaw、Claude Code 及任何 OpenAI SDK",
      qs_model: "示例模型",
      qs_key: "填入你的虚拟 Key（仅用于生成右侧示例，不会上传）",
      set_title: "网关全局安全与预算设置",
      set_sub: "持久化保存在 SQLite，立即生效",
      set_name: "网关显示名称",
      set_cap: "全局每日总预算熔断上限 USD（0 = 不限制）",
      set_ssrf: "启用 SSRF 防护（拦截内网/回环/云元数据地址，接入本机 Ollama 时可关闭）",
      btn_save: "保存设置",
      col_model: "模型", col_req: "请求", col_tok: "Token", col_cost: "花费",
      col_name: "名称", col_status: "状态", col_latency: "延迟", col_models: "支持模型",
      col_24h: "24h 请求 / 费用", col_cooldown: "冷却状态", col_sched: "优先级 / 并发",
      col_price: "单价 ($/1M)", col_actions: "操作", col_alias: "别名（对外模型名）",
      col_chain: "自动容灾回退链路", col_key: "密钥前缀", col_daily: "今日 / 日预算",
      col_monthly: "本月 / 月预算", col_time: "时间", col_route: "请求 → 实际模型",
      col_channel: "命中渠道", col_err: "备注 / 错误",
    },
    en: {
      auth_sub: "Self-Hosted OpenAI-Compatible AI Gateway Console",
      auth_token_label: "Admin Token",
      auth_login_btn: "Sign In",
      brand_sub: "Unified AI Gateway · v2.0",
      nav_dashboard: "Dashboard",
      nav_playground: "Playground",
      nav_channels: "Channels",
      nav_aliases: "Model Routes",
      nav_keys: "API Keys",
      nav_logs: "Request Logs",
      nav_quickstart: "Connect & Settings",
      status_online: "Gateway Online",
      logout: "Sign Out",
      dash_welcome: "Welcome back! Live overview of your self-hosted AI gateway.",
      btn_docs: "Quickstart",
      theme_light: "Light",
      theme_dark: "Dark",
      role_owner: "Owner",
      time_range: "Range",
      range_24h: "Last 24h",
      range_7d: "Last 7 Days",
      range_30d: "Last 30 Days",
      range_all: "All Time",
      btn_refresh: "Refresh",
      granularity: "Granularity",
      gran_day: "Daily",
      gran_hour: "Hourly",
      kpi_requests: "Total Requests",
      kpi_tokens: "Total Tokens",
      kpi_cost: "Period Spend (USD)",
      kpi_latency: "Channels / Avg Latency",
      model_dist: "Model Distribution",
      model_dist_sub: "Live breakdown by tokens and plain-USD cost",
      token_trend: "Token & Success Trend",
      token_trend_sub: "Input / Output tokens and request success rate",
      ch_health_title: "Upstream Channel Health",
      ch_health_sub: "Automatic 429/502 cooldown failover and 1-click health probe",
      btn_probe_all: "Probe All",
      pg_config: "Chat Parameters",
      pg_model: "Model / Alias",
      pg_sys: "System Prompt (Optional)",
      pg_clear: "Clear Conversation",
      pg_welcome: "Hello! Pick a model or alias (e.g. smart-default) and send a message to test live routing, latency, and cost.",
      pg_send: "Send",
      ch_manage: "Upstream Channels",
      ch_manage_sub: "Manage multi-provider API keys with priority, concurrency, and USD pricing",
      btn_add_channel: "Add Channel",
      alias_manage: "Model Aliases & Failover Chains",
      alias_manage_sub: "Clients call one alias; gateway automatically fails over on 429/502/503",
      btn_add_alias: "Add Alias",
      key_manage: "Virtual API Keys (sk-prism-...)",
      key_manage_sub: "Per-key daily/monthly USD caps, RPM limits, and model allowlists",
      btn_add_key: "Create Key",
      logs_title: "Request Logs & Billing Audit",
      logs_sub: "Every request's routed model, latency, tokens, and USD cost",
      btn_filter: "Filter",
      qs_title: "Quickstart Snippets (OpenAI-Compatible)",
      qs_sub: "Drop-in compatible with Cherry Studio, Cursor, OpenClaw, and OpenAI SDKs",
      qs_model: "Model",
      qs_key: "Virtual Key (local preview only)",
      set_title: "Gateway Security & Budget Guardrails",
      set_sub: "Persisted in SQLite and applied immediately",
      set_name: "Gateway Display Name",
      set_cap: "Global Daily Budget Cap USD (0 = unlimited)",
      set_ssrf: "Enable SSRF protection (block private/loopback/metadata IPs; disable for local Ollama)",
      btn_save: "Save Settings",
      col_model: "Model", col_req: "Reqs", col_tok: "Tokens", col_cost: "Cost",
      col_name: "Name", col_status: "Status", col_latency: "Latency", col_models: "Models",
      col_24h: "24h Reqs / Spend", col_cooldown: "Cooldown", col_sched: "Priority / Conc.",
      col_price: "Price ($/1M)", col_actions: "Actions", col_alias: "Alias Name",
      col_chain: "Failover Chain", col_key: "Key Prefix", col_daily: "Today / Daily Cap",
      col_monthly: "Month / Monthly Cap", col_time: "Time", col_route: "Requested → Actual",
      col_channel: "Channel", col_err: "Notes / Error",
    }
  };

  const PRESETS = [
    { label: "DbitToken", name: "DbitToken-VIP", url: "https://dbittai.com/v1", models: "gpt-5.6-terra, gpt-6.3-astra, gpt-5.6-sol", inP: 1.0, outP: 3.0 },
    { label: "OpenAI 官方", name: "OpenAI-Official", url: "https://api.openai.com/v1", models: "gpt-4o, gpt-4o-mini, o3-mini", inP: 2.5, outP: 10.0 },
    { label: "DeepSeek", name: "DeepSeek-API", url: "https://api.deepseek.com/v1", models: "deepseek-chat, deepseek-reasoner", inP: 0.27, outP: 1.1 },
    { label: "OpenRouter", name: "OpenRouter", url: "https://openrouter.ai/api/v1", models: "anthropic/claude-3.7-sonnet, google/gemini-2.5-pro", inP: 3.0, outP: 15.0 },
    { label: "硅基流动", name: "SiliconFlow", url: "https://api.siliconflow.cn/v1", models: "deepseek-ai/DeepSeek-V3, Qwen/Qwen2.5-72B-Instruct", inP: 0.28, outP: 1.1 },
    { label: "本机 Ollama", name: "Local-Ollama", url: "http://127.0.0.1:11434/v1", models: "qwen2.5:14b, llama3.2", inP: 0, outP: 0 }
  ];

  const PALETTE = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4", "#ec4899"];
  const state = {
    token: localStorage.getItem("prism_admin_token") || "",
    lang: localStorage.getItem("prism_lang") || "zh",
    theme: localStorage.getItem("prism_theme") || "light",
    view: "dashboard",
    channels: [],
    aliases: [],
    keys: [],
    chatHistory: [],
    donutChart: null,
    trendChart: null,
  };

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (m) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  const fmtNum = (n) => {
    const v = Number(n || 0);
    if (v >= 1e6) return (v / 1e6).toFixed(2) + "M";
    if (v >= 1e3) return (v / 1e3).toFixed(1) + "K";
    return String(v);
  };
  const fmtUsd = (n) => "$" + Number(n || 0).toFixed(4);
  const fmtTime = (ts) => ts ? new Date(ts * 1000).toLocaleString(state.lang === "zh" ? "zh-CN" : "en-US", { hour12: false }) : "-";

  function toast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.remove("show"), 2600);
  }

  function applyTheme() {
    document.documentElement.setAttribute("data-theme", state.theme);
    $("themeLabel").textContent = state.theme === "dark" ? I18N[state.lang].theme_dark : I18N[state.lang].theme_light;
    if (state.view === "dashboard" && state.token) loadDashboard();
  }

  function applyLang() {
    const dict = I18N[state.lang] || I18N.zh;
    document.documentElement.lang = state.lang === "zh" ? "zh-CN" : "en";
    $("langLabel").textContent = state.lang === "zh" ? "中文" : "EN";
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (dict[k]) el.textContent = dict[k];
    });
    updatePageTitle();
  }

  function updatePageTitle() {
    const dict = I18N[state.lang] || I18N.zh;
    const map = {
      dashboard: ["nav_dashboard", "dash_welcome"],
      playground: ["nav_playground", "pg_welcome"],
      channels: ["nav_channels", "ch_manage_sub"],
      aliases: ["nav_aliases", "alias_manage_sub"],
      keys: ["nav_keys", "key_manage_sub"],
      logs: ["nav_logs", "logs_sub"],
      quickstart: ["nav_quickstart", "qs_sub"],
    };
    const [t, s] = map[state.view] || map.dashboard;
    $("pageTitle").textContent = dict[t] || "";
    $("pageSub").textContent = dict[s] || "";
  }

  async function api(path, opts = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
    if (state.token) headers["Authorization"] = "Bearer " + state.token;
    const res = await fetch(path, Object.assign({}, opts, { headers }));
    if (res.status === 401) {
      showAuth(state.lang === "zh" ? "令牌无效或已过期，请重新登录" : "Invalid admin token");
      throw new Error("Unauthorized");
    }
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try { const j = await res.json(); detail = j.detail || j.error?.message || detail; } catch {}
      throw new Error(detail);
    }
    const ct = res.headers.get("content-type") || "";
    return ct.includes("application/json") ? res.json() : res.text();
  }

  function showAuth(msg = "") {
    $("loginError").textContent = msg;
    $("authOverlay").classList.remove("hidden");
  }

  function switchView(view) {
    state.view = view;
    document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
    document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + view));
    updatePageTitle();
    if (view === "dashboard") loadDashboard();
    else if (view === "channels") loadChannels();
    else if (view === "aliases") loadAliases();
    else if (view === "keys") loadKeys();
    else if (view === "logs") loadLogs();
    else if (view === "playground") populatePlaygroundModels();
    else if (view === "quickstart") { updateQuickstartSnippets(); loadSettings(); }
  }

  // ---- DASHBOARD ----
  async function loadDashboard() {
    const range = $("dashRange").value;
    const gran = $("dashGranularity").value;
    const data = await api(`/admin/api/dashboard?range=${encodeURIComponent(range)}&granularity=${encodeURIComponent(gran)}`);
    const s = data.summary || {};
    $("kpiRequests").textContent = fmtNum(s.total_requests);
    $("kpiSuccessRate").textContent = `${state.lang === "zh" ? "成功率" : "Success"} ${s.success_rate}% (${s.error_requests || 0} ${state.lang === "zh" ? "失败" : "err"})`;
    $("kpiTokens").textContent = fmtNum(s.total_tokens);
    $("kpiTokenSplit").textContent = `${state.lang === "zh" ? "输入" : "In"} ${fmtNum(s.prompt_tokens)} · ${state.lang === "zh" ? "输出" : "Out"} ${fmtNum(s.completion_tokens)}`;
    $("kpiCost").textContent = fmtUsd(s.total_cost_usd);
    const capTxt = s.global_daily_cap_usd > 0 ? ` / ${fmtUsd(s.global_daily_cap_usd)}` : "";
    $("kpiTodayCost").textContent = `${state.lang === "zh" ? "今日" : "Today"} ${fmtUsd(s.today_cost_usd)}${capTxt}`;
    $("topSpendText").textContent = fmtUsd(s.today_cost_usd) + capTxt;
    $("kpiLatency").textContent = `${s.avg_latency_ms || 0} ms`;
    $("kpiChannels").textContent = `${state.lang === "zh" ? "活跃通道" : "Active"} ${s.active_channels}/${s.total_channels} · P95 ${s.p95_latency_ms || 0}ms`;

    renderModelDist(data.model_distribution || []);
    renderTrend(data.trend || []);
    renderDashChannels(data.channels_health || []);
  }

  function renderModelDist(items) {
    const tbody = $("modelDistBody");
    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="4" style="text-align:center;color:var(--text-muted);padding:24px;">${state.lang === "zh" ? "暂无调用数据，去「对话测试台」发一条试试" : "No traffic yet — try Playground"}</td></tr>`;
    } else {
      tbody.innerHTML = items.map((m, i) => `
        <tr>
          <td><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${PALETTE[i % PALETTE.length]};margin-right:7px;"></span><span class="mono">${esc(m.model)}</span></td>
          <td>${m.requests}</td>
          <td>${fmtNum(m.total_tokens)}</td>
          <td style="color:var(--mint-text);font-weight:700;">⚡${Number(m.cost_usd).toFixed(4)}</td>
        </tr>`).join("");
    }
    const ctx = $("modelDonutChart").getContext("2d");
    if (state.donutChart) state.donutChart.destroy();
    const hasData = items.some((x) => x.total_tokens > 0 || x.requests > 0);
    state.donutChart = new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: hasData ? items.map((x) => x.model) : ["No Data"],
        datasets: [{
          data: hasData ? items.map((x) => x.total_tokens || x.requests) : [1],
          backgroundColor: hasData ? items.map((_, i) => PALETTE[i % PALETTE.length]) : ["#cbd5e1"],
          borderWidth: 0,
        }]
      },
      options: { cutout: "66%", plugins: { legend: { display: false } }, responsive: true, maintainAspectRatio: false }
    });
  }

  function renderTrend(trend) {
    const ctx = $("trendLineChart").getContext("2d");
    if (state.trendChart) state.trendChart.destroy();
    const isDark = state.theme === "dark";
    const gridColor = isDark ? "rgba(148,163,184,0.12)" : "rgba(15,23,42,0.06)";
    const textColor = isDark ? "#94a3b8" : "#64748b";
    state.trendChart = new Chart(ctx, {
      type: "line",
      data: {
        labels: trend.map((b) => b.label),
        datasets: [
          {
            label: "Input Tokens",
            data: trend.map((b) => b.prompt_tokens),
            borderColor: "#3b82f6",
            backgroundColor: "rgba(59,130,246,0.14)",
            fill: true, tension: 0.35, yAxisID: "y",
          },
          {
            label: "Output Tokens",
            data: trend.map((b) => b.completion_tokens),
            borderColor: "#10b981",
            backgroundColor: "rgba(16,185,129,0.16)",
            fill: true, tension: 0.35, yAxisID: "y",
          },
          {
            label: state.lang === "zh" ? "成功率 %" : "Success %",
            data: trend.map((b) => b.success_rate),
            borderColor: "#8b5cf6",
            borderDash: [5, 5],
            fill: false, tension: 0.25, yAxisID: "y1",
          }
        ]
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: { legend: { labels: { color: textColor, usePointStyle: true, boxWidth: 8 } } },
        scales: {
          x: { ticks: { color: textColor, maxTicksLimit: 8 }, grid: { display: false } },
          y: { position: "left", beginAtZero: true, ticks: { color: textColor }, grid: { color: gridColor } },
          y1: { position: "right", min: 0, max: 100, ticks: { color: "#8b5cf6", callback: (v) => v + "%" }, grid: { drawOnChartArea: false } }
        }
      }
    });
  }

  function renderDashChannels(list) {
    const tbody = $("dashChannelsBody");
    if (!list.length) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:20px;">暂无渠道，请前往「上游渠道」添加</td></tr>`;
      return;
    }
    tbody.innerHTML = list.map((c) => {
      const ok = c.enabled && (c.last_status === "ok" || c.last_status === "200" || c.last_status === "unknown");
      const badgeCls = !c.enabled ? "muted" : (c.cooldown_remaining_sec > 0 ? "warn" : (ok ? "ok" : "err"));
      const statusTxt = !c.enabled ? "已停用" : (c.cooldown_remaining_sec > 0 ? `冷却 ${c.cooldown_remaining_sec}s` : esc(c.last_status));
      const models = (c.models || []).slice(0, 4).map((m) => `<span class="model-chip">${esc(m)}</span>`).join("");
      return `<tr>
        <td><strong>${esc(c.name)}</strong><div style="font-size:11px;color:var(--text-muted);">${esc(c.provider_type)}</div></td>
        <td><span class="badge ${badgeCls}">${statusTxt}</span></td>
        <td class="mono">${c.last_latency_ms || 0} ms</td>
        <td><div class="chip-row">${models}</div></td>
        <td class="mono">${c.requests_24h} / ${fmtUsd(c.spend_24h_usd)}</td>
        <td>${c.cooldown_remaining_sec > 0 ? `<span class="badge warn">${c.cooldown_remaining_sec}s</span>` : `<span class="badge ok">正常</span>`}</td>
      </tr>`;
    }).join("");
  }

  // ---- CHANNELS ----
  async function loadChannels() {
    state.channels = await api("/admin/api/channels");
    const tbody = $("channelsBody");
    if (!state.channels.length) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;color:var(--text-muted);padding:24px;">暂无上游渠道，点击右上角「新增渠道」开始</td></tr>`;
      return;
    }
    tbody.innerHTML = state.channels.map((c) => {
      const models = (c.models || []).map((m) => `<span class="model-chip">${esc(m)}</span>`).join("");
      const stCls = !c.enabled ? "muted" : (c.last_status === "ok" || c.last_status === "unknown" ? "ok" : "err");
      return `<tr>
        <td class="mono">#${c.id}</td>
        <td><strong>${esc(c.name)}</strong><div class="mono" style="color:var(--text-muted);">${esc(c.api_key_masked || "")}</div></td>
        <td class="mono">${esc(c.base_url)}</td>
        <td><div class="chip-row">${models}</div></td>
        <td class="mono">P${c.priority} / ×${c.max_concurrency}</td>
        <td class="mono">$${c.input_price_per_1m} / $${c.output_price_per_1m}</td>
        <td><span class="badge ${stCls}">${c.enabled ? esc(c.last_status) : "停用"}</span> <span class="mono">${c.last_latency_ms || 0}ms</span></td>
        <td>
          <div class="filter-group" style="gap:6px;">
            <button class="pill-btn sm" data-probe="${c.id}">测活</button>
            <button class="pill-btn sm" data-edit-ch="${c.id}">编辑</button>
            <button class="pill-btn sm danger" data-del-ch="${c.id}">删除</button>
          </div>
        </td>
      </tr>`;
    }).join("");
  }

  function openChannelModal(ch = null) {
    $("chModalTitle").textContent = ch ? "编辑上游渠道" : "新增上游渠道";
    $("chId").value = ch ? ch.id : "";
    $("chName").value = ch ? ch.name : "";
    $("chProvider").value = ch ? ch.provider_type : "openai";
    $("chBaseUrl").value = ch ? ch.base_url : "";
    $("chApiKey").value = "";
    $("chModels").value = ch ? (ch.models || []).join(", ") : "";
    $("chPriority").value = ch ? ch.priority : 10;
    $("chConcurrency").value = ch ? ch.max_concurrency : 4;
    $("chInPrice").value = ch ? ch.input_price_per_1m : 1.0;
    $("chOutPrice").value = ch ? ch.output_price_per_1m : 3.0;
    $("chEnabled").checked = ch ? Boolean(ch.enabled) : true;
    $("channelModal").showModal();
  }

  // ---- ALIASES ----
  async function loadAliases() {
    state.aliases = await api("/admin/api/aliases");
    const tbody = $("aliasesBody");
    if (!state.aliases.length) {
      tbody.innerHTML = `<tr><td colspan="4" style="text-align:center;color:var(--text-muted);padding:24px;">暂无模型别名路由</td></tr>`;
      return;
    }
    tbody.innerHTML = state.aliases.map((a) => {
      const name = a.alias_name || a.name;
      const chain = (a.target_models || []).map((m) => `<span class="model-chip">${esc(m)}</span>`).join(`<span class="route-arrow">→</span>`);
      return `<tr>
        <td><strong class="mono">${esc(name)}</strong></td>
        <td><div class="chip-row">${chain}</div></td>
        <td><span class="badge ${a.enabled ? "ok" : "muted"}">${a.enabled ? "启用" : "停用"}</span></td>
        <td>
          <button class="pill-btn sm" data-edit-al="${esc(name)}">编辑</button>
          <button class="pill-btn sm danger" data-del-al="${esc(name)}">删除</button>
        </td>
      </tr>`;
    }).join("");
  }

  // ---- KEYS ----
  async function loadKeys() {
    state.keys = await api("/admin/api/keys");
    const tbody = $("keysBody");
    if (!state.keys.length) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:var(--text-muted);padding:24px;">暂无虚拟 API 令牌</td></tr>`;
      return;
    }
    tbody.innerHTML = state.keys.map((k) => {
      const dPct = k.daily_budget_usd > 0 ? Math.min(100, (k.today_spend_usd / k.daily_budget_usd) * 100) : 0;
      const mPct = k.monthly_budget_usd > 0 ? Math.min(100, (k.month_spend_usd / k.monthly_budget_usd) * 100) : 0;
      const allowed = (k.allowed_models || []).length ? k.allowed_models.map((m) => `<span class="model-chip">${esc(m)}</span>`).join("") : `<span class="badge info">全部模型</span>`;
      return `<tr>
        <td><strong>${esc(k.name)}</strong><div style="font-size:11px;color:var(--text-muted);">${k.total_requests || 0} 次调用 · ${fmtNum(k.total_tokens || 0)} tok</div></td>
        <td class="mono">${esc(k.raw_key_masked || k.key_prefix)}</td>
        <td>
          <div class="mono">${fmtUsd(k.today_spend_usd)} / ${k.daily_budget_usd > 0 ? "$" + k.daily_budget_usd : "∞"}</div>
          ${k.daily_budget_usd > 0 ? `<div class="progress-bar"><div class="progress-fill" style="width:${dPct}%"></div></div>` : ""}
        </td>
        <td>
          <div class="mono">${fmtUsd(k.month_spend_usd)} / ${k.monthly_budget_usd > 0 ? "$" + k.monthly_budget_usd : "∞"}</div>
          ${k.monthly_budget_usd > 0 ? `<div class="progress-bar"><div class="progress-fill" style="width:${mPct}%"></div></div>` : ""}
        </td>
        <td class="mono">${k.rpm_limit || "∞"}</td>
        <td><div class="chip-row">${allowed}</div></td>
        <td>
          <button class="pill-btn sm" data-toggle-key="${k.id}" data-en="${k.enabled ? 1 : 0}">${k.enabled ? "停用" : "启用"}</button>
          <button class="pill-btn sm danger" data-del-key="${k.id}">删除</button>
        </td>
      </tr>`;
    }).join("");
  }

  // ---- LOGS ----
  async function loadLogs() {
    const model = encodeURIComponent($("logModelFilter").value.trim());
    const status = encodeURIComponent($("logStatusFilter").value);
    const items = await api(`/admin/api/logs?limit=150&model=${model}&status=${status}`);
    const tbody = $("logsBody");
    if (!items.length) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;color:var(--text-muted);padding:24px;">暂无匹配的调用日志</td></tr>`;
      return;
    }
    tbody.innerHTML = items.map((r) => {
      const ok = r.status_code >= 200 && r.status_code < 400;
      const route = r.actual_model && r.actual_model !== r.requested_model
        ? `${esc(r.requested_model)} <span class="route-arrow">→</span> ${esc(r.actual_model)}`
        : esc(r.requested_model || r.actual_model);
      return `<tr>
        <td class="mono" style="white-space:nowrap;">${fmtTime(r.ts)}</td>
        <td class="mono">${route} ${r.is_stream ? '<span class="badge info">SSE</span>' : ""}</td>
        <td>${esc(r.channel_name || ("#" + (r.channel_id || "-")))}</td>
        <td><span class="badge ${ok ? "ok" : "err"}">${r.status_code}</span></td>
        <td class="mono">${r.latency_ms || 0} ms</td>
        <td class="mono">${r.prompt_tokens || 0} / ${r.completion_tokens || 0}</td>
        <td class="mono" style="color:var(--mint-text);font-weight:700;">${fmtUsd(r.cost_usd)}</td>
        <td style="max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text-muted);" title="${esc(r.error_msg || "")}">${esc(r.error_msg || "-")}</td>
      </tr>`;
    }).join("");
  }

  // ---- PLAYGROUND ----
  async function populatePlaygroundModels() {
    const [chs, als] = await Promise.all([api("/admin/api/channels"), api("/admin/api/aliases")]);
    const set = new Set();
    als.filter((a) => a.enabled).forEach((a) => set.add(a.alias_name || a.name));
    chs.filter((c) => c.enabled).forEach((c) => (c.models || []).forEach((m) => set.add(m)));
    const sel = $("pgModel");
    const prev = sel.value;
    sel.innerHTML = [...set].map((m) => `<option value="${esc(m)}">${esc(m)}</option>`).join("") || `<option value="smart-default">smart-default</option>`;
    if (prev && set.has(prev)) sel.value = prev;
  }

  function appendChatMsg(role, text, meta = "") {
    const div = document.createElement("div");
    div.className = "msg " + role;
    div.textContent = text;
    if (meta) {
      const m = document.createElement("div");
      m.className = "msg-meta";
      m.textContent = meta;
      div.appendChild(m);
    }
    $("pgMessages").appendChild(div);
    $("pgMessages").scrollTop = $("pgMessages").scrollHeight;
    return div;
  }

  async function sendPlayground() {
    const text = $("pgInput").value.trim();
    if (!text) return;
    $("pgInput").value = "";
    appendChatMsg("user", text);
    const msgs = [];
    const sys = $("pgSystem").value.trim();
    if (sys) msgs.push({ role: "system", content: sys });
    state.chatHistory.push({ role: "user", content: text });
    msgs.push(...state.chatHistory);

    const placeholder = appendChatMsg("assistant", state.lang === "zh" ? "正在通过 Prism 网关调度上游模型..." : "Routing request via Prism...");
    $("pgSendBtn").disabled = true;
    try {
      const res = await api("/admin/api/playground", {
        method: "POST",
        body: JSON.stringify({
          model: $("pgModel").value,
          messages: msgs,
          temperature: Number($("pgTemp").value || 0.7),
          max_tokens: Number($("pgMaxTokens").value || 1024),
        })
      });
      state.chatHistory.push({ role: "assistant", content: res.content || "" });
      placeholder.textContent = res.content || "(empty)";
      const meta = document.createElement("div");
      meta.className = "msg-meta";
      meta.textContent = `⚡ ${res.channel_name} · ${res.actual_model} · ${res.latency_ms}ms · ${res.usage?.total_tokens || 0} tok · ${fmtUsd(res.cost_usd)}`;
      placeholder.appendChild(meta);
    } catch (e) {
      placeholder.textContent = "❌ " + e.message;
    } finally {
      $("pgSendBtn").disabled = false;
    }
  }

  // ---- QUICKSTART & SETTINGS ----
  function updateQuickstartSnippets() {
    const base = window.location.origin + "/v1";
    const key = $("qsKeyInput").value.trim() || "sk-prism-YOUR_VIRTUAL_KEY";
    const model = $("qsModel").value.trim() || "smart-default";
    $("qsBaseUrl").value = base;
    $("qsCurl").textContent = `curl ${base}/chat/completions \\\n  -H "Authorization: Bearer ${key}" \\\n  -H "Content-Type: application/json" \\\n  -d '{"model":"${model}","messages":[{"role":"user","content":"你好"}]}'`;
    $("qsPython").textContent = `from openai import OpenAI\n\nclient = OpenAI(\n    base_url="${base}",\n    api_key="${key}",\n)\nresp = client.chat.completions.create(\n    model="${model}",\n    messages=[{"role": "user", "content": "Hello from Prism!"}],\n)\nprint(resp.choices[0].message.content)`;
  }

  async function loadSettings() {
    const s = await api("/admin/api/settings");
    $("setGatewayName").value = s.gateway_name || "Prism AI Gateway";
    $("setGlobalCap").value = s.global_daily_cap_usd ?? 0;
    $("setSsrf").checked = Boolean(s.ssrf_protection);
    $("sidebarBrand").textContent = s.gateway_name || "Prism Gateway";
  }

  // ---- EVENTS ----
  function bindEvents() {
    // Provider presets
    $("providerPresets").innerHTML = PRESETS.map((p, idx) => `<button type="button" class="preset-btn" data-preset="${idx}">${esc(p.label)}</button>`).join("");
    $("providerPresets").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-preset]");
      if (!btn) return;
      const p = PRESETS[Number(btn.dataset.preset)];
      $("chName").value = p.name;
      $("chBaseUrl").value = p.url;
      $("chModels").value = p.models;
      $("chInPrice").value = p.inP;
      $("chOutPrice").value = p.outP;
    });

    document.querySelectorAll(".nav-item").forEach((b) => b.addEventListener("click", () => switchView(b.dataset.view)));
    $("goQuickstartBtn").addEventListener("click", () => switchView("quickstart"));
    $("langToggleBtn").addEventListener("click", () => {
      state.lang = state.lang === "zh" ? "en" : "zh";
      localStorage.setItem("prism_lang", state.lang);
      applyLang();
      applyTheme();
    });
    $("themeToggleBtn").addEventListener("click", () => {
      state.theme = state.theme === "light" ? "dark" : "light";
      localStorage.setItem("prism_theme", state.theme);
      applyTheme();
    });
    $("logoutBtn").addEventListener("click", () => {
      state.token = "";
      localStorage.removeItem("prism_admin_token");
      showAuth();
    });

    // Auth login
    const doLogin = async () => {
      const tok = $("loginTokenInput").value.trim();
      if (!tok) return;
      state.token = tok;
      try {
        await api("/admin/api/stats");
        localStorage.setItem("prism_admin_token", tok);
        $("authOverlay").classList.add("hidden");
        await Promise.all([loadDashboard(), loadSettings()]);
        toast(state.lang === "zh" ? "登录成功" : "Signed in");
      } catch (e) {
        state.token = "";
        $("loginError").textContent = state.lang === "zh" ? "管理员令牌无效，请检查" : "Invalid admin token";
      }
    };
    $("loginSubmitBtn").addEventListener("click", doLogin);
    $("loginTokenInput").addEventListener("keydown", (e) => { if (e.key === "Enter") doLogin(); });

    // Dashboard controls
    $("dashRange").addEventListener("change", loadDashboard);
    $("dashGranularity").addEventListener("change", loadDashboard);
    $("dashRefreshBtn").addEventListener("click", () => loadDashboard().then(() => toast("已刷新")));

    const runProbeAll = async () => {
      toast(state.lang === "zh" ? "正在批量测活所有上游通道..." : "Probing all channels...");
      const res = await api("/admin/api/channels/probe-all", { method: "POST" });
      const okCount = res.filter((x) => x.ok).length;
      toast(`测活完成：${okCount}/${res.length} 可用`);
      if (state.view === "dashboard") loadDashboard();
      if (state.view === "channels") loadChannels();
    };
    $("probeAllDashBtn").addEventListener("click", runProbeAll);
    $("probeAllBtn").addEventListener("click", runProbeAll);

    // Channels CRUD
    $("addChannelBtn").addEventListener("click", () => openChannelModal(null));
    $("saveChannelBtn").addEventListener("click", async () => {
      const id = $("chId").value;
      const body = {
        name: $("chName").value.trim(),
        provider_type: $("chProvider").value,
        base_url: $("chBaseUrl").value.trim(),
        models: $("chModels").value.split(",").map((s) => s.trim()).filter(Boolean),
        priority: Number($("chPriority").value || 10),
        max_concurrency: Number($("chConcurrency").value || 4),
        input_price_per_1m: Number($("chInPrice").value || 0),
        output_price_per_1m: Number($("chOutPrice").value || 0),
        enabled: $("chEnabled").checked,
      };
      const keyVal = $("chApiKey").value.trim();
      if (keyVal) body.api_key = keyVal;
      if (!body.name || !body.base_url) return toast("请填写名称和 Base URL");
      try {
        await api(id ? `/admin/api/channels/${id}` : "/admin/api/channels", {
          method: id ? "PUT" : "POST",
          body: JSON.stringify(body),
        });
        $("channelModal").close();
        toast("渠道已保存");
        loadChannels();
      } catch (e) { toast("❌ " + e.message); }
    });

    $("channelsBody").addEventListener("click", async (e) => {
      const probe = e.target.closest("[data-probe]");
      const edit = e.target.closest("[data-edit-ch]");
      const del = e.target.closest("[data-del-ch]");
      if (probe) {
        toast("测活中...");
        try {
          const r = await api(`/admin/api/channels/${probe.dataset.probe}/probe`, { method: "POST" });
          toast(r.ok ? `✅ 可用 (${r.latency_ms}ms)` : `❌ HTTP ${r.status_code} (${r.latency_ms}ms)`);
          loadChannels();
        } catch (err) { toast("❌ " + err.message); }
      } else if (edit) {
        const ch = state.channels.find((x) => String(x.id) === edit.dataset.editCh);
        if (ch) openChannelModal(ch);
      } else if (del && confirm("确认删除该渠道？")) {
        await api(`/admin/api/channels/${del.dataset.delCh}`, { method: "DELETE" });
        toast("已删除渠道");
        loadChannels();
      }
    });

    // Aliases CRUD
    $("addAliasBtn").addEventListener("click", () => {
      $("alName").value = "";
      $("alTargets").value = "";
      $("alEnabled").checked = true;
      $("aliasModal").showModal();
    });
    $("saveAliasBtn").addEventListener("click", async () => {
      const name = $("alName").value.trim();
      const target_models = $("alTargets").value.split(",").map((s) => s.trim()).filter(Boolean);
      if (!name || !target_models.length) return toast("请填写别名与目标模型");
      try {
        await api("/admin/api/aliases", { method: "POST", body: JSON.stringify({ name, target_models, enabled: $("alEnabled").checked }) });
        $("aliasModal").close();
        toast("路由别名已保存");
        loadAliases();
      } catch (e) { toast("❌ " + e.message); }
    });
    $("aliasesBody").addEventListener("click", async (e) => {
      const edit = e.target.closest("[data-edit-al]");
      const del = e.target.closest("[data-del-al]");
      if (edit) {
        const a = state.aliases.find((x) => (x.alias_name || x.name) === edit.dataset.editAl);
        if (a) {
          $("alName").value = a.alias_name || a.name;
          $("alTargets").value = (a.target_models || []).join(", ");
          $("alEnabled").checked = Boolean(a.enabled);
          $("aliasModal").showModal();
        }
      } else if (del && confirm("确认删除该别名？")) {
        await api(`/admin/api/aliases/${encodeURIComponent(del.dataset.delAl)}`, { method: "DELETE" });
        toast("已删除别名");
        loadAliases();
      }
    });

    // Keys CRUD
    $("addKeyBtn").addEventListener("click", () => {
      $("kName").value = "";
      $("kDaily").value = "5";
      $("kMonthly").value = "50";
      $("kRpm").value = "30";
      $("kModels").value = "";
      $("newKeyResult").classList.add("hidden");
      $("saveKeyBtn").classList.remove("hidden");
      $("keyModal").showModal();
    });
    $("saveKeyBtn").addEventListener("click", async () => {
      const name = $("kName").value.trim();
      if (!name) return toast("请填写令牌名称");
      try {
        const res = await api("/admin/api/keys", {
          method: "POST",
          body: JSON.stringify({
            name,
            daily_budget_usd: Number($("kDaily").value || 0),
            monthly_budget_usd: Number($("kMonthly").value || 0),
            rpm_limit: Number($("kRpm").value || 0),
            allowed_models: $("kModels").value.split(",").map((s) => s.trim()).filter(Boolean),
            enabled: true,
          })
        });
        $("createdKeyValue").value = res.key || res.token || "";
        $("qsKeyInput").value = res.key || res.token || $("qsKeyInput").value;
        $("newKeyResult").classList.remove("hidden");
        $("saveKeyBtn").classList.add("hidden");
        loadKeys();
      } catch (e) { toast("❌ " + e.message); }
    });
    $("copyCreatedKeyBtn").addEventListener("click", () => {
      navigator.clipboard.writeText($("createdKeyValue").value);
      toast("已复制虚拟 Key");
    });
    $("keysBody").addEventListener("click", async (e) => {
      const tog = e.target.closest("[data-toggle-key]");
      const del = e.target.closest("[data-del-key]");
      if (tog) {
        const enabled = tog.dataset.en !== "1";
        await api(`/admin/api/keys/${tog.dataset.toggleKey}`, { method: "PUT", body: JSON.stringify({ enabled }) });
        toast(enabled ? "已启用令牌" : "已停用令牌");
        loadKeys();
      } else if (del && confirm("确认删除该虚拟 Key？")) {
        await api(`/admin/api/keys/${del.dataset.delKey}`, { method: "DELETE" });
        toast("已删除令牌");
        loadKeys();
      }
    });

    // Logs & CSV
    $("logsFilterBtn").addEventListener("click", loadLogs);
    $("exportCsvBtn").addEventListener("click", async () => {
      const csvText = await api("/admin/api/export/logs.csv");
      const blob = new Blob([csvText], { type: "text/csv;charset=utf-8;" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "prism-gateway-logs.csv";
      a.click();
      toast("已导出 CSV 账单");
    });

    // Playground
    $("pgSendBtn").addEventListener("click", sendPlayground);
    $("pgInput").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) sendPlayground(); });
    $("pgClearBtn").addEventListener("click", () => {
      state.chatHistory = [];
      $("pgMessages").innerHTML = "";
      appendChatMsg("assistant", I18N[state.lang].pg_welcome);
    });

    // Quickstart & Settings
    $("qsKeyInput").addEventListener("input", updateQuickstartSnippets);
    $("qsModel").addEventListener("input", updateQuickstartSnippets);
    document.querySelectorAll("[data-copy]").forEach((btn) => {
      btn.addEventListener("click", () => {
        navigator.clipboard.writeText($(btn.dataset.copy).textContent);
        toast("已复制代码");
      });
    });
    $("saveSettingsBtn").addEventListener("click", async () => {
      await api("/admin/api/settings", {
        method: "PUT",
        body: JSON.stringify({
          gateway_name: $("setGatewayName").value.trim() || "Prism AI Gateway",
          global_daily_cap_usd: Number($("setGlobalCap").value || 0),
          ssrf_protection: $("setSsrf").checked,
        })
      });
      await loadSettings();
      toast("系统设置已保存");
    });
  }

  async function init() {
    applyLang();
    document.documentElement.setAttribute("data-theme", state.theme);
    $("themeLabel").textContent = state.theme === "dark" ? I18N[state.lang].theme_dark : I18N[state.lang].theme_light;
    bindEvents();
    updateQuickstartSnippets();

    if (!state.token) {
      showAuth();
      return;
    }
    try {
      await Promise.all([loadDashboard(), loadSettings()]);
    } catch {
      showAuth();
    }
  }

  init();
})();
