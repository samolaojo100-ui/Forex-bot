import logging

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
)

from config import BOT_TOKEN

from handlers import (
    start,
    signal_command,
    crypto_command,
    stocks_command,
    help_command,
    status_command,
    build_setbalance_handler,
    approve_command,
    debug_command,
)

from scheduler import start_scheduler
from db import init_db


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    format=(
        "%(asctime)s - "
        "%(name)s - "
        "%(levelname)s - "
        "%(message)s"
    ),
    level=logging.INFO,
)

logger = logging.getLogger(__name__)


# ============================================================
# POST-INITIALIZATION
# ============================================================

async def post_init(app: Application):
    """
    Initialize the database and scheduler after
    the Telegram application has been created.
    """

    try:
        await init_db()
        logger.info("✅ Database initialized")

    except Exception as exc:
        logger.error(
            "❌ Database initialization failed: %s",
            exc,
            exc_info=True,
        )
        raise

    try:
        await start_scheduler(app)
        logger.info("✅ Scheduler initialized")

    except Exception as exc:
        logger.error(
            "❌ Scheduler initialization failed: %s",
            exc,
            exc_info=True,
        )
        raise

    logger.info("✅ TrendGuard AI bot started")


# ============================================================
# TEMPORARY TELEGRAM UPDATE DEBUGGER
# ============================================================

async def debug_update(
    update: Update,
    context,
):
    """
    Temporary catch-all logger.

    This tells us whether Telegram updates are actually
    reaching the Python application.

    Remove this after Telegram /start is confirmed working.
    """

    try:
        logger.info(
            "📩 INCOMING TELEGRAM UPDATE: %s",
            update,
        )

    except Exception as exc:
        logger.error(
            "❌ Failed to log incoming update: %s",
            exc,
            exc_info=True,
        )


# ============================================================
# ERROR HANDLER
# ============================================================

async def error_handler(
    update: object,
    context,
):
    """
    Global Telegram error handler.
    """

    logger.error(
        "❌ Telegram application error: %s",
        context.error,
        exc_info=context.error,
    )


# ============================================================
# BOT
# ============================================================

def main():
    """
    Create and start the Telegram bot.
    """

    # --------------------------------------------------------
    # Validate token
    # --------------------------------------------------------

    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing. "
            "Set BOT_TOKEN in the environment/config "
            "before starting the bot."
        )

    # --------------------------------------------------------
    # Create application
    # --------------------------------------------------------

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    # ========================================================
    # COMMAND HANDLERS
    # ========================================================

    app.add_handler(
        CommandHandler(
            "start",
            start,
        )
    )

    app.add_handler(
        CommandHandler(
            "signal",
            signal_command,
        )
    )

    app.add_handler(
        CommandHandler(
            "crypto",
            crypto_command,
        )
    )

    app.add_handler(
        CommandHandler(
            "stocks",
            stocks_command,
        )
    )

    app.add_handler(
        CommandHandler(
            "help",
            help_command,
        )
    )

    app.add_handler(
        CommandHandler(
            "status",
            status_command,
        )
    )

    # --------------------------------------------------------
    # OWNER APPROVAL
    # --------------------------------------------------------

    app.add_handler(
        CommandHandler(
            "approve",
            approve_command,
        )
    )

    # --------------------------------------------------------
    # OWNER DEBUG
    # --------------------------------------------------------

    app.add_handler(
        CommandHandler(
            "debug",
            debug_command,
        )
    )

    # --------------------------------------------------------
    # BALANCE CONVERSATION
    # --------------------------------------------------------

    app.add_handler(
        build_setbalance_handler()
    )

    # ========================================================
    # TEMPORARY CATCH-ALL UPDATE LOGGER
    # ========================================================
    #
    # group=99 means this runs after the normal command
    # handlers. It is only here to diagnose Telegram delivery.
    #
    # IMPORTANT:
    # This does NOT respond to the user.
    # It only logs the incoming Telegram update.
    #
    # ========================================================

    app.add_handler(
        MessageHandler(
            filters.ALL,
            debug_update,
        ),
        group=99,
    )

    # ========================================================
    # GLOBAL ERROR HANDLER
    # ========================================================

    app.add_error_handler(
        error_handler
    )

    # ========================================================
    # START POLLING
    # ========================================================

    logger.info(
        "🚀 Starting TrendGuard AI..."
    )

    try:
        app.run_polling(
            drop_pending_updates=True
        )

    except KeyboardInterrupt:
        logger.info(
            "🛑 Bot stopped by user"
        )

    except Exception as exc:
        logger.error(
            "❌ Bot polling failed: %s",
            exc,
            exc_info=True,
        )
        raise

    finally:
        logger.info(
            "🛑 TrendGuard AI stopped"
        )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()