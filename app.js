/* AI Model Monitor - Frontend Logic */

// ============================================================
// SVG Logos (inline, no external dependencies)
// ============================================================

const LOGOS = {
    deepseek: `<img src="/logos/deepseek.png" alt="DeepSeek" />`,
    kimi: `<img src="/logos/kimi.png" alt="Kimi" />`,
    glm: `<img src="/logos/glm.png" alt="GLM" />`,
    mimo: `<img src="/logos/mimo.png" alt="MiMo" />`,
    mimo_token_plan: `<img src="/logos/mimo_token_plan.png" alt="Token Plan" />`,
    minimax: `<img src="/logos/minimax.png" alt="MiniMax" />`,
};

const PRESETS = {
    deepseek: { name: "DeepSeek", type: "deepseek", color: "#4D6BFE", console_url: "https://platform.deepseek.com/account_detail", description: "深度求索 - AI大模型" },
    kimi: { name: "Kimi (Moonshot)", type: "kimi", color: "#6366f1", console_url: "https://platform.moonshot.cn/account", description: "月之暗面 - Kimi AI助手" },
    glm: { name: "GLM (智谱AI)", type: "glm", color: "#2B5DE9", console_url: "https://bigmodel.cn/finance/overview", description: "智谱AI - GLM系列模型" },
    mimo: { name: "Xiaomi MiMo", type: "mimo", color: "#FF6900", console_url: "https://platform.xiaomimimo.com/#/console/balance", description: "小米MiMo - 按量付费" },
    mimo_token_plan: { name: "MiMo Token Plan", type: "mimo_token_plan", color: "#E65100", console_url: "https://platform.xiaomimimo.com/#/console/balance", description: "小米MiMo - Token套餐" },
    minimax: { name: "MiniMax", type: "minimax", color: "#3B82F6", console_url: "https://platform.minimaxi.com/user-center/payment/balance", description: "MiniMax - AI大模型平台" },
};

// ============================================================
// State
// ============================================================

let config = { platforms: {}, settings: { auto_refresh_interval: 300 } };
let checkResults = {};
let editingId = null;
let autoRefreshTimer = null;
let currentAuthType = "api_key";

const COOKIE_PLATFORMS = ["glm", "minimax", "kimi", "mimo", "mimo_token_plan"];
const COOKIE_HINTS = {
    kimi: "Kimi (Moonshot) 支持Cookie认证，可获取组织账户信息",
    glm: "智谱AI 支持Cookie认证，可获取完整用量报表",
    mimo: "小米MiMo 按量付费 支持Cookie认证（需小米SSO），可获取CNY余额和用量",
    mimo_token_plan: "小米MiMo Token Plan 支持Cookie认证（需小米SSO），可获取套餐详情和Token用量",
    minimax: "MiniMax 支持Cookie认证，可获取Token Plan用量",
};

// ============================================================
// API
// ============================================================

async function api(path, method = "GET", body = null) {
    const opts = { method, headers: { "Content-Type": "application/json" } };
    if (body) opts.body = JSON.stringify(body);
    const resp = await fetch(`/api${path}`, opts);
    return resp.json();
}

// ============================================================
// Init
// ============================================================

async function init() {
    config = await api("/config");
    renderCards();
    renderPresets();
    if (Object.keys(config.platforms).length > 0) {
        refreshAll();
    }
    startAutoRefresh();
}

// ============================================================
// Auth Type Management
// ============================================================

function setAuthType(type) {
    currentAuthType = type;
    document.querySelectorAll(".auth-btn").forEach(b => b.classList.remove("active"));
    document.querySelector(`[data-auth="${type}"]`).classList.add("active");

    const apikeyGroup = document.getElementById("apikey-group");
    const cookieGroup = document.getElementById("cookie-group");
    const hint = document.getElementById("auth-hint");

    if (type === "cookie") {
        apikeyGroup.style.display = "none";
        cookieGroup.style.display = "block";
        const presetId = document.getElementById("f-id").value;
        hint.textContent = COOKIE_HINTS[presetId] || "使用浏览器Cookie获取用量数据";
        hint.style.display = "block";
        document.getElementById("f-apikey").removeAttribute("required");
    } else {
        apikeyGroup.style.display = "block";
        cookieGroup.style.display = "none";
        hint.style.display = "none";
    }
}

