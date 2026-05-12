/* ============================================================
   AI Model Monitor - Frontend App
   ============================================================ */

// ---- 全局状态 ----
let appConfig = { platforms: {}, settings: {} };
let editingPlatformId = null;
let checkResults = {};
let refreshTimer = null;

// ---- 预设平台模板 ----
const PRESETS = {
    deepseek: {
        name: "DeepSeek",
        icon: "🔵",
        description: "DeepSeek 大模型平台",
        base_url: "https://api.deepseek.com",
        balance_endpoint: "/user/balance",
        docs_url: "https://platform.deepseek.com/api-docs/zh-cn/pricing",
        console_url: "https://platform.deepseek.com/settings/top-up"
    },
    kimi: {
        name: "Kimi (Moonshot)",
        icon: "🟣",
        description: "月之暗面 Kimi 大模型平台",
        base_url: "https://api.moonshot.cn",
        balance_endpoint: "/v1/users/me/balance",
        docs_url: "https://platform.moonshot.cn/docs/pricing/chat",
        console_url: "https://platform.moonshot.cn/console/balance"
    },
    glm: {
        name: "GLM (智谱AI)",
        icon: "🔴",
        description: "智谱 GLM 大模型平台",
        base_url: "https://open.bigmodel.cn/api/paas/v4",
        balance_endpoint: "/user/balance",
        docs_url: "https://bigmodel.cn/pricing",
        console_url: "https://bigmodel.cn/usercenter/proj-mgmt/apikeys"
    },
    mimo: {
        name: "MiMo (小米)",
        icon: "🟠",
        description: "小米 MiMo 大模型（按量付费）",
        base_url: "https://api.xiaomimimo.com",
        docs_url: "https://platform.xiaomimimo.com/docs",
        console_url: "https://platform.xiaomimimo.com/#/console/balance"
    },
    mimo_token_plan: {
        name: "MiMo Token Plan (小米)",
        icon: "🟡",
        description: "小米 MiMo Token Plan 套餐",
        base_url: "https://token-plan-cn.xiaomimimo.com/v1",
        docs_url: "https://platform.xiaomimimo.com/docs",
        console_url: "https://platform.xiaomimimo.com/#/console/balance"
    },
    minimax: {
        name: "MiniMax",
        icon: "🟢",
        description: "MiniMax 大模型平台",
        base_url: "https://api.minimax.chat",
        docs_url: "https://platform.minimaxi.com/docs",
        console_url: "https://platform.minimaxi.com/user-center/payment/balance"
    }
};

// ---- API 调用 ----
async function api(url, options = {}) {
    const resp = await fetch(url, {
        headers: { "Content-Type": "application/json", ...options.headers },
        ...options
    });
    return resp.json();
}

async function loadConfig() {
    appConfig = await api("/api/config");
    renderAll();
}

// ---- 渲染 ----
function renderAll() {
    const grid = document.getElementById("platformGrid");
    const empty = document.getElementById("emptyState");
    
    const platforms = appConfig.platforms || {};
    const hasPlatforms = Object.keys(platforms).length > 0;
    
    empty.style.display = hasPlatforms ? "none" : "block";
    grid.innerHTML = "";
    
    if (!hasPlatforms) return;
    
    for (const [pid, platform] of Object.entries(platforms)) {
        grid.appendChild(createPlatformCard(pid, platform));
    }
}

