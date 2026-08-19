import logging

from telegram import Update
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    filters,
)
from telegram.constants import ParseMode

from data_fetcher import fetch_multiple_pairs

from signal_engine import (
    scan_pairs,
    force_scan_pairs,
    analyze_pair,
    score_indicators,
)

from indicators import compute_indicators

from formatter import (
    format_signal,
    format_no_trade,
    format_no_signal,
    format_scanning,
    format_status,
)

from session_manager import (
    get_current_session,
    minutes_to_next_scan,
    is_weekend,
)

from user_settings import (
    get_balance,
    set_balance,
    is_authorized,
    approve_user,
    list_approved_users,
    add_pending,
    remove_pending,
    next_pending,
    list_pending,
)

from config import (
    ALL_PAIRS,
    CRYPTO_PAIRS,
    OWNER_USERNAME,
    OWNER_CHAT_ID,
)

from news_filter import get_upcoming_events
from stocks_engine import (
    fetch_stock_pairs,
    STOCK_PAIRS,
)


# ============================================================
# LOGGING
# ============================================================

logger = logging.getLogger(__name__)


# ============================================================
# CONSTANTS
# ============================================================

ASK_BAL = 1

MIN_CONFIDENCE_TO_SHOW = 70


# ============================================================
# CONFIDENCE FILTER
# ============================================================

def filter_by_confidence(
    signals,
    min_confidence=MIN_CONFIDENCE_TO_SHOW,
):
    return [
        s
        for s in signals
        if s.confidence >= min_confidence
    ]


# ============================================================
# AUTHORIZATION
# ============================================================

async def require_authorized(update):
    """
    Allow the bot owner automatically.

    Other users must be approved before they can
    use protected commands.
    """

    user = update.effective_user
    chat_id = update.effective_chat.id

    # --------------------------------------------------------
    # OWNER ALWAYS HAS ACCESS
    # --------------------------------------------------------

    if str(chat_id) == str(OWNER_CHAT_ID):
        return True

    # --------------------------------------------------------
    # APPROVED USERS
    # --------------------------------------------------------

    if is_authorized(chat_id):
        return True

    # --------------------------------------------------------
    # ADD USER TO PENDING
    # --------------------------------------------------------

    add_pending(
        chat_id,
        user.full_name,
        user.username or "none",
    )

    # --------------------------------------------------------
    # TELL USER ACCESS IS PENDING
    # --------------------------------------------------------

    await update.message.reply_text(
        "🔒 *Access Pending Approval*\n\n"
        "Your request has been sent to the owner.\n\n"
        f"👤 You can also message: @{OWNER_USERNAME}\n\n"
        f"_Your Chat ID:_ `{chat_id}`\n\n"
        "✅ You will be notified once approved.",
        parse_mode=ParseMode.MARKDOWN,
    )

    # --------------------------------------------------------
    # NOTIFY OWNER
    # --------------------------------------------------------

    try:
        await update.get_bot().send_message(
            chat_id=OWNER_CHAT_ID,
            text=(
                "🔔 *New Access Request*\n\n"
                f"👤 Name: {user.full_name}\n"
                f"🆔 Chat ID: `{chat_id}`\n"
                f"📛 Username: @{user.username or 'none'}\n\n"
                "To approve, send:\n"
                f"`/approve {chat_id}`"
            ),
            parse_mode=ParseMode.MARKDOWN,
        )

    except Exception as e:
        logger.warning(
            "Could not notify owner: %s",
            e,
        )

    return False


# ============================================================
# /START
# ============================================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await require_authorized(update):
        return

    chat_id = update.effective_chat.id

    balance = get_balance(chat_id)

    if balance:
        bal_line = (
            f"💰 Balance: *${balance:,.2f}*"
        )
    else:
        bal_line = (
            "💰 _Balance not set — use /setbalance_"
        )

    await update.message.reply_text(
        "🤖 *TrendGuard AI*\n\n"
        f"{bal_line}\n\n"

        "📌 *Commands:*\n"
        "/signal — full scan (forex + gold + crypto)\n"
        "/crypto — crypto only (24/7)\n"
        "/stocks — US stocks scan (weekdays)\n"
        "/setbalance — set your trading balance\n"
        "/status — session info + upcoming news\n"
        "/help — how to use this bot\n\n"

        "✅ 8 indicators · 4 timeframes\n"
        "✅ TP1, TP2, TP3 + Invalidation\n"
        "✅ 7 AI Agents · News filter\n"
        f"✅ Only shows signals ≥ "
        f"{MIN_CONFIDENCE_TO_SHOW}% confidence\n"
        "✅ Session-aware auto-signals",

        parse_mode=ParseMode.MARKDOWN,
    )