async function testCurrentCookie() {
    const cookie = document.getElementById("f-cookie").value.trim();
    const presetId = document.getElementById("f-id").value || document.getElementById("f-type").value;
    const status = document.getElementById("cookie-status");

    if (!cookie) {
        status.textContent = "请输入Cookie";
        status.className = "cookie-status error";
        return;
    }

    if (!presetId || !COOKIE_PLATFORMS.includes(presetId)) {
        status.textContent = "请先选择平台";
        status.className = "cookie-status error";
        return;
    }

    status.textContent = "测试中...";
    status.className = "cookie-status testing";

    try {
        const result = await api("/cookie/test", "POST", {
            platform_type: presetId,
            cookie: cookie,
        });

        if (result.success) {
            status.textContent = "✓ Cookie有效";
            status.className = "cookie-status success";
        } else {
            status.textContent = "✗ " + (result.error || "无效");
            status.className = "cookie-status error";
        }
    } catch (e) {
        status.textContent = "✗ 测试失败";
        status.className = "cookie-status error";
    }
}

function supportsCookie(presetId) {
    return COOKIE_PLATFORMS.includes(presetId);
}

// ============================================================
// Render Cards
// ============================================================

function renderCards() {
    const grid = document.getElementById("card-grid");
    const empty = document.getElementById("empty-state");
    const platforms = config.platforms || {};
    const ids = Object.keys(platforms);

    if (ids.length === 0) {
        empty.style.display = "flex";
        grid.style.display = "none";
        return;
    }

    empty.style.display = "none";
    grid.style.display = "grid";

    grid.innerHTML = ids.map(id => {
        const p = platforms[id];
        const result = checkResults[id];
        const logo = LOGOS[p.type] || LOGOS[p.color] || defaultLogo(p);
        const statusClass = result ? (result.success ? "online" : "offline") : "";
        const isChecking = result && result._checking;

        return `
        <div class="card fade-in" id="card-${id}">
            <div class="card-header" onclick="openDetailModal('${id}')">
                <div class="card-logo">${logo}</div>
                <div class="card-info">
                    <div class="card-name">${esc(p.name)}</div>
                    <div class="card-type">${esc(p.description || typeLabel(p.type))}</div>
                </div>
                <div class="card-status ${isChecking ? 'checking' : statusClass}"></div>
            </div>
            <div class="card-body" onclick="openDetailModal('${id}')">
                ${renderMetric(id, p, result)}
            </div>
            <div class="card-footer">
                <span class="card-time">${result ? timeAgo(result.timestamp) : "未检测"}</span>
                <div class="card-actions">
                    <button class="btn-icon" title="检测" onclick="event.stopPropagation();checkPlatform('${id}')">
                        <svg width="14" height="14" viewBox="0 0 14 14" fill="none"><circle cx="7" cy="7" r="5" stroke="currentColor" stroke-width="1.3"/><path d="M7 4v3l2 1.5" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>
                    </button>
                    <button class="btn-icon" title="编辑" onclick="event.stopPropagation();openEditModal('${id}')">
                        <svg width="14" height="14" viewBox="0 0 14 14" fill="none"><path d="M10 2l2 2-7 7H3v-2l7-7z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>
                    </button>
                    <button class="btn-icon" title="删除" onclick="event.stopPropagation();deletePlatform('${id}')">
                        <svg width="14" height="14" viewBox="0 0 14 14" fill="none"><path d="M3 4h8l-.7 7a1 1 0 01-1 .9H4.7a1 1 0 01-1-.9L3 4zM5.5 6.5v3M8.5 6.5v3M2 4h10M5 4V2.5a.5.5 0 01.5-.5h3a.5.5 0 01.5.5V4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
                    </button>
                </div>
            </div>
        </div>`;
    }).join("");
}

// ============================================================
// Card Metrics - Platform-specific rendering
// ============================================================

