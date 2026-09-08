import logging

from telegram.ext import Application, CommandHandler, CallbackQueryHandler

from config import TELEGRAM_BOT_TOKEN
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
    automation_command,
    execution_approval_callback,
)
from scheduler import start_scheduler
from db import init_db


# ============================================================================
# LOGGING
# ============================================================================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)


# ============================================================================
# POST INIT
# ============================================================================

async def post_init(app: Application):
    """
    Initialize the database and start the TrendGuard scheduler.
    """

    await init_db()

    await start_scheduler(app)

    logger.info("TrendGuard AI bot started")


# ============================================================================
# MAIN
# ============================================================================

def main():

    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError(
            "Telegram bot token is not configured. "
            "Set BOT_TOKEN or TELEGRAM_BOT_TOKEN in .env."
        )

    app = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    # ------------------------------------------------------------------------
    # COMMAND HANDLERS
    # ------------------------------------------------------------------------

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

    app.add_handler(
        CommandHandler(
            "approve",
            approve_command,
        )
    )

    app.add_handler(
        CommandHandler(
            "debug",
            debug_command,
        )
    )

    app.add_handler(
        CommandHandler(
            "automation",
            automation_command,
        )
    )

    app.add_handler(
        build_setbalance_handler()
    )

    # ------------------------------------------------------------------------
    # CALLBACK QUERY HANDLERS (inline buttons)
    # ------------------------------------------------------------------------

    app.add_handler(
        CallbackQueryHandler(
            execution_approval_callback,
            pattern=r"^exec_(approve|reject):",
        )
    )

    logger.info(
        "Starting TrendGuard AI..."
    )

    # ------------------------------------------------------------------------
    # POLLING
    # ------------------------------------------------------------------------

    app.run_polling(
        drop_pending_updates=True
    )


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    main()