# ============================================================
# /SIGNAL
# ============================================================

async def signal_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await require_authorized(update):
        return

    chat_id = update.effective_chat.id
    balance = get_balance(chat_id)

    if not balance:
        await update.message.reply_text(
            "⚠️ *No balance set.*\n\n"
            "Use /setbalance first.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    if is_weekend():
        await update.message.reply_text(
            "📅 *Forex closed (Weekend)*\n\n"
            "Use /crypto for 24/7 crypto signals.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    msg = await update.message.reply_text(
        format_scanning(),
        parse_mode=ParseMode.MARKDOWN,
    )

    try:
        # ----------------------------------------------------
        # FETCH DATA
        # ----------------------------------------------------

        data_map = await fetch_multiple_pairs(
            ALL_PAIRS
        )

        if not data_map:
            await msg.edit_text(
                "❌ Could not fetch market data.\n\n"
                "Check TwelveData API key in Railway variables.",
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        # ----------------------------------------------------
        # SCAN
        # ----------------------------------------------------

        signals = await scan_pairs(
            data_map,
            balance,
        )

        signals = filter_by_confidence(
            signals
        )

        if not signals:
            await msg.edit_text(
                format_no_signal(),
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        # ----------------------------------------------------
        # TOP SIGNALS
        # ----------------------------------------------------

        top = signals[:3]

        await msg.delete()

        await context.bot.send_message(
            chat_id=chat_id,
            text=(
                "📊 *TrendGuard AI — Scan Results*\n"
                f"Found *{len(signals)}* signal(s) "
                f"≥{MIN_CONFIDENCE_TO_SHOW}% — "
                f"top {len(top)} shown\n"
                f"💰 Balance: `${balance:,.2f}` · "
                "Risk: `1%`"
            ),
            parse_mode=ParseMode.MARKDOWN,
        )

        for i, sig in enumerate(top, 1):
            await context.bot.send_message(
                chat_id=chat_id,
                text=format_signal(
                    sig,
                    i,
                    len(top),
                ),
                parse_mode=ParseMode.MARKDOWN,
            )

    except Exception as e:

        logger.error(
            "signal_command error: %s",
            e,
            exc_info=True,
        )

        try:
            await msg.edit_text(
                f"❌ Error: `{e}`",
                parse_mode=ParseMode.MARKDOWN,
            )
        except Exception:
            pass


# ============================================================
# /CRYPTO
# ============================================================

async def crypto_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    """
    Scan crypto markets 24/7.

    Unlike /signal, this command uses force_scan_pairs()
    so crypto setups are not rejected solely because they
    failed the normal no-trade gates.

    The strongest three setups are displayed regardless
    of whether they reach the normal 70% confidence filter.
    """

    if not await require_authorized(update):
        return

    chat_id = update.effective_chat.id
    balance = get_balance(chat_id)

    if not balance:
        await update.message.reply_text(
            "⚠️ *No balance set.*\n\n"
            "Use /setbalance first.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    msg = await update.message.reply_text(
        format_scanning(crypto_only=True),
        parse_mode=ParseMode.MARKDOWN,
    )

    try:
        # ----------------------------------------------------
        # FETCH CRYPTO DATA
        # ----------------------------------------------------

        data_map = await fetch_multiple_pairs(
            CRYPTO_PAIRS
        )

        if not data_map:
            await msg.edit_text(
                "❌ Could not fetch market data.\n\n"
                "TwelveData limit may be reached.",
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        # ----------------------------------------------------
        # CRYPTO FORCE SCAN
        # ----------------------------------------------------

        signals = await force_scan_pairs(
            data_map,
            balance,
        )

        # ----------------------------------------------------
        # IMPORTANT:
        #
        # Do NOT apply filter_by_confidence() here.
        #
        # Crypto is 24/7 and force_scan_pairs() is intended
        # to return the strongest available setups even when
        # they do not satisfy the normal no-trade gates.
        # ----------------------------------------------------

        signals.sort(
            key=lambda s: s.confidence,
            reverse=True,
        )

        # ----------------------------------------------------
        # NO CRYPTO SETUPS AT ALL
        # ----------------------------------------------------

        if not signals:
            await msg.edit_text(
                "🔍 *Crypto Scan Complete*\n\n"
                "No crypto setups could be generated "
                "from the available market data.\n\n"
                "⏳ Try again in 30 minutes.",
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        # ----------------------------------------------------
        # TOP 3 CRYPTO SETUPS
        # ----------------------------------------------------

        top = signals[:3]

        await msg.delete()

        # ----------------------------------------------------
        # HEADER
        # ----------------------------------------------------

        await context.bot.send_message(
            chat_id=chat_id,
            text=(
                "₿ *TrendGuard AI — Crypto Scan*\n"
                f"Scanned *{len(data_map)}* pairs — "
                f"generated *{len(signals)}* setup(s)\n"
                f"Showing top *{len(top)}* by confidence\n"
                f"💰 Balance: `${balance:,.2f}` · "
                "Risk: `1%`\n\n"
                "⚠️ Crypto setups are ranked by strength. "
                "They may not pass the normal 70% quality gate."
            ),
            parse_mode=ParseMode.MARKDOWN,
        )

        # ----------------------------------------------------
        # SEND TOP CRYPTO SIGNALS
        # ----------------------------------------------------

        for i, sig in enumerate(top, 1):

            await context.bot.send_message(
                chat_id=chat_id,
                text=format_signal(
                    sig,
                    i,
                    len(top),
                ),
                parse_mode=ParseMode.MARKDOWN,
            )

    except Exception as e:

        logger.error(
            "crypto_command error: %s",
            e,
            exc_info=True,
        )

        try:
            await msg.edit_text(
                f"❌ Error: `{e}`",
                parse_mode=ParseMode.MARKDOWN,
            )
        except Exception:
            pass


# ============================================================
# /STOCKS
# ============================================================

async def stocks_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await require_authorized(update):
        return

    chat_id = update.effective_chat.id
    balance = get_balance(chat_id)

    if not balance:
        await update.message.reply_text(
            "⚠️ *No balance set.*\n\n"
            "Use /setbalance first.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    if is_weekend():
        await update.message.reply_text(
            "📅 *NYSE closed (Weekend)*\n\n"
            "Use /crypto for 24/7 crypto signals.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    msg = await update.message.reply_text(
        "📈 *Scanning US Stocks...*\n\n"
        "AAPL · TSLA · NVDA · AMZN · MSFT\n\n"
        "⏳ _Please wait..._",
        parse_mode=ParseMode.MARKDOWN,
    )

    try:
        # ----------------------------------------------------
        # FETCH STOCK DATA
        # ----------------------------------------------------

        data_map = await fetch_stock_pairs(
            STOCK_PAIRS
        )

        if not data_map:
            await msg.edit_text(
                "❌ Could not fetch stock data.\n\n"
                "Try during market hours "
                "(9:30AM–4PM EST, Mon–Fri).",
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        # ----------------------------------------------------
        # SCAN STOCKS
        # ----------------------------------------------------

        signals = await scan_pairs(
            data_map,
            balance,
        )

        signals = filter_by_confidence(
            signals
        )

        if not signals:
            await msg.edit_text(
                "⏸ *No Stock Signals Right Now*\n\n"
                "Try again in 30 minutes.",
                parse_mode=ParseMode.MARKDOWN,
            )
            return

        top = signals[:3]

        await msg.delete()

        await context.bot.send_message(
            chat_id=chat_id,
            text=(
                "📈 *TrendGuard AI — Stocks Scan*\n"
                f"Scanned *{len(data_map)}* stocks — "
                f"*{len(signals)}* ≥"
                f"{MIN_CONFIDENCE_TO_SHOW}% — "
                f"top {len(top)} shown\n"
                f"💰 Balance: `${balance:,.2f}` · "
                "Risk: `1%`"
            ),
            parse_mode=ParseMode.MARKDOWN,
        )

        for i, sig in enumerate(top, 1):
            await context.bot.send_message(
                chat_id=chat_id,
                text=format_signal(
                    sig,
                    i,
                    len(top),
                ),
                parse_mode=ParseMode.MARKDOWN,
            )

    except Exception as e:

        logger.error(
            "stocks_command error: %s",
            e,
            exc_info=True,
        )

        try:
            await msg.edit_text(
                f"❌ Error: `{e}`",
                parse_mode=ParseMode.MARKDOWN,
            )
        except Exception:
            pass


# ============================================================
# /APPROVE
# ============================================================

async def approve_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    """
    Owner-only approval command.

    Usage:

        /approve 7527822989
        /approve list
        /approve
    """

    chat_id = update.effective_chat.id

    # --------------------------------------------------------
    # OWNER CHECK
    # --------------------------------------------------------

    if str(chat_id) != str(OWNER_CHAT_ID):

        await update.message.reply_text(
            "🔒 Only the bot owner can use this."
        )

        logger.warning(
            "Unauthorized /approve attempt from chat_id=%s",
            chat_id,
        )

        return

    args = context.args

    # --------------------------------------------------------
    # /APPROVE LIST
    # --------------------------------------------------------

    if args and args[0].lower() == "list":

        pending = list_pending()
        approved = list_approved_users()

        if pending:
            p_text = "\n".join(
                f"• `{p['id']}` — {p['name']}"
                for p in pending
            )
        else:
            p_text = "_none_"

        if approved:
            a_text = "\n".join(
                f"• `{c}`"
                for c in approved
            )
        else:
            a_text = "_none_"

        await update.message.reply_text(
            f"📋 *Pending ({len(pending)}):*\n"
            f"{p_text}\n\n"
            f"✅ *Approved ({len(approved)}):*\n"
            f"{a_text}",
            parse_mode=ParseMode.MARKDOWN,
        )

        return

    # --------------------------------------------------------
    # /APPROVE CHAT_ID
    # --------------------------------------------------------

    if args:

        target_id = args[0].strip()

        try:
            target_id_int = int(target_id)

        except ValueError:

            await update.message.reply_text(
                "❌ Chat ID must be a number."
            )

            return

        # ----------------------------------------------------
        # APPROVE USER
        # ----------------------------------------------------

        try:
            approve_user(target_id_int)

        except Exception as e:

            logger.error(
                "approve_user failed for %s: %s",
                target_id_int,
                e,
                exc_info=True,
            )

            await update.message.reply_text(
                f"❌ Could not approve `{target_id}`.\n\n"
                f"Error: `{e}`",
                parse_mode=ParseMode.MARKDOWN,
            )

            return

        # ----------------------------------------------------
        # REMOVE FROM PENDING
        # ----------------------------------------------------

        try:
            remove_pending(target_id_int)

        except Exception as e:

            logger.warning(
                "Could not remove pending user %s: %s",
                target_id_int,
                e,
            )

        # ----------------------------------------------------
        # CONFIRM TO OWNER
        # ----------------------------------------------------

        await update.message.reply_text(
            f"✅ Approved `{target_id}` — "
            "they can now use the bot.",
            parse_mode=ParseMode.MARKDOWN,
        )

        # ----------------------------------------------------
        # NOTIFY APPROVED USER
        # ----------------------------------------------------

        try:

            await context.bot.send_message(
                chat_id=target_id_int,
                text=(
                    "🎉 *Access Approved!*\n\n"
                    "Welcome to *TrendGuard AI* 🚀\n\n"
                    "Type /start to begin."
                ),
                parse_mode=ParseMode.MARKDOWN,
            )

        except Exception as e:

            logger.warning(
                "Could not notify approved user %s: %s",
                target_id_int,
                e,
            )

        return

    # --------------------------------------------------------
    # /APPROVE
    # SHOW NEXT PENDING REQUEST
    # --------------------------------------------------------

    pending = next_pending()

    if not pending:

        approved = list_approved_users()

        if approved:
            a_text = "\n".join(
                f"• `{c}`"
                for c in approved
            )
        else:
            a_text = "_none yet_"

        await update.message.reply_text(
            "✅ *No pending requests.*\n\n"
            f"*Approved users:*\n{a_text}",
            parse_mode=ParseMode.MARKDOWN,
        )

        return

    total = len(list_pending())

    await update.message.reply_text(
        f"🔔 *Pending Request* "
        f"({total} waiting)\n\n"
        f"👤 Name: {pending['name']}\n"
        f"🆔 Chat ID: `{pending['id']}`\n"
        f"📛 Username: @{pending['username']}\n\n"
        "To approve, send:\n"
        f"`/approve {pending['id']}`",
        parse_mode=ParseMode.MARKDOWN,
    )


# ============================================================
# /DEBUG
# ============================================================

async def debug_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    chat_id = update.effective_chat.id

    # --------------------------------------------------------
    # OWNER ONLY
    # --------------------------------------------------------

    if str(chat_id) != str(OWNER_CHAT_ID):
        return

    DEBUG_PAIR = "XAU/USD"

    await update.message.reply_text(
        f"🔍 *Debug scan starting on {DEBUG_PAIR}...*",
        parse_mode=ParseMode.MARKDOWN,
    )

    try:

        # ----------------------------------------------------
        # FETCH DATA
        # ----------------------------------------------------

        data_map = await fetch_multiple_pairs(
            [DEBUG_PAIR]
        )

        if not data_map:

            await update.message.reply_text(
                f"❌ No data returned for {DEBUG_PAIR}",
                parse_mode=ParseMode.MARKDOWN,
            )

            return

        # ----------------------------------------------------
        # TIMEFRAME DATA
        # ----------------------------------------------------

        tfs = data_map.get(
            DEBUG_PAIR,
            {},
        )

        tf_lines = []

        for tf, df in tfs.items():

            row = df.iloc[-1]

            tf_lines.append(
                f"  *{tf}*: {len(df)} rows | "
                f"close: `{row.get('close', 'MISSING')}`"
            )

        await update.message.reply_text(
            "✅ *Data fetched:*\n"
            + "\n".join(tf_lines),
            parse_mode=ParseMode.MARKDOWN,
        )

        # ----------------------------------------------------
        # 1H DATA
        # ----------------------------------------------------

        df_1h = tfs.get("1h")

        if df_1h is None:

            await update.message.reply_text(
                "❌ No 1h data found",
                parse_mode=ParseMode.MARKDOWN,
            )

            return

        # ----------------------------------------------------
        # INDICATORS
        # ----------------------------------------------------

        df_ind = compute_indicators(
            df_1h.copy()
        )

        row = df_ind.iloc[-1]

        await update.message.reply_text(
            f"🔬 *Indicators (1H):*\n\n"
            f"RSI: `{float(row.get('rsi', 0)):.2f}`\n"
            f"MACD: `{float(row.get('macd', 0)):.6f}`\n"
            f"MACD Signal: "
            f"`{float(row.get('macd_signal', 0)):.6f}`\n"
            f"Stoch K: "
            f"`{float(row.get('stoch_k', 0)):.2f}`\n"
            f"Stoch D: "
            f"`{float(row.get('stoch_d', 0)):.2f}`\n"
            f"BB %B: "
            f"`{float(row.get('bb_pct', 0)):.4f}`\n"
            f"ADX: "
            f"`{float(row.get('adx', 0)):.2f}`\n"
            f"CCI: "
            f"`{float(row.get('cci', 0)):.2f}`\n"
            f"Williams R: "
            f"`{float(row.get('williams_r', 0)):.2f}`\n",
            parse_mode=ParseMode.MARKDOWN,
        )

        # ----------------------------------------------------
        # INDICATOR VOTES
        # ----------------------------------------------------

        buy_v, sell_v, signals = score_indicators(
            row,
            "BUY",
        )

        sig_lines = "\n".join(
            f"  {k}: {v}"
            for k, v in signals.items()
        )

        await update.message.reply_text(
            f"🗳 *Votes:* "
            f"BUY={buy_v} SELL={sell_v}\n\n"
            f"{sig_lines}",
            parse_mode=ParseMode.MARKDOWN,
        )

        # ----------------------------------------------------
        # FULL ANALYSIS
        # ----------------------------------------------------

        balance = (
            get_balance(chat_id)
            or 1000.0
        )

        sig = await analyze_pair(
            DEBUG_PAIR,
            tfs,
            balance,
        )

        if sig is None:

            await update.message.reply_text(
                "❌ analyze_pair returned None",
                parse_mode=ParseMode.MARKDOWN,
            )

            return

        # ----------------------------------------------------
        # NO TRADE REASONS
        # ----------------------------------------------------

        if sig.no_trade_reasons:

            reasons = "\n".join(
                f"• {r}"
                for r in sig.no_trade_reasons
            )

        else:
            reasons = "_none_"

        # ----------------------------------------------------
        # WARNINGS
        # ----------------------------------------------------

        if sig.warnings:

            warns = "\n".join(
                f"• {w}"
                for w in sig.warnings
            )

        else:
            warns = "_none_"

        await update.message.reply_text(
            f"📋 *Signal Result:*\n\n"
            f"Direction: `{sig.direction}`\n"
            f"Confidence: `{sig.confidence}%`\n"
            f"Confluence: `{sig.confluence}/8`\n"
            f"No Trade: `{sig.no_trade}`\n\n"
            f"*Blocked by:*\n"
            f"{reasons}\n\n"
            f"*Warnings:*\n"
            f"{warns}",
            parse_mode=ParseMode.MARKDOWN,
        )

    except Exception as e:

        logger.error(
            "debug_command error: %s",
            e,
            exc_info=True,
        )

        await update.message.reply_text(
            f"❌ Debug error: `{e}`",
            parse_mode=ParseMode.MARKDOWN,
        )


# ============================================================
# /SETBALANCE
# ============================================================

async def setbalance_start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await require_authorized(update):
        return ConversationHandler.END

    chat_id = update.effective_chat.id

    current = get_balance(chat_id)

    if current:
        cur_txt = (
            f"\n_Current: ${current:,.2f}_"
        )
    else:
        cur_txt = ""

    await update.message.reply_text(
        "💰 *Set Your Trading Balance (USD)*"
        f"{cur_txt}\n\n"
        "Type your balance e.g. `500` or `1000`\n"
        "_/cancel to keep current_",
        parse_mode=ParseMode.MARKDOWN,
    )

    return ASK_BAL


# ============================================================
# SETBALANCE RECEIVE
# ============================================================

async def setbalance_receive(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    chat_id = update.effective_chat.id

    text = (
        update.message.text
        .strip()
        .replace(",", "")
        .replace("$", "")
    )

    try:
        balance = float(text)

    except ValueError:

        await update.message.reply_text(
            "❌ Enter a number e.g. `500`\n\n"
            "Try again:",
            parse_mode=ParseMode.MARKDOWN,
        )

        return ASK_BAL

    if balance < 1:

        await update.message.reply_text(
            "❌ Minimum $1.\n\n"
            "Try again:",
            parse_mode=ParseMode.MARKDOWN,
        )

        return ASK_BAL

    set_balance(
        chat_id,
        balance,
    )

    risk = balance * 0.01

    await update.message.reply_text(
        f"✅ *Balance saved: ${balance:,.2f}*\n\n"
        f"Risk per trade: `${risk:,.2f}` (1%)\n\n"
        "Use /signal or /crypto for live signals!",
        parse_mode=ParseMode.MARKDOWN,
    )

    return ConversationHandler.END


# ============================================================
# SETBALANCE CANCEL
# ============================================================

async def setbalance_cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    await update.message.reply_text(
        "↩️ Cancelled."
    )

    return ConversationHandler.END


# ============================================================
# SETBALANCE HANDLER
# ============================================================

def build_setbalance_handler():

    return ConversationHandler(
        entry_points=[
            CommandHandler(
                "setbalance",
                setbalance_start,
            )
        ],

        states={
            ASK_BAL: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    setbalance_receive,
                )
            ]
        },

        fallbacks=[
            CommandHandler(
                "cancel",
                setbalance_cancel,
            )
        ],
    )


# ============================================================
# /HELP
# ============================================================

async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await require_authorized(update):
        return

    await update.message.reply_text(
        "📖 *TrendGuard AI — Help*\n\n"

        "*Commands:*\n"
        "• /signal — scan all pairs (weekdays)\n"
        "• /crypto — crypto only (24/7)\n"
        "• /stocks — US stocks scan (weekdays)\n"
        "• /setbalance — set your balance\n"
        "• /status — current session + news\n\n"

        "*Signal includes:*\n"
        "✅ Direction + Confidence %\n"
        "✅ Signal Health + Data Quality\n"
        "✅ 8 indicators across 4 timeframes\n"
        "✅ TP1, TP2, TP3 + Partial TP + Invalidation\n"
        "✅ 7 Agent Analysis\n"
        "✅ News filter + Daily trend gate\n"
        f"✅ Normal signals require confidence ≥ "
        f"{MIN_CONFIDENCE_TO_SHOW}%\n\n"

        "*Pairs:*\n"
        "EUR/USD · GBP/USD · USD/JPY\n"
        "XAU/USD (Gold) · XAG/USD (Silver)\n"
        "BTC · ETH · SOL",

        parse_mode=ParseMode.MARKDOWN,
    )


# ============================================================
# /STATUS
# ============================================================

async def status_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await require_authorized(update):
        return

    chat_id = update.effective_chat.id

    balance = get_balance(chat_id)

    session_name, is_active = get_current_session()

    if balance:
        bal_text = f"${balance:,.2f}"
    else:
        bal_text = "Not set"

    try:
        upcoming = await get_upcoming_events(
            hours=24
        )

    except Exception as e:

        logger.warning(
            "Could not fetch upcoming events: %s",
            e,
        )

        upcoming = []

    await update.message.reply_text(
        format_status(
            session_name,
            is_active,
            minutes_to_next_scan(),
            bal_text,
            upcoming,
        ),
        parse_mode=ParseMode.MARKDOWN,
    )