function renderMetric(id, p, result) {
    if (!result) {
        return `<div class="card-metric"><span class="card-metric-label" style="font-size:14px">等待检测</span></div>`;
    }
    if (result._checking) {
        return `<div class="card-metric"><span class="spinner"></span><span class="card-metric-label">检测中...</span></div>`;
    }
    if (!result.success) {
        return `<div class="card-metric"><span class="card-metric-value" style="color:var(--error);font-size:16px">${esc(result.error || "查询失败")}</span></div>`;
    }

    const authBadge = result.auth_type === "cookie" ? '<span class="auth-badge cookie">Cookie</span>'
        : (result.auth_type === "api_key" ? '<span class="auth-badge apikey">API Key</span>' : '');

    // --- DeepSeek ---
    if (p.type === "deepseek" && result.recharge_balance !== undefined) {
        const bal = result.recharge_balance || 0;
        const balColor = bal > 50 ? "var(--success)" : bal > 10 ? "var(--warning)" : "var(--error)";
        return `
            <div class="card-metric">
                <span class="card-metric-value" style="color:${balColor}">¥${bal.toFixed(2)}</span>
                <span class="card-metric-label">充值余额</span>
                ${authBadge}
            </div>
            <div class="card-sub-metrics">
                <div class="sub-metric">
                    <span class="sub-metric-value">¥${(result.month_cost || 0).toFixed(2)}</span>
                    <span class="sub-metric-label">本月消费</span>
                </div>
                <div class="sub-metric">
                    <span class="sub-metric-value">¥${(result.today_cost || 0).toFixed(2)}</span>
                    <span class="sub-metric-label">本日消费</span>
                </div>
                <div class="sub-metric">
                    <span class="sub-metric-value">${formatNumber(result.today_requests || 0)}</span>
                    <span class="sub-metric-label">本日请求</span>
                </div>
                <div class="sub-metric">
                    <span class="sub-metric-value">${formatNumber(result.today_tokens || 0)}</span>
                    <span class="sub-metric-label">本日Token</span>
                </div>
            </div>`;
    }

    // --- MiMo Non-Token Plan (按量付费) ---
    if (result.gift_balance !== undefined && result.gift_balance !== null && p.type === "mimo") {
        const bal = result.balance || 0;
        const balColor = bal > 50 ? "var(--success)" : bal > 10 ? "var(--warning)" : "var(--error)";
        return `
            <div class="card-metric">
                <span class="card-metric-value" style="color:${balColor}">¥${bal.toFixed(2)}</span>
                <span class="card-metric-label">余额 (${esc(result.currency || "CNY")})</span>
                ${authBadge}
            </div>
            <div class="card-sub-metrics">
                <div class="sub-metric">
                    <span class="sub-metric-value">${formatNumber(result.input_tokens || 0)}</span>
                    <span class="sub-metric-label">输入Token</span>
                </div>
                <div class="sub-metric">
                    <span class="sub-metric-value">${formatNumber(result.output_tokens || 0)}</span>
                    <span class="sub-metric-label">输出Token</span>
                </div>
                <div class="sub-metric">
                    <span class="sub-metric-value">${formatNumber(result.cache_tokens || 0)}</span>
                    <span class="sub-metric-label">缓存Token</span>
                </div>
            </div>`;
    }

    // --- MiMo Token Plan ---
    if (result.usage_percent !== undefined && result.month_percent !== undefined && p.type === "mimo_token_plan") {
        const mPct = result.month_percent;
        const mColor = mPct > 90 ? "var(--error)" : mPct > 70 ? "var(--warning)" : "var(--success)";
        const mUsed = result.month_used || 0;
        const mLimit = result.month_limit || 0;
        const planName = result.plan_name || "";
        const planExpiry = result.plan_expiry || "";
        const autoRenew = result.auto_renew;
        const planExpired = result.plan_expired;

        const expiryBadge = planExpired
            ? '<span class="plan-badge expired">已过期</span>'
            : (planExpiry ? `<span class="plan-badge active">有效期至 ${esc(planExpiry)}</span>` : '');
        const renewBadge = autoRenew
            ? '<span class="plan-badge renew">自动续费</span>'
            : '<span class="plan-badge no-renew">无自动续费</span>';

        return `
            ${planName ? `<div class="card-plan-header"><span class="plan-name">${esc(planName)}</span>${expiryBadge}${renewBadge}</div>` : ''}
            <div class="card-metric">
                <span class="card-metric-value">${formatNumber(mUsed)}</span>
                <span class="card-metric-label">本月已用 / ${formatNumber(mLimit)}</span>
                ${authBadge}
            </div>
            <div class="progress-wrap">
                <div class="progress-bar"><div class="progress-fill" style="width:${mPct}%;background:${mColor}"></div></div>
                <div class="progress-label"><span>本月用量</span><span>${mPct}%</span></div>
            </div>`;
    }

    // --- Generic Token Plan (non-MiMo) ---
    if (result.usage_percent !== undefined) {
        const pct = result.usage_percent;
        const color = pct > 90 ? "var(--error)" : pct > 70 ? "var(--warning)" : "var(--success)";
        const total = result.usage_total || 0;
        const used = result.usage_used || 0;
        const remaining = result.usage_remaining || 0;

        return `
            <div class="card-metric">
                <span class="card-metric-value">${formatNumber(remaining)}</span>
                <span class="card-metric-label">剩余 Tokens</span>
                ${authBadge}
            </div>
            <div class="progress-wrap">
                <div class="progress-bar"><div class="progress-fill" style="width:${pct}%;background:${color}"></div></div>
                <div class="progress-label"><span>已用 ${formatNumber(used)}/${formatNumber(total)}</span><span>${pct}%</span></div>
            </div>`;
    }

    // --- Generic Balance ---
    const balance = result.balance;
    if (balance === "N/A" || balance === "无API，请查看控制台") {
        return `<div class="card-metric"><span class="card-metric-value" style="font-size:16px;color:var(--text-secondary)">Key 有效</span>${authBadge}</div>`;
    }
    if (typeof balance === "number") {
        return `
            <div class="card-metric">
                <span class="card-metric-value">¥${balance.toFixed(2)}</span>
                <span class="card-metric-label">可用余额</span>
                ${authBadge}
            </div>`;
    }
    return `<div class="card-metric"><span class="card-metric-value" style="font-size:16px">${esc(String(balance))}</span>${authBadge}</div>`;
}

