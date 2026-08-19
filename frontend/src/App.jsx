import { useCallback, useEffect, useState } from 'react'
import './App.css'

const API_BASE =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

const REFRESH_MS = 30_000

function formatNumber(value, digits = 2) {
  const number = Number(value)

  if (!Number.isFinite(number)) {
    return '—'
  }

  return number.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
}

function formatPercent(value) {
  const number = Number(value)

  if (!Number.isFinite(number)) {
    return '—'
  }

  return `${formatNumber(number, 1)}%`
}

function formatDate(value) {
  if (!value) {
    return '—'
  }

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return String(value)
  }

  return date.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function confidenceClass(confidence) {
  const value = Number(confidence)

  if (value >= 80) return 'high'
  if (value >= 60) return 'medium'
  return 'low'
}

function signalDirection(signal) {
  return (
    signal.direction ||
    signal.side ||
    signal.signal ||
    signal.action ||
    'BUY'
  )
}

function pairName(signal) {
  return (
    signal.pair ||
    signal.symbol ||
    signal.instrument ||
    signal.ticker ||
    'Unknown'
  )
}

function SignalCard({ signal }) {
  const direction = String(signalDirection(signal)).toUpperCase()
  const confidence = Number(signal.confidence)

  const isBuy =
    direction.includes('BUY') ||
    direction.includes('LONG') ||
    direction.includes('BULL')

  return (
    <article className="signal-card">
      <div className="signal-card-top">
        <div>
          <div className="signal-pair">{pairName(signal)}</div>
          <div className="signal-time">
            {formatDate(
              signal.timestamp ||
                signal.time ||
                signal.created_at ||
                signal.datetime
            )}
          </div>
        </div>

        <span className={`direction ${isBuy ? 'buy' : 'sell'}`}>
          {isBuy ? 'BUY' : 'SELL'}
        </span>
      </div>

      <div className="signal-price-row">
        <div>
          <span className="muted-label">Entry</span>
          <strong>
            {formatNumber(
              signal.entry ||
                signal.entry_price ||
                signal.price ||
                signal.close,
              5
            )}
          </strong>
        </div>

        <div>
          <span className="muted-label">Confidence</span>
          <strong className={`confidence ${confidenceClass(confidence)}`}>
            {formatPercent(confidence)}
          </strong>
        </div>
      </div>

      <div className="signal-levels">
        <div>
          <span>Stop Loss</span>
          <strong>
            {formatNumber(
              signal.stop_loss || signal.sl || signal.stop,
              5
            )}
          </strong>
        </div>

        <div>
          <span>Take Profit</span>
          <strong>
            {formatNumber(
              signal.take_profit || signal.tp || signal.target,
              5
            )}
          </strong>
        </div>
      </div>

      {signal.reason && (
        <div className="signal-reason">
          <span>Reason</span>
          <p>{signal.reason}</p>
        </div>
      )}
    </article>
  )
}

