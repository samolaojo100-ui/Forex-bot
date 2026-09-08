import React, { useEffect, useState, useCallback } from "react";
import {
  hasApiKey,
  setApiKey,
  getOwnerStatus,
  setAutomation,
  setBalance,
  getPendingApprovals,
  approvePending,
  rejectPending,
  getExecutions,
  getLatestSignals,
  getStats,
} from "./api.js";

// ============================================================
// KEY GATE
//
// The dashboard is useless without the owner API key, and the key
// itself is what authorizes every action below (including placing
// real trades). Ask for it once and keep it in localStorage rather
// than baking it into the built JS bundle.
// ============================================================

function KeyGate({ onSaved }) {
  const [value, setValue] = useState("");

  return (
    <div className="key-gate">
      <h1>TrendGuard</h1>
      <p>
        Enter your owner API key to unlock the control panel. This is
        the same value as OWNER_API_KEY on the backend, and it is
        stored only in this browser.
      </p>
      <input
        type="password"
        placeholder="Owner API key"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && value.trim()) {
            setApiKey(value.trim());
            onSaved();
          }
        }}
      />
      <button
        className="primary"
        style={{ marginTop: 12, width: "100%" }}
        onClick={() => {
          if (value.trim()) {
            setApiKey(value.trim());
            onSaved();
          }
        }}
      >
        Unlock
      </button>
    </div>
  );
}

// ============================================================
// STATUS PANEL
// ============================================================

function StatusPanel({ status, onToggleAutomation, onSaveBalance, busy }) {
  const [balanceInput, setBalanceInput] = useState("");

  useEffect(() => {
    if (status?.balance != null) {
      setBalanceInput(String(status.balance));
    }
  }, [status?.balance]);

  if (!status) {
    return (
      <div className="panel">
        <h2>Status</h2>
        <div className="empty-state">Loading…</div>
      </div>
    );
  }

  const mt5Connected = status.mt5?.connected;

  return (
    <div className="panel">
      <h2>Automation</h2>

      <div className="automation-switch">
        <button
          className={`toggle ${status.automation_enabled ? "on" : ""}`}
          onClick={() => onToggleAutomation(!status.automation_enabled)}
          disabled={busy}
          aria-pressed={status.automation_enabled}
          aria-label="Toggle automated live trading"
        >
          <span className="knob" />
        </button>
        <div className="automation-label">
          <span
            className={`state ${status.automation_enabled ? "on" : ""}`}
          >
            {status.automation_enabled ? "Live" : "Manual"}
          </span>
          <span className="hint">
            {status.automation_enabled
              ? "Qualified signals execute automatically"
              : "You approve every trade before it fires"}
          </span>
        </div>
      </div>

      <div className="field-row">
        <span className="label">Daily limit</span>
        <span className="value">
          {status.automated_decisions_today} / {status.daily_limit}
        </span>
      </div>

      <div className="field-row">
        <span className="label">MT5</span>
        <span className="value">
          <span className={`status-dot ${mt5Connected ? "ok" : "bad"}`} />
          {mt5Connected ? "Connected" : "Not connected"}
        </span>
      </div>

      <div style={{ marginTop: 14 }}>
        <div className="field-row" style={{ paddingBottom: 4 }}>
          <span className="label">Balance</span>
        </div>
        <div className="balance-row">
          <input
            type="number"
            value={balanceInput}
            onChange={(e) => setBalanceInput(e.target.value)}
          />
          <button
            onClick={() => onSaveBalance(parseFloat(balanceInput))}
            disabled={busy || !balanceInput}
          >
            Save
          </button>
        </div>
      </div>
    </div>
  );
}

// ============================================================
// PENDING APPROVALS
// ============================================================