// ============================================================
// Detail Modal
// ============================================================

function openDetailModal(id) {
    const p = config.platforms[id];
    const result = checkResults[id];
    if (!p) return;

    const modal = document.getElementById("detail-modal-overlay");
    const content = document.getElementById("detail-modal-content");

    content.innerHTML = renderDetailContent(id, p, result);
    modal.classList.add("active");
}

function closeDetailModal() {
    document.getElementById("detail-modal-overlay").classList.remove("active");
}

function renderDetailContent(id, p, result) {
    let html = `
        <div class="detail-header">
            <div class="detail-platform-info">
                <div class="detail-logo">${LOGOS[p.type] || defaultLogo(p)}</div>
                <div>
                    <div class="detail-name">${esc(p.name)}</div>
                    <div class="detail-type">${esc(p.description || typeLabel(p.type))}</div>
                </div>
            </div>
            ${p.console_url ? `<a class="detail-console-link" href="${esc(p.console_url)}" target="_blank">控制台 ↗</a>` : ''}
        </div>
    `;

    if (!result || result._checking) {
        html += '<div class="detail-loading">加载中...</div>';
    } else if (!result.success) {
        html += `<div class="detail-error">${esc(result.error || "查询失败")}</div>`;
    } else {
        // Platform-specific detail content
        if (id === "deepseek" || p.type === "deepseek") {
            html += renderDeepSeekDetail(result);
        } else if (p.type === "mimo_token_plan") {
            html += renderMiMoTokenPlanDetail(result);
        } else if (p.type === "mimo") {
            html += renderMiMoNonTokenDetail(result);
        } else {
            html += renderGenericDetail(result);
        }
    }

    return html;
}