function createPlatformCard(pid, platform) {
    const result = checkResults[pid];
    const card = document.createElement("div");
    card.className = `platform-card ${platform.enabled ? "" : "disabled"}`;
    
    const balanceInfo = result ? formatBalance(pid, result) : {
        value: "—",
        className: "neutral",
        details: ""
    };
    
    const statusBadge = result 
        ? (result.success 
            ? '<span class="status-badge success">● 正常</span>'
            : (result.needs_key 
                ? '<span class="status-badge warning">⚠ 需配置</span>'
                : '<span class="status-badge danger">✕ 异常</span>'))
        : '<span class="status-badge info">○ 未检测</span>';
    
    const lastCheck = result?.timestamp 
        ? new Date(result.timestamp).toLocaleString("zh-CN") 
        : "尚未检测";
    
    const consoleLink = platform.console_url 
        ? `<a href="${platform.console_url}" target="_blank" rel="noopener">控制台</a>`
        : "";
    
    const docsLink = platform.docs_url
        ? `<a href="${platform.docs_url}" target="_blank" rel="noopener">文档</a>`
        : "";
    
    card.innerHTML = `
        <div class="platform-card-header">
            <div class="platform-info">
                <div class="platform-icon">${platform.icon || "⚪"}</div>
                <div>
                    <div class="platform-name">${platform.name || pid}</div>
                    <div class="platform-desc">${platform.description || pid}</div>
                </div>
            </div>
            <div class="platform-actions">
                ${statusBadge}
                <button class="btn-icon" onclick="editPlatform('${pid}')" title="编辑">✏️</button>
                <button class="btn-icon" onclick="deletePlatform('${pid}')" title="删除">🗑️</button>
            </div>
        </div>
        <div class="platform-balance">
            <div class="balance-label">余额</div>
            <div class="balance-value ${balanceInfo.className}">${balanceInfo.value}</div>
            ${balanceInfo.details}
        </div>
        <div class="platform-footer">
            <span>最后检测: ${lastCheck}</span>
            <span>
                ${consoleLink} 
                ${docsLink}
                <button class="btn btn-sm btn-primary" onclick="checkPlatform('${pid}')">🔍 检测</button>
            </span>
        </div>
    `;
    return card;
}

function formatBalance(pid, result) {
    if (!result) return { value: "—", className: "neutral", details: "" };
    
    if (!result.success) {
        return {
            value: "查询失败",
            className: "danger",
            details: `<div style="font-size:0.8rem;color:var(--text-muted);margin-top:4px">${result.error || "未知错误"}</div>`
        };
    }
    
    const balance = result.balance;
    
    switch (pid) {
        case "deepseek":
            return {
                value: `¥${Number(balance).toFixed(2)}`,
                className: getBalanceClass(Number(balance)),
                details: `
                    <div class="balance-details">
                        <div class="balance-detail-item">
                            <span class="balance-detail-label">充值</span>
                            <span class="balance-detail-value">¥${Number(result.topped_up_balance || 0).toFixed(2)}</span>
                        </div>
                        <div class="balance-detail-item">
                            <span class="balance-detail-label">赠送</span>
                            <span class="balance-detail-value">¥${Number(result.granted_balance || 0).toFixed(2)}</span>
                        </div>
                    </div>`
            };
        case "kimi":
            return {
                value: `¥${Number(balance).toFixed(2)}`,
                className: getBalanceClass(Number(balance)),
                details: `
                    <div class="balance-details">
                        <div class="balance-detail-item">
                            <span class="balance-detail-label">现金</span>
                            <span class="balance-detail-value">¥${Number(result.cash_balance || 0).toFixed(2)}</span>
                        </div>
                        <div class="balance-detail-item">
                            <span class="balance-detail-label">代金券</span>
                            <span class="balance-detail-value">¥${Number(result.voucher_balance || 0).toFixed(2)}</span>
                        </div>
                    </div>`
            };
        case "glm":
            if (typeof balance === "number") {
                return {
                    value: `¥${balance.toFixed(2)}`,
                    className: getBalanceClass(balance),
                    details: ""
                };
            }
            return {
                value: "需控制台查看",
                className: "warning",
                details: `<div style="font-size:0.8rem;color:var(--text-muted);margin-top:4px">${result.note || ""}</div>`
            };
        case "mimo":
        case "mimo_token_plan":
        case "minimax":
            if (result.key_valid) {
                return {
                    value: "✅ Key有效",
                    className: "success",
                    details: `<div style="font-size:0.8rem;color:var(--text-muted);margin-top:4px">${result.note || "无余额API，请查看控制台"}</div>`
                };
            }
            return {
                value: "Key无效",
                className: "danger",
                details: `<div style="font-size:0.8rem;color:var(--text-muted);margin-top:4px">${result.error || ""}</div>`
            };
        default:
            return {
                value: String(balance || "—"),
                className: "neutral",
                details: ""
            };
    }
}

