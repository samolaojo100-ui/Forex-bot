/*
 * TrendCraft — Live Frontend
 * Built by Sam Olaojo
 *
 * Current phase:
 * - Reads real data from FastAPI
 * - Displays account information
 * - Displays WATCH / QUALIFIED setups
 * - Displays trading mode
 * - Does NOT place trades
 */

"use strict";

const API_BASE =
    window.TRENDCRAFT_API_BASE ||
    "http://127.0.0.1:8000";


document.addEventListener(
    "DOMContentLoaded",
    () => {
        initializeTrendCraft();
    }
);


/* ============================================================
   INITIALIZATION
   ============================================================ */

async function initializeTrendCraft() {

    setupModeSelector();

    setupHelpDialog();

    setupRefreshButton();

    setupNavigation();

    setupClock();

    await loadDashboard();
}


/* ============================================================
   DASHBOARD API
   ============================================================ */

async function loadDashboard() {

    setRefreshState(true);

    try {

        const response = await fetch(
            `${API_BASE}/api/dashboard`,
            {
                method: "GET",
                headers: {
                    "Accept": "application/json",
                },
            }
        );

        if (!response.ok) {

            throw new Error(
                `Backend returned HTTP ${response.status}`
            );
        }

        const data =
            await response.json();

        renderDashboard(data);

        updateConnectionState(true);

    } catch (error) {

        console.error(
            "TrendCraft API error:",
            error
        );

        updateConnectionState(false);

        showNotice(
            "TrendCraft backend is unavailable."
        );

    } finally {

        setRefreshState(false);
    }
}


/* ============================================================
   DASHBOARD RENDERING
   ============================================================ */

function renderDashboard(data) {

    if (!data) {
        return;
    }

    const account =
        data.account || {};

    const watchlist =
        data.watchlist || {};

    const watched =
        Array.isArray(
            watchlist.watched
        )
            ? watchlist.watched
            : [];

    const qualified =
        Array.isArray(
            watchlist.qualified
        )
            ? watchlist.qualified
            : [];

    const mode =
        data.trading_mode || {};

    renderAccount(account);

    renderCounts(
        watched,
        qualified
    );

    renderWatchlist(
        watched,
        qualified
    );

    renderMode(
        mode
    );
}


/* ============================================================
   ACCOUNT
   ============================================================ */

function renderAccount(account) {

    const balanceElement =
        document.querySelector(
            "[data-account-balance]"
        );

    const equityElement =
        document.querySelector(
            "[data-account-equity]"
        );

    const accountTypeElement =
        document.querySelector(
            "[data-account-type]"
        );

    const brokerElement =
        document.querySelector(
            "[data-account-broker]"
        );

    const currency =
        account.currency || "USD";

    if (balanceElement) {

        balanceElement.textContent =
            formatMoney(
                account.balance,
                currency
            );
    }

    if (equityElement) {

        equityElement.textContent =
            formatMoney(
                account.equity,
                currency
            );
    }

    if (accountTypeElement) {

        accountTypeElement.textContent =
            account.account_type ||
            "Unknown";
    }

    if (brokerElement) {

        brokerElement.textContent =
            account.company ||
            account.server ||
            "Broker";
    }
}


/* ============================================================
   COUNTERS
   ============================================================ */

function renderCounts(
    watched,
    qualified
) {

    const watchCount =
        document.querySelector(
            "[data-watch-count]"
        );

    const qualifiedCount =
        document.querySelector(
            "[data-qualified-count]"
        );

    const setupCount =
        document.querySelector(
            "[data-setup-count]"
        );

    if (watchCount) {

        watchCount.textContent =
            String(
                watched.length
            );
    }

    if (qualifiedCount) {

        qualifiedCount.textContent =
            String(
                qualified.length
            );
    }

    if (setupCount) {

        setupCount.textContent =
            String(
                watched.length
                +
                qualified.length
            );
    }
}