// --- DeepSeek Detail ---
function renderDeepSeekDetail(result) {
    let html = '';

    // Summary cards
    html += '<div class="detail-summary-grid">';
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value" style="color:var(--success)">¥${(result.recharge_balance || 0).toFixed(2)}</div>
        <div class="detail-summary-label">充值余额</div>
    </div>`;
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value">¥${(result.month_cost || 0).toFixed(2)}</div>
        <div class="detail-summary-label">本月消费</div>
    </div>`;
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value">¥${(result.today_cost || 0).toFixed(2)}</div>
        <div class="detail-summary-label">本日消费</div>
    </div>`;
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value">${formatNumber(result.today_requests || 0)}</div>
        <div class="detail-summary-label">本日请求</div>
    </div>`;
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value">${formatNumber(result.today_tokens || 0)}</div>
        <div class="detail-summary-label">本日Token</div>
    </div>`;
    html += '</div>';

    // Daily cost bar chart
    const dailyHistory = result.daily_history || [];
    if (dailyHistory.length > 0) {
        html += '<div class="detail-chart-section">';
        html += '<div class="detail-chart-title">每日消费 (本月)</div>';
        html += renderDailyCostChart(dailyHistory);
        html += '</div>';
    }

    // Model stats
    const modelStats = result.model_stats || {};
    const modelNames = Object.keys(modelStats);
    if (modelNames.length > 0) {
        for (const modelName of modelNames) {
            const ms = modelStats[modelName];
            const isPro = modelName.includes("v4-pro") || modelName.includes("pro");
            const isFlash = modelName.includes("v4-flash") || modelName.includes("flash");
            const icon = isPro ? '⚡' : isFlash ? '💨' : '🤖';

            html += '<div class="detail-chart-section">';
            html += `<div class="detail-chart-title">${icon} ${esc(modelName)}</div>`;
            html += `<div class="detail-model-stats">
                <div class="detail-stat-row">
                    <span class="detail-stat-label">API请求次数</span>
                    <span class="detail-stat-value">${formatNumber(ms.requests)}</span>
                </div>
                <div class="detail-stat-row">
                    <span class="detail-stat-label">Token用量</span>
                    <span class="detail-stat-value">${formatNumber(ms.tokens)}</span>
                </div>
                <div class="detail-stat-row">
                    <span class="detail-stat-label">消费金额</span>
                    <span class="detail-stat-value">¥${(ms.cost || 0).toFixed(4)}</span>
                </div>
            </div>`;
            html += '</div>';
        }
    }

    return html;
}

// --- Daily Cost Chart (CSS bar chart) ---
function renderDailyCostChart(dailyHistory) {
    if (!dailyHistory || dailyHistory.length === 0) return '';

    // Sort by date and take last 15 days
    const sorted = [...dailyHistory].sort((a, b) => a.date.localeCompare(b.date)).slice(-15);
    const maxCost = Math.max(...sorted.map(d => d.cost), 0.01);

    let bars = sorted.map(d => {
        const pct = (d.cost / maxCost) * 100;
        const isToday = d.date === new Date().toISOString().split('T')[0];
        const dayNum = d.date.split('-')[2];
        return `<div class="chart-bar-wrap">
            <div class="chart-bar ${isToday ? 'today' : ''}" style="height:${Math.max(pct, 2)}%">
                <div class="chart-bar-tooltip">¥${d.cost.toFixed(2)}<br>${d.date}</div>
            </div>
            <div class="chart-bar-label">${dayNum}</div>
        </div>`;
    }).join('');

    return `<div class="chart-container"><div class="chart-bars">${bars}</div></div>`;
}

// --- MiMo Token Plan Detail ---
function renderMiMoTokenPlanDetail(result) {
    let html = '';

    const planName = result.plan_name || "N/A";
    const planExpiry = result.plan_expiry || "N/A";
    const planExpired = result.plan_expired;
    const autoRenew = result.auto_renew;

    html += '<div class="detail-summary-grid">';
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value">${esc(planName)}</div>
        <div class="detail-summary-label">套餐版本</div>
    </div>`;
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value">${esc(planExpiry)}</div>
        <div class="detail-summary-label">有效期至</div>
    </div>`;
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value" style="color:${planExpired ? 'var(--error)' : 'var(--success)'}">${planExpired ? '已过期' : '生效中'}</div>
        <div class="detail-summary-label">状态</div>
    </div>`;
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value" style="color:${autoRenew ? 'var(--success)' : 'var(--text-secondary)'}">${autoRenew ? '已开启' : '未开启'}</div>
        <div class="detail-summary-label">自动续费</div>
    </div>`;
    html += '</div>';

    // Token usage details
    const planTotal = result.usage_total || 0;
    const planUsed = result.usage_used || 0;
    const planRemaining = result.usage_remaining || 0;
    const planPct = result.usage_percent || 0;
    const monthUsed = result.month_used || 0;
    const monthLimit = result.month_limit || 0;
    const monthPct = result.month_percent || 0;

    html += '<div class="detail-usage-section">';
    html += '<div class="detail-chart-title">套餐用量</div>';
    html += `<div class="detail-stat-row">
        <span class="detail-stat-label">总Token</span>
        <span class="detail-stat-value">${formatNumber(planTotal)}</span>
    </div>`;
    html += `<div class="detail-stat-row">
        <span class="detail-stat-label">已使用</span>
        <span class="detail-stat-value">${formatNumber(planUsed)}</span>
    </div>`;
    html += `<div class="detail-stat-row">
        <span class="detail-stat-label">剩余</span>
        <span class="detail-stat-value" style="color:var(--success)">${formatNumber(planRemaining)}</span>
    </div>`;
    html += `<div class="detail-progress-wrap">
        <div class="detail-progress-bar"><div class="detail-progress-fill" style="width:${planPct}%;background:${planPct > 90 ? 'var(--error)' : planPct > 70 ? 'var(--warning)' : 'var(--success)'}"></div></div>
        <div class="detail-progress-label"><span>套餐总量</span><span>${planPct}%</span></div>
    </div>`;
    html += '</div>';

    html += '<div class="detail-usage-section">';
    html += '<div class="detail-chart-title">本月用量</div>';
    html += `<div class="detail-stat-row">
        <span class="detail-stat-label">本月已用</span>
        <span class="detail-stat-value">${formatNumber(monthUsed)}</span>
    </div>`;
    html += `<div class="detail-stat-row">
        <span class="detail-stat-label">本月限额</span>
        <span class="detail-stat-value">${formatNumber(monthLimit)}</span>
    </div>`;
    html += `<div class="detail-progress-wrap">
        <div class="detail-progress-bar"><div class="detail-progress-fill" style="width:${monthPct}%;background:${monthPct > 90 ? 'var(--error)' : monthPct > 70 ? 'var(--warning)' : 'var(--success)'}"></div></div>
        <div class="detail-progress-label"><span>本月用量</span><span>${monthPct}%</span></div>
    </div>`;
    html += '</div>';

    return html;
}

// --- MiMo Non-Token Detail ---
function renderMiMoNonTokenDetail(result) {
    let html = '';

    const bal = result.balance || 0;
    const gift = result.gift_balance || 0;
    const cash = result.cash_balance || 0;
    const frozen = result.frozen_balance || 0;

    html += '<div class="detail-summary-grid">';
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value" style="color:${bal > 50 ? 'var(--success)' : bal > 10 ? 'var(--warning)' : 'var(--error)'}">¥${bal.toFixed(2)}</div>
        <div class="detail-summary-label">总余额</div>
    </div>`;
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value">¥${cash.toFixed(2)}</div>
        <div class="detail-summary-label">现金</div>
    </div>`;
    html += `<div class="detail-summary-card">
        <div class="detail-summary-value">¥${gift.toFixed(2)}</div>
        <div class="detail-summary-label">赠送</div>
    </div>`;
    if (frozen > 0) {
        html += `<div class="detail-summary-card">
            <div class="detail-summary-value" style="color:var(--warning)">¥${frozen.toFixed(2)}</div>
            <div class="detail-summary-label">冻结</div>
        </div>`;
    }
    html += '</div>';

    // Token usage
    html += '<div class="detail-usage-section">';
    html += '<div class="detail-chart-title">Token 用量</div>';
    html += `<div class="detail-stat-row">
        <span class="detail-stat-label">输入 Token</span>
        <span class="detail-stat-value">${formatNumber(result.input_tokens || 0)}</span>
    </div>`;
    html += `<div class="detail-stat-row">
        <span class="detail-stat-label">输出 Token</span>
        <span class="detail-stat-value">${formatNumber(result.output_tokens || 0)}</span>
    </div>`;
    html += `<div class="detail-stat-row">
        <span class="detail-stat-label">缓存 Token</span>
        <span class="detail-stat-value">${formatNumber(result.cache_tokens || 0)}</span>
    </div>`;
    html += '</div>';

    // Cost info
    html += '<div class="detail-usage-section">';
    html += '<div class="detail-chart-title">费用信息</div>';
    html += `<div class="detail-stat-row">
        <span class="detail-stat-label">本月费用</span>
        <span class="detail-stat-value">¥${result.month_cost || "0.00"}</span>
    </div>`;
    html += `<div class="detail-stat-row">
        <span class="detail-stat-label">累计费用</span>
        <span class="detail-stat-value">¥${result.total_cost || "0.00"}</span>
    </div>`;
    html += '</div>';

    // Rate limits
    if (result.tpm || result.rpm) {
        html += '<div class="detail-usage-section">';
        html += '<div class="detail-chart-title">速率限制</div>';
        if (result.tpm) html += `<div class="detail-stat-row"><span class="detail-stat-label">TPM</span><span class="detail-stat-value">${formatNumber(result.tpm)}</span></div>`;
        if (result.rpm) html += `<div class="detail-stat-row"><span class="detail-stat-label">RPM</span><span class="detail-stat-value">${formatNumber(result.rpm)}</span></div>`;
        if (result.concurrency) html += `<div class="detail-stat-row"><span class="detail-stat-label">并发数</span><span class="detail-stat-value">${result.concurrency}</span></div>`;
        html += '</div>';
    }

    return html;
}

// --- Generic Detail ---
function renderGenericDetail(result) {
    let html = '';
    if (result.details) {
        html += '<div class="detail-usage-section">';
        for (const [k, v] of Object.entries(result.details)) {
            html += `<div class="detail-stat-row">
                <span class="detail-stat-label">${esc(k)}</span>
                <span class="detail-stat-value">${esc(String(v))}</span>
            </div>`;
        }
        html += '</div>';
    }
    if (result.note) {
        html += `<div class="detail-note">${esc(result.note)}</div>`;
    }
    return html;
}

// ============================================================
// Presets
// ============================================================

function renderPresets() {
    const grid = document.getElementById("preset-grid");
    grid.innerHTML = Object.entries(PRESETS).map(([id, p]) => {
        const logo = LOGOS[p.type] || "";
        return `
        <div class="preset-item" data-preset="${id}" onclick="selectPreset('${id}')">
            <div class="preset-logo">${logo}</div>
            <span class="preset-name">${esc(p.name)}</span>
        </div>`;
    }).join("");
}

function defaultLogo(p) {
    const letter = (p.name || "?")[0].toUpperCase();
    const color = p.color || "#666";
    return `<svg viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg"><rect width="48" height="48" rx="8" fill="${color}"/><text x="24" y="30" text-anchor="middle" font-family="system-ui" font-weight="700" font-size="18" fill="#fff">${letter}</text></svg>`;
}