function ApprovalsPanel({ approvals, onApprove, onReject, busyToken }) {
  return (
    <div className="panel">
      <h2>Pending approvals</h2>

      {approvals.length === 0 && (
        <div className="empty-state">Nothing waiting on you right now.</div>
      )}

      {approvals.map((a) => {
        const t = a.trade;
        const dirClass = (t.direction || "").toLowerCase() === "buy" ? "buy" : "sell";

        return (
          <div className="approval-card" key={a.token}>
            <div className="approval-head">
              <span className="pair">{t.pair}</span>
              <span className={`direction ${dirClass}`}>{t.direction}</span>
            </div>
            <div className="approval-details">
              <div>
                Confidence
                <div className="value">{t.confidence}%</div>
              </div>
              <div>
                Entry
                <div className="value">{t.entry}</div>
              </div>
              <div>
                Stop
                <div className="value">{t.stop_loss}</div>
              </div>
              <div>
                Target
                <div className="value">{t.take_profit}</div>
              </div>
              <div>
                Lot size
                <div className="value">{t.lot_size}</div>
              </div>
              <div>
                Risk
                <div className="value">
                  {t.risk_usd != null ? `$${Number(t.risk_usd).toFixed(2)}` : "—"}
                </div>
              </div>
            </div>
            <div className="approval-actions">
              <button
                className="primary"
                onClick={() => onApprove(a.token)}
                disabled={busyToken === a.token}
              >
                Execute live
              </button>
              <button
                className="reject"
                onClick={() => onReject(a.token)}
                disabled={busyToken === a.token}
              >
                Skip
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}

// ============================================================
// SIGNALS FEED
// ============================================================

function SignalsPanel({ signals }) {
  return (
    <div className="panel">
      <h2>Recent signals</h2>
      {signals.length === 0 && (
        <div className="empty-state">No signals in the last 30 minutes.</div>
      )}
      {signals.map((s) => (
        <div className="signal-row" key={s.id}>
          <span className="pair">{s.pair}</span>
          <span className="meta">{s.direction}</span>
          <span className="meta">{s.confidence}%</span>
          <span className="meta">{s.age_minutes}m ago</span>
        </div>
      ))}
    </div>
  );
}

// ============================================================
// STATS STRIP
// ============================================================

function StatsPanel({ stats }) {
  if (!stats) return null;

  return (
    <div className="panel">
      <h2>Performance</h2>
      <div className="stats-strip">
        <div className="stat">
          <div className="num">{stats.win_rate}%</div>
          <div className="label">Win rate</div>
        </div>
        <div className="stat">
          <div className="num buy">{stats.wins}</div>
          <div className="label">Wins</div>
        </div>
        <div className="stat">
          <div className="num sell">{stats.losses}</div>
          <div className="label">Losses</div>
        </div>
        <div className="stat">
          <div className="num">{stats.active_trades}</div>
          <div className="label">Active</div>
        </div>
        <div className="stat">
          <div className="num">{stats.avg_confidence}%</div>
          <div className="label">Avg confidence</div>
        </div>
      </div>
    </div>
  );
}

// ============================================================
// EXECUTION LOG
// ============================================================

function ExecutionsPanel({ executions }) {
  return (
    <div className="panel">
      <h2>Live execution log</h2>
      {executions.length === 0 && (
        <div className="empty-state">No live orders have been placed yet.</div>
      )}
      {executions.map((e) => (
        <div className="execution-row" key={e.id}>
          <span className="pair">{e.pair}</span>
          <span className="meta">{e.direction}</span>
          <span
            className="meta"
            style={{ color: e.success ? "var(--buy)" : "var(--sell)" }}
          >
            {e.success ? `Ticket #${e.ticket}` : "Failed"}
          </span>
          <span className="meta">
            {new Date(e.created_at).toLocaleString()}
          </span>
        </div>
      ))}
    </div>
  );
}

// ============================================================
// APP
// ============================================================

export default function App() {
  const [unlocked, setUnlocked] = useState(hasApiKey());
  const [status, setStatus] = useState(null);
  const [approvals, setApprovals] = useState([]);
  const [signals, setSignals] = useState([]);
  const [stats, setStats] = useState(null);
  const [executions, setExecutions] = useState([]);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [busyToken, setBusyToken] = useState(null);

  const refresh = useCallback(async () => {
    try {
      const [statusRes, approvalsRes, signalsRes, statsRes, execRes] =
        await Promise.all([
          getOwnerStatus(),
          getPendingApprovals(),
          getLatestSignals(20),
          getStats(),
          getExecutions(20),
        ]);

      setStatus(statusRes);
      setApprovals(approvalsRes.approvals);
      setSignals(signalsRes.signals);
      setStats(statsRes);
      setExecutions(execRes.executions);
      setError(null);
    } catch (e) {
      setError(e.message || "Could not reach the API.");
    }
  }, []);

  useEffect(() => {
    if (!unlocked) return;

    refresh();
    const interval = setInterval(refresh, 15000);
    return () => clearInterval(interval);
  }, [unlocked, refresh]);

  if (!unlocked) {
    return <KeyGate onSaved={() => setUnlocked(true)} />;
  }

  const handleToggleAutomation = async (enabled) => {
    setBusy(true);
    try {
      await setAutomation(enabled);
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSaveBalance = async (value) => {
    if (!value || value <= 0) return;
    setBusy(true);
    try {
      await setBalance(value);
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleApprove = async (token) => {
    setBusyToken(token);
    try {
      await approvePending(token);
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyToken(null);
    }
  };

  const handleReject = async (token) => {
    setBusyToken(token);
    try {
      await rejectPending(token);
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyToken(null);
    }
  };

  return (
    <div className="app">
      <div className="app-header">
        <div>
          <h1>TrendGuard</h1>
          <div className="subtitle">Live control panel</div>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="grid">
        <div>
          <StatusPanel
            status={status}
            onToggleAutomation={handleToggleAutomation}
            onSaveBalance={handleSaveBalance}
            busy={busy}
          />
        </div>

        <div>
          <ApprovalsPanel
            approvals={approvals}
            onApprove={handleApprove}
            onReject={handleReject}
            busyToken={busyToken}
          />

          <SignalsPanel signals={signals} />

          <StatsPanel stats={stats} />

          <ExecutionsPanel executions={executions} />
        </div>
      </div>
    </div>
  );
}