/* ============================================================
   WATCHLIST
   ============================================================ */

function renderWatchlist(
    watched,
    qualified
) {

    const container =
        document.querySelector(
            "[data-watchlist]"
        ) ||
        document.getElementById(
            "setupList"
        );

    if (!container) {
        return;
    }

    const items = [
        ...qualified.map(
            item => ({
                ...item,
                status: "QUALIFIED",
            })
        ),

        ...watched.map(
            item => ({
                ...item,
                status: "WATCH",
            })
        ),
    ];

    if (!items.length) {

        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">◫</div>
                <h3>No active setups</h3>
                <p>
                    TrendCraft is scanning the market
                    for stronger opportunities.
                </p>
            </div>
        `;

        return;
    }

    container.innerHTML =
        items
            .map(
                item =>
                    createSetupCard(item)
            )
            .join("");
}


function createSetupCard(
    item
) {

    const pair =
        escapeHtml(
            item.pair ||
            "Unknown"
        );

    const direction =
        escapeHtml(
            String(
                item.direction ||
                ""
            ).toUpperCase()
        );

    const confidence =
        Number(
            item.confidence ||
            0
        );

    const confluence =
        Number(
            item.confluence ||
            0
        );

    const mtf =
        item.mtf_aligned
            ? "Aligned"
            : "Mixed";

    const status =
        String(
            item.status ||
            "WATCH"
        ).toUpperCase();

    const statusClass =
        status === "QUALIFIED"
            ? "qualified"
            : "watch";

    const directionClass =
        direction === "BUY"
            ? "buy"
            : "sell";

    const reason =
        escapeHtml(
            item.last_reason ||
            "TrendCraft is continuing to monitor this setup."
        );

    const entry =
        Number(
            item.entry ||
            0
        );

    const sl =
        Number(
            item.sl ||
            0
        );

    const tp1 =
        Number(
            item.tp1 ||
            0
        );

    return `
        <article
            class="setup-card block-card"
            data-signal-card
        >

            <div class="setup-main">

                <div class="pair-row">

                    <span class="pair">
                        ${pair}
                    </span>

                    <span
                        class="direction ${directionClass}"
                    >
                        ${direction}
                    </span>

                    <span
                        class="state ${statusClass}"
                    >
                        ${status}
                    </span>

                </div>


                <div class="setup-headline">

                    ${
                        status === "QUALIFIED"
                            ? "This setup has passed the qualification stage."
                            : "TrendCraft is still waiting for a cleaner entry."
                    }

                </div>


                <div class="setup-explain">

                    ${reason}

                </div>


                <div class="confidence-bar">

                    <div
                        class="confidence-fill"
                        data-confidence-bar
                        style="width:${confidence}%"
                    ></div>

                </div>


                <div class="setup-levels">

                    Entry:
                    <strong>
                        ${formatPrice(entry)}
                    </strong>

                    <span>•</span>

                    SL:
                    <strong>
                        ${formatPrice(sl)}
                    </strong>

                    <span>•</span>

                    TP1:
                    <strong>
                        ${formatPrice(tp1)}
                    </strong>

                </div>

            </div>


            <div class="setup-score">

                <div
                    class="score-ring ${
                        status === "QUALIFIED"
                            ? ""
                            : "amber"
                    }"
                    style="--score:${confidence}"
                >

                    <span>
                        ${confidence.toFixed(0)}%
                    </span>

                </div>

                <div class="score-label">
                    confidence
                </div>

            </div>


            <div class="setup-meta">

                <div>

                    <span>
                        Confluence
                    </span>

                    <strong>
                        ${confluence}/8
                    </strong>

                </div>


                <div>

                    <span>
                        MTF
                    </span>

                    <strong>
                        ${mtf}
                    </strong>

                </div>


                <div>

                    <span>
                        Status
                    </span>

                    <strong>
                        ${
                            status === "QUALIFIED"
                                ? "Ready"
                                : "Watching"
                        }
                    </strong>

                </div>

            </div>

        </article>
    `;
}


/* ============================================================
   TRADING MODE
   ============================================================ */

function setupModeSelector() {

    const buttons =
        document.querySelectorAll(
            "[data-trading-mode],"
            + ".mode-btn"
        );

    buttons.forEach(
        button => {

            button.addEventListener(
                "click",
                () => {

                    const mode =
                        String(
                            button.dataset.tradingMode ||
                            button.dataset.mode ||
                            "MANUAL"
                        ).toUpperCase();

                    updateMode(
                        mode
                    );
                }
            );
        }
    );
}


function renderMode(
    mode
) {

    updateMode(
        String(
            mode.mode ||
            "MANUAL"
        ).toUpperCase(),
        mode.description || ""
    );
}


function updateMode(
    mode,
    description = ""
) {

    const buttons =
        document.querySelectorAll(
            "[data-trading-mode],"
            + ".mode-btn"
        );

    buttons.forEach(
        button => {

            const buttonMode =
                String(
                    button.dataset.tradingMode ||
                    button.dataset.mode ||
                    "MANUAL"
                ).toUpperCase();

            button.classList.toggle(
                "active",
                buttonMode === mode
            );
        }
    );


    const modeLabel =
        document.querySelector(
            "[data-current-mode]"
        );

    if (modeLabel) {

        modeLabel.textContent =
            mode === "AUTOMATIC"
                ? "Automatic"
                : "Manual";
    }


    const modeDescription =
        document.querySelector(
            "[data-mode-description]"
        );


    const modeNote =
        document.querySelector(
            "[data-mode-note]"
        ) ||
        document.getElementById(
            "modeNote"
        );


    if (mode === "AUTOMATIC") {

        const text =
            description ||
            "Automatic execution is currently disabled during development.";

        if (modeDescription) {
            modeDescription.textContent =
                text;
        }

        if (modeNote) {
            modeNote.textContent =
                text;
        }

        showNotice(
            "Automatic trading is not enabled yet."
        );

        return;
    }


    const manualText =
        description ||
        "You stay in control. TrendCraft sends validated signals to you.";

    if (modeDescription) {
        modeDescription.textContent =
            manualText;
    }

    if (modeNote) {
        modeNote.textContent =
            manualText;
    }
}


/* ============================================================
   CONNECTION
   ============================================================ */

function updateConnectionState(
    connected
) {

    const elements =
        document.querySelectorAll(
            "[data-backend-status]"
        );

    elements.forEach(
        element => {

            if (connected) {

                element.textContent =
                    "Backend connected";

                element.classList.add(
                    "connected"
                );

                element.classList.remove(
                    "offline"
                );

            } else {

                element.textContent =
                    "Backend offline";

                element.classList.add(
                    "offline"
                );

                element.classList.remove(
                    "connected"
                );
            }
        }
    );


    const livePill =
        document.querySelector(
            ".status-pill.live"
        );

    if (!livePill) {
        return;
    }

    if (connected) {

        livePill.innerHTML =
            '<span class="dot"></span> Backend connected';

        return;
    }

    livePill.innerHTML =
        '<span class="dot"></span> Backend offline';
}


/* ============================================================
   REFRESH
   ============================================================ */

function setupRefreshButton() {

    const button =
        document.querySelector(
            "[data-refresh]"
        ) ||
        document.getElementById(
            "refreshBtn"
        );

    if (!button) {
        return;
    }

    button.addEventListener(
        "click",
        async () => {

            setRefreshState(
                true
            );

            await loadDashboard();

            setRefreshState(
                false
            );
        }
    );
}


function setRefreshState(
    loading
) {

    const button =
        document.querySelector(
            "[data-refresh]"
        ) ||
        document.getElementById(
            "refreshBtn"
        );

    if (!button) {
        return;
    }

    button.disabled =
        loading;

    button.classList.toggle(
        "loading",
        loading
    );

    if (
        button.dataset.originalText === undefined
    ) {

        button.dataset.originalText =
            button.textContent;
    }

    button.textContent =
        loading
            ? "Refreshing…"
            : button.dataset.originalText;
}


/* ============================================================
   NAVIGATION
   ============================================================ */

function setupNavigation() {

    const links =
        document.querySelectorAll(
            "[data-section]"
        );

    const sections =
        document.querySelectorAll(
            "[data-page-section]"
        );

    links.forEach(
        link => {

            link.addEventListener(
                "click",
                event => {

                    event.preventDefault();

                    const target =
                        link.dataset.section;

                    sections.forEach(
                        section => {

                            section.classList.toggle(
                                "active",
                                section.dataset.pageSection ===
                                    target
                            );
                        }
                    );

                    links.forEach(
                        item => {

                            item.classList.toggle(
                                "active",
                                item === link
                            );
                        }
                    );
                }
            );
        }
    );
}


/* ============================================================
   HELP DIALOG
   ============================================================ */

function setupHelpDialog() {

    const helpButton =
        document.getElementById(
            "helpBtn"
        );

    const dialog =
        document.getElementById(
            "helpDialog"
        );

    const closeButton =
        document.getElementById(
            "closeHelp"
        );

    helpButton?.addEventListener(
        "click",
        () => {
            dialog?.showModal();
        }
    );

    closeButton?.addEventListener(
        "click",
        () => {
            dialog?.close();
        }
    );
}


/* ============================================================
   CLOCK
   ============================================================ */

function setupClock() {

    const clocks =
        document.querySelectorAll(
            "[data-clock]"
        );

    if (!clocks.length) {
        return;
    }

    function tick() {

        const now =
            new Date();

        const text =
            now.toLocaleTimeString(
                [],
                {
                    hour: "2-digit",
                    minute: "2-digit",
                }
            );

        clocks.forEach(
            clock => {
                clock.textContent =
                    text;
            }
        );
    }

    tick();

    setInterval(
        tick,
        1000
    );
}


/* ============================================================
   NOTICES
   ============================================================ */

function showNotice(
    message
) {

    let notice =
        document.querySelector(
            "[data-toast]"
        );

    if (!notice) {

        notice =
            document.createElement(
                "div"
            );

        notice.dataset.toast =
            "true";

        notice.className =
            "trendcraft-toast";

        document.body.appendChild(
            notice
        );
    }

    notice.textContent =
        message;

    notice.classList.add(
        "visible"
    );

    clearTimeout(
        notice._timeout
    );

    notice._timeout =
        setTimeout(
            () => {

                notice.classList.remove(
                    "visible"
                );

            },
            3200
        );
}


/* ============================================================
   UTILITIES
   ============================================================ */

function formatMoney(
    value,
    currency = "USD"
) {

    const numeric =
        Number(
            value
        );

    if (
        Number.isNaN(
            numeric
        )
    ) {
        return "$0.00";
    }

    try {

        return new Intl.NumberFormat(
            "en-US",
            {
                style: "currency",
                currency:
                    currency || "USD",
                maximumFractionDigits: 2,
            }
        ).format(
            numeric
        );

    } catch {

        return `$${numeric.toFixed(2)}`;
    }
}


function formatPrice(
    value
) {

    const numeric =
        Number(
            value
        );

    if (
        Number.isNaN(
            numeric
        )
    ) {

        return "—";
    }

    return numeric >= 100
        ? numeric.toFixed(2)
        : numeric.toFixed(5);
}


function escapeHtml(
    value
) {

    return String(
        value
    )
        .replaceAll(
            "&",
            "&amp;"
        )
        .replaceAll(
            "<",
            "&lt;"
        )
        .replaceAll(
            ">",
            "&gt;"
        )
        .replaceAll(
            '"',
            "&quot;"
        )
        .replaceAll(
            "'",
            "&#039;"
        );
}