// ============================================================
// Interactions
// ============================================================

async function checkPlatform(id) {
    const result = checkResults[id] || {};
    result._checking = true;
    checkResults[id] = result;
    renderCards();

    try {
        const data = await api("/balance/check", "POST", { platform_id: id });
        checkResults[id] = data;
        renderCards();
        if (data.success) {
            toast(`${config.platforms[id]?.name || id}: ${formatBalance(data)}`, "success");
        }
    } catch (e) {
        checkResults[id] = { success: false, error: e.message, timestamp: new Date().toISOString() };
        renderCards();
    }
}

async function refreshAll() {
    const btn = document.getElementById("btn-refresh");
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> 刷新中';

    for (const id of Object.keys(config.platforms)) {
        if (config.platforms[id].enabled !== false) {
            checkResults[id] = { ...(checkResults[id] || {}), _checking: true };
        }
    }
    renderCards();

    try {
        const data = await api("/check-all");
        for (const r of (data.results || [])) {
            checkResults[r.platform_id] = r;
        }
        renderCards();
        const success = (data.results || []).filter(r => r.success).length;
        const total = (data.results || []).length;
        toast(`已刷新 ${total} 个平台，${success} 个成功`, "success");
    } catch (e) {
        toast("刷新失败: " + e.message, "error");
    }

    btn.disabled = false;
    btn.innerHTML = `<svg width="14" height="14" viewBox="0 0 14 14" fill="none"><path d="M12 7A5 5 0 112.5 5.5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M12 2v3.5H8.5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg> 刷新全部`;
}

