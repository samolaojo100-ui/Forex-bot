// Base URL of the FastAPI backend. Set VITE_API_BASE at build time
// (e.g. in a .env file: VITE_API_BASE=https://your-api.up.railway.app)
const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

function getApiKey() {
  return localStorage.getItem("trendguard_api_key") || "";
}

export function setApiKey(key) {
  localStorage.setItem("trendguard_api_key", key);
}

export function hasApiKey() {
  return Boolean(getApiKey());
}

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-API-Key": getApiKey(),
      ...(options.headers || {}),
    },
  });

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      // ignore parse failure, fall back to statusText
    }
    throw new Error(detail);
  }

  return res.json();
}

// Public, read-only endpoints
export const getStats = () => request("/stats");
export const getLatestSignals = (limit = 20) =>
  request(`/signals/latest?limit=${limit}`);
export const getHistory = (limit = 50) =>
  request(`/signals/history?limit=${limit}`);

// Owner endpoints (require API key)
export const getOwnerStatus = () => request("/owner/status");
export const setAutomation = (enabled) =>
  request("/owner/automation", {
    method: "POST",
    body: JSON.stringify({ enabled }),
  });
export const setBalance = (balance) =>
  request("/owner/balance", {
    method: "POST",
    body: JSON.stringify({ balance }),
  });
export const getPendingApprovals = () =>
  request("/owner/pending-approvals");
export const approvePending = (token) =>
  request(`/owner/pending-approvals/${token}/approve`, { method: "POST" });
export const rejectPending = (token) =>
  request(`/owner/pending-approvals/${token}/reject`, { method: "POST" });
export const getExecutions = (limit = 50) =>
  request(`/owner/executions?limit=${limit}`);