function getBalanceClass(amount) {
    if (amount <= 0) return "danger";
    if (amount < 5) return "warning";
    return "positive";
}

// ---- 操作函数 ----
async function checkPlatform(pid) {
    toast("info", `正在检测 ${pid}...`);
    const result = await api("/api/balance/check", {
        method: "POST",
        body: JSON.stringify({ platform_id: pid })
    });
    checkResults[pid] = result;
    renderAll();
    if (result.success) {
        toast("success", `${result.platform_name || pid} 检测成功`);
    } else {
        toast("error", `${pid}: ${result.error}`);
    }
}

async function checkAll() {
    const btn = document.getElementById("btnCheckAll");
    btn.classList.add("spinning");
    btn.disabled = true;
    
    toast("info", "正在检测所有已启用平台...");
    
    const data = await api("/api/check-all");
    if (data.results) {
        for (const r of data.results) {
            checkResults[r.platform_id] = r;
        }
    }
    
    renderAll();
    btn.classList.remove("spinning");
    btn.disabled = false;
    
    const success = data.results?.filter(r => r.success).length || 0;
    const total = data.results?.length || 0;
    toast("success", `检测完成: ${success}/${total} 个平台正常`);
}

function showAddPlatform() {
    editingPlatformId = null;
    document.getElementById("configModalTitle").textContent = "➕ 添加平台";
    document.getElementById("quickSelect").style.display = "block";
    clearForm();
    renderPresets();
    showModal("configModal");
}

function editPlatform(pid) {
    editingPlatformId = pid;
    const platform = appConfig.platforms[pid];
    if (!platform) return;
    
    document.getElementById("configModalTitle").textContent = "✏️ 编辑平台";
    document.getElementById("quickSelect").style.display = "none";
    
    document.getElementById("cfg_id").value = pid;
    document.getElementById("cfg_id").disabled = true;
    document.getElementById("cfg_name").value = platform.name || "";
    document.getElementById("cfg_icon").value = platform.icon || "";
    document.getElementById("cfg_apikey").value = platform.api_key || "";
    document.getElementById("cfg_baseurl").value = platform.base_url || "";
    document.getElementById("cfg_desc").value = platform.description || "";
    document.getElementById("cfg_enabled").checked = platform.enabled !== false;
    document.getElementById("cfg_console").value = platform.console_url || "";
    
    showModal("configModal");
}

async function deletePlatform(pid) {
    const platform = appConfig.platforms[pid];
    if (!confirm(`确定要删除平台 "${platform?.name || pid}" 吗？\n删除后需要重新录入API Key才能恢复。`)) return;
    
    await api("/api/config/platform/delete", {
        method: "POST",
        body: JSON.stringify({ id: pid })
    });
    
    delete checkResults[pid];
    await loadConfig();
    toast("success", `已删除平台: ${platform?.name || pid}`);
}

function savePlatform() {
    const id = document.getElementById("cfg_id").value.trim();
    if (!id) {
        toast("error", "请输入平台 ID");
        return;
    }
    
    // 验证ID格式
    if (!/^[a-zA-Z0-9_]+$/.test(id)) {
        toast("error", "平台ID只能包含字母、数字和下划线");
        return;
    }
    
    if (!editingPlatformId && appConfig.platforms[id]) {
        toast("error", `平台ID "${id}" 已存在`);
        return;
    }
    
    const data = {
        id: id,
        name: document.getElementById("cfg_name").value.trim() || id,
        icon: document.getElementById("cfg_icon").value.trim() || "⚪",
        api_key: document.getElementById("cfg_apikey").value.trim(),
        base_url: document.getElementById("cfg_baseurl").value.trim(),
        description: document.getElementById("cfg_desc").value.trim(),
        enabled: document.getElementById("cfg_enabled").checked,
        console_url: document.getElementById("cfg_console").value.trim(),
    };
    
    api("/api/config/platform", {
        method: "POST",
        body: JSON.stringify(data)
    }).then(() => {
        loadConfig();
        closeModal("configModal");
        toast("success", `平台 "${data.name}" 配置已保存`);
        
        // 如果是新增且有API Key，自动检测
        if (!editingPlatformId && data.api_key) {
            setTimeout(() => checkPlatform(id), 500);
        }
    });
}