function App() {
  const [health, setHealth] = useState('checking')
  const [signals, setSignals] = useState([])
  const [history, setHistory] = useState([])
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [lastUpdated, setLastUpdated] = useState(null)

  const fetchJson = async (path) => {
    const response = await fetch(`${API_BASE}${path}`)

    if (!response.ok) {
      throw new Error(`${path} returned HTTP ${response.status}`)
    }

    return response.json()
  }

  const loadDashboard = useCallback(async () => {
    setError('')

    try {
      const [healthResult, latestResult, statsResult, historyResult] =
        await Promise.all([
          fetchJson('/health'),
          fetchJson('/signals/latest'),
          fetchJson('/stats'),
          fetchJson('/signals/history?limit=20'),
        ])

      setHealth(healthResult?.status === 'ok' ? 'online' : 'offline')

      setSignals(
        Array.isArray(latestResult?.signals)
          ? latestResult.signals
          : []
      )

      setStats(statsResult || null)

      setHistory(
        Array.isArray(historyResult)
          ? historyResult
          : Array.isArray(historyResult?.history)
            ? historyResult.history
            : Array.isArray(historyResult?.signals)
              ? historyResult.signals
              : []
      )

      setLastUpdated(new Date())
    } catch (err) {
      console.error(err)
      setHealth('offline')
      setError(
        `Could not connect to the trading API at ${API_BASE}.`
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadDashboard()

    const interval = window.setInterval(
      loadDashboard,
      REFRESH_MS
    )

    return () => window.clearInterval(interval)
  }, [loadDashboard])

  const totalSignals =
    Number(
      stats?.total_signals ??
        stats?.signals ??
        stats?.count ??
        history.length
    ) || 0

  const winRate =
    stats?.win_rate ??
    stats?.winRate ??
    stats?.performance?.win_rate

  const totalTrades =
    stats?.total_trades ??
    stats?.trades ??
    stats?.trade_count

  const pnl =
    stats?.pnl ??
    stats?.total_pnl ??
    stats?.profit_loss ??
    stats?.net_profit

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">FX</div>

          <div>
            <h1>Forex Command Center</h1>
            <p>Signal intelligence dashboard</p>
          </div>
        </div>

        <div className="system-status">
          <span
            className={`status-dot ${
              health === 'online' ? 'online' : 'offline'
            }`}
          />

          <span>
            API{' '}
            {health === 'online'
              ? 'Online'
              : health === 'checking'
                ? 'Checking'
                : 'Offline'}
          </span>

          <button
            className="refresh-button"
            onClick={loadDashboard}
            disabled={loading}
          >
            {loading ? 'Refreshing…' : 'Refresh'}
          </button>
        </div>
      </header>

      <main className="dashboard">
        {error && (
          <div className="error-banner">
            <strong>Backend connection problem</strong>
            <span>{error}</span>
          </div>
        )}

        <section className="hero">
          <div>
            <span className="eyebrow">LIVE MARKET MONITOR</span>
            <h2>Trading signals at a glance.</h2>
            <p>
              Monitor the signals generated by your existing Python
              trading engine without changing the strategy layer.
            </p>
          </div>

          <div className="hero-meta">
            <span>Auto refresh</span>
            <strong>30 seconds</strong>

            <span>Last updated</span>
            <strong>
              {lastUpdated
                ? lastUpdated.toLocaleTimeString()
                : '—'}
            </strong>
          </div>
        </section>

        <section className="metrics-grid">
          <div className="metric-card">
            <span>Live Signals</span>
            <strong>{signals.length}</strong>
            <small>Currently above display threshold</small>
          </div>

          <div className="metric-card">
            <span>Total Signals</span>
            <strong>{formatNumber(totalSignals, 0)}</strong>
            <small>Saved signal history</small>
          </div>

          <div className="metric-card">
            <span>Win Rate</span>
            <strong>
              {winRate == null
                ? '—'
                : formatPercent(winRate)}
            </strong>
            <small>
              {totalTrades == null
                ? 'Trade data'
                : `${formatNumber(totalTrades, 0)} trades`}
            </small>
          </div>

          <div className="metric-card">
            <span>Net P/L</span>
            <strong className={Number(pnl) >= 0 ? 'positive' : 'negative'}>
              {pnl == null ? '—' : formatNumber(pnl, 2)}
            </strong>
            <small>From backend statistics</small>
          </div>
        </section>

        <section className="content-grid">
          <div className="panel signals-panel">
            <div className="panel-header">
              <div>
                <span className="eyebrow">SIGNAL ENGINE</span>
                <h3>Latest signals</h3>
              </div>

              <span className="panel-count">
                {signals.length}
              </span>
            </div>

            {loading && signals.length === 0 ? (
              <div className="empty-state">
                Loading signals…
              </div>
            ) : signals.length === 0 ? (
              <div className="empty-state">
                <div className="empty-icon">◎</div>
                <strong>No active signals</strong>
                <p>
                  The backend is reachable, but no signal currently
                  meets the configured display threshold.
                </p>
              </div>
            ) : (
              <div className="signal-list">
                {signals.map((signal, index) => (
                  <SignalCard
                    key={
                      signal.id ||
                      signal.signal_id ||
                      `${pairName(signal)}-${index}`
                    }
                    signal={signal}
                  />
                ))}
              </div>
            )}
          </div>

          <aside className="panel history-panel">
            <div className="panel-header">
              <div>
                <span className="eyebrow">DATABASE</span>
                <h3>Recent history</h3>
              </div>
            </div>

            {history.length === 0 ? (
              <div className="empty-state compact">
                No saved signals yet.
              </div>
            ) : (
              <div className="history-list">
                {history.map((item, index) => {
                  const direction = String(
                    signalDirection(item)
                  ).toUpperCase()

                  const isBuy =
                    direction.includes('BUY') ||
                    direction.includes('LONG') ||
                    direction.includes('BULL')

                  return (
                    <div
                      className="history-row"
                      key={
                        item.id ||
                        item.signal_id ||
                        `history-${index}`
                      }
                    >
                      <div>
                        <strong>{pairName(item)}</strong>
                        <span>
                          {formatDate(
                            item.timestamp ||
                              item.time ||
                              item.created_at ||
                              item.datetime
                          )}
                        </span>
                      </div>

                      <div className="history-right">
                        <span
                          className={`mini-direction ${
                            isBuy ? 'buy' : 'sell'
                          }`}
                        >
                          {isBuy ? 'BUY' : 'SELL'}
                        </span>

                        <strong
                          className={`confidence ${confidenceClass(
                            item.confidence
                          )}`}
                        >
                          {formatPercent(item.confidence)}
                        </strong>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </aside>
        </section>
      </main>
    </div>
  )
}

export default App