// ============================================================
// Add/Edit Modal
// ============================================================

function openAddModal() {
    editingId = null;
    document.getElementById("modal-title").textContent = "添加平台";
    document.getElementById("f-name").value = "";
    document.getElementById("f-apikey").value = "";
    document.getElementById("f-cookie").value = "";
    document.getElementById("f-console").value = "";
    document.getElementById("f-desc").value = "";
    document.getElementById("f-id").value = "";
    document.getElementById("f-type").value = "";
    document.getElementById("f-color").value = "";
    document.getElementById("preset-group").style.display = "block";
    document.querySelectorAll(".preset-item").forEach(el => el.classList.remove("active"));
    setAuthType("api_key");
    document.getElementById("cookie-status").textContent = "";
    document.getElementById("cookie-status").className = "cookie-status";
    document.getElementById("modal-overlay").classList.add("active");
}

function openEditModal(id) {
    editingId = id;
    const p = config.platforms[id];
    document.getElementById("modal-title").textContent = "编辑平台";
    document.getElementById("f-name").value = p.name || "";
    document.getElementById("f-apikey").value = p.api_key || "";
    document.getElementById("f-cookie").value = p.cookie || "";
    document.getElementById("f-console").value = p.console_url || "";
    document.getElementById("f-desc").value = p.description || "";
    document.getElementById("f-id").value = id;
    document.getElementById("f-type").value = p.type || "";
    document.getElementById("f-color").value = p.color || "";
    document.getElementById("preset-group").style.display = "none";

    const authType = p.auth_type || "api_key";
    setAuthType(authType);

    const cookieBtn = document.querySelector('[data-auth="cookie"]');
    if (supportsCookie(p.type)) {
        cookieBtn.style.display = "";
    } else {
        cookieBtn.style.display = "none";
        if (authType === "cookie") setAuthType("api_key");
    }

    document.getElementById("cookie-status").textContent = p.cookie ? "已保存Cookie" : "";
    document.getElementById("cookie-status").className = p.cookie ? "cookie-status saved" : "cookie-status";

    document.getElementById("modal-overlay").classList.add("active");
}

function closeModal(e) {
    if (e && e.target !== e.currentTarget) return;
    document.getElementById("modal-overlay").classList.remove("active");
    editingId = null;
}

function selectPreset(id) {
    const p = PRESETS[id];
    document.querySelectorAll(".preset-item").forEach(el => el.classList.remove("active"));
    document.querySelector(`[data-preset="${id}"]`).classList.add("active");
    document.getElementById("f-name").value = p.name;
    document.getElementById("f-type").value = p.type;
    document.getElementById("f-color").value = p.color;
    document.getElementById("f-console").value = p.console_url || "";
    document.getElementById("f-desc").value = p.description || "";
    if (!editingId) {
        document.getElementById("f-id").value = id;
    }

    const cookieBtn = document.querySelector('[data-auth="cookie"]');
    if (supportsCookie(p.type)) {
        cookieBtn.style.display = "";
        document.getElementById("auth-hint").textContent = COOKIE_HINTS[p.type] || "";
    } else {
        cookieBtn.style.display = "none";
        if (currentAuthType === "cookie") setAuthType("api_key");
    }
}