function saveSettings() {
    appConfig.settings = {
        auto_refresh_interval: parseInt(document.getElementById("set_interval").value) || 300,
        theme: document.getElementById("set_theme").value
    };
    
    api("/api/config", {
        method: "POST",
        body: JSON.stringify({ settings: appConfig.settings })
    }).then(() => {
        setupAutoRefresh();
        closeModal("settingsModal");
        toast("success", "设置已保存");
    });
}

function showSettings() {
    document.getElementById("set_interval").value = appConfig.settings?.auto_refresh_interval || 300;
    document.getElementById("set_theme").value = appConfig.settings?.theme || "dark";
    showModal("settingsModal");
}

function exportConfig() {
    // 导出时隐藏API Key
    const exportData = JSON.parse(JSON.stringify(appConfig));
    for (const pid of Object.keys(exportData.platforms || {})) {
        if (exportData.platforms[pid].api_key) {
            exportData.platforms[pid].api_key = "***" + exportData.platforms[pid].api_key.slice(-4);
        }
    }
    const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `ai-monitor-config-${new Date().toISOString().slice(0,10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
    toast("success", "配置已导出（API Key已脱敏）");
}

// ---- 预设选择 ----
function renderPresets() {
    const container = document.getElementById("platformPresets");
    container.innerHTML = "";
    
    for (const [pid, preset] of Object.entries(PRESETS)) {
        const exists = appConfig.platforms[pid];
        const btn = document.createElement("div");
        btn.className = `preset-btn ${exists ? "active" : ""}`;
        btn.innerHTML = `<span class="preset-icon">${preset.icon}</span> ${preset.name}${exists ? " ✓" : ""}`;
        btn.onclick = () => fillPreset(pid, preset);
        container.appendChild(btn);
    }
}

function fillPreset(pid, preset) {
    document.getElementById("cfg_id").value = pid;
    document.getElementById("cfg_id").disabled = true;
    document.getElementById("cfg_name").value = preset.name;
    document.getElementById("cfg_icon").value = preset.icon;
    document.getElementById("cfg_baseurl").value = preset.base_url || "";
    document.getElementById("cfg_desc").value = preset.description || "";
    document.getElementById("cfg_console").value = preset.console_url || "";
    document.getElementById("cfg_enabled").checked = true;
    document.getElementById("cfg_apikey").focus();
}

// ---- 工具函数 ----
function clearForm() {
    ["cfg_id", "cfg_name", "cfg_icon", "cfg_apikey", "cfg_baseurl", "cfg_desc", "cfg_console"].forEach(id => {
        document.getElementById(id).value = "";
    });
    document.getElementById("cfg_id").disabled = false;
    document.getElementById("cfg_enabled").checked = true;
}

function showModal(id) {
    document.getElementById(id).style.display = "flex";
}

function closeModal(id) {
    document.getElementById(id).style.display = "none";
}

function togglePassword(inputId) {
    const input = document.getElementById(inputId);
    input.type = input.type === "password" ? "text" : "password";
}

function toast(type, message) {
    const container = document.getElementById("toastContainer");
    const icons = { success: "✅", error: "❌", warning: "⚠️", info: "ℹ️" };
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.innerHTML = `<span>${icons[type] || ""}</span> <span>${message}</span>`;
    container.appendChild(el);
    setTimeout(() => el.remove(), 4000);
}

function setupAutoRefresh() {
    if (refreshTimer) clearInterval(refreshTimer);
    const interval = appConfig.settings?.auto_refresh_interval;
    if (interval && interval > 0) {
        refreshTimer = setInterval(checkAll, interval * 1000);
    }
}

// ---- 初始化 ----
(async function init() {
    await loadConfig();
    setupAutoRefresh();
    
    // 如果有已配置平台，自动执行首次检测
    const platforms = appConfig.platforms || {};
    const enabledWithKey = Object.entries(platforms)
        .filter(([_, p]) => p.enabled && p.api_key);
    
    if (enabledWithKey.length > 0) {
        setTimeout(checkAll, 800);
    }
})();