async function savePlatform() {
    const id = document.getElementById("f-id").value || document.getElementById("f-name").value.toLowerCase().replace(/[^a-z0-9]/g, "_");
    const authType = document.getElementById("auth-toggle").querySelector(".active").dataset.auth;
    const cookieValue = document.getElementById("f-cookie").value.trim();
    const apiKeyValue = document.getElementById("f-apikey").value.trim();

    const body = {
        id,
        name: document.getElementById("f-name").value.trim(),
        api_key: apiKeyValue,
        cookie: cookieValue,
        auth_type: authType,
        console_url: document.getElementById("f-console").value.trim(),
        description: document.getElementById("f-desc").value.trim(),
        type: document.getElementById("f-type").value || id,
        color: document.getElementById("f-color").value || "#666",
        enabled: true,
    };

    if (!body.name) {
        toast("请输入平台名称", "error");
        return;
    }
    if (authType === "api_key" && !body.api_key) {
        toast("请输入 API Key", "error");
        return;
    }
    if (authType === "cookie" && !body.cookie) {
        toast("请输入 Cookie", "error");
        return;
    }

    try {
        const result = await api("/config/platform", "POST", body);
        if (result.success) {
            config.platforms[id] = { ...config.platforms[id], ...body };
            closeModal();
            renderCards();
            toast(`${body.name} 已保存`, "success");
            checkPlatform(id);
        }
    } catch (e) {
        toast("保存失败: " + e.message, "error");
    }
}

async function deletePlatform(id) {
    const name = config.platforms[id]?.name || id;
    if (!confirm(`确定删除 "${name}" ？`)) return;
    try {
        const result = await api("/config/platform/delete", "POST", { id });
        if (result.success) {
            delete config.platforms[id];
            delete checkResults[id];
            renderCards();
            toast(`${name} 已删除`, "success");
        }
    } catch (e) {
        toast("删除失败: " + e.message, "error");
    }
}

// ============================================================
// Auto Refresh
// ============================================================

function startAutoRefresh() {
    if (autoRefreshTimer) clearInterval(autoRefreshTimer);
    const interval = (config.settings?.auto_refresh_interval || 300) * 1000;
    autoRefreshTimer = setInterval(() => {
        if (Object.keys(config.platforms).length > 0) {
            refreshAll();
        }
    }, interval);
}

// ============================================================
// Utilities
// ============================================================

function typeLabel(type) {
    const labels = {
        deepseek: "DeepSeek",
        kimi: "Kimi / Moonshot",
        glm: "GLM / 智谱AI",
        mimo: "Xiaomi MiMo",
        mimo_token_plan: "MiMo Token Plan",
        minimax: "MiniMax",
    };
    return labels[type] || type;
}

function esc(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

function timeAgo(ts) {
    if (!ts) return "未检测";
    const diff = (Date.now() - new Date(ts).getTime()) / 1000;
    if (diff < 60) return "刚刚";
    if (diff < 3600) return `${Math.floor(diff / 60)} 分钟前`;
    if (diff < 86400) return `${Math.floor(diff / 3600)} 小时前`;
    return `${Math.floor(diff / 86400)} 天前`;
}

function formatBalance(result) {
    if (result.usage_percent !== undefined) {
        return `剩余 ${formatNumber(result.usage_remaining)} tokens`;
    }
    if (typeof result.balance === "number") {
        return `¥${result.balance.toFixed(2)}`;
    }
    return String(result.balance || "N/A");
}

function formatNumber(n) {
    if (!n && n !== 0) return "N/A";
    if (n >= 1e8) return (n / 1e8).toFixed(1) + "亿";
    if (n >= 1e4) return (n / 1e4).toFixed(1) + "万";
    return n.toLocaleString();
}

function toast(msg, type = "success") {
    const container = document.getElementById("toast-container");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = msg;
    container.appendChild(el);
    setTimeout(() => {
        el.style.opacity = "0";
        el.style.transform = "translateY(8px)";
        el.style.transition = "all 0.2s ease";
        setTimeout(() => el.remove(), 200);
    }, 3000);
}

// ============================================================
// Keyboard Shortcuts
// ============================================================

document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
        closeModal();
        closeDetailModal();
    }
    if (e.key === "n" && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        openAddModal();
    }
});

// ============================================================
// Boot
// ============================================================

init();
