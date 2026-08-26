import logging

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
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

    # --------------------------------------------------------
    # DATABASE INITIALIZATION
    # --------------------------------------------------------

    try:
        await init_db()
        logger.info("Database initialized successfully")

    except Exception:
        logger.exception("Database initialization failed")
        raise

    # --------------------------------------------------------
    # SCHEDULER INITIALIZATION
    # --------------------------------------------------------

    try:
        await start_scheduler(app)
        logger.info("Scheduler started successfully")

    except Exception:
        logger.exception("Scheduler startup failed")
        raise


# ============================================================
# APPLICATION BUILDER
# ============================================================

def build_application() -> Application:
    """
    Build and configure the TrendGuard AI Telegram application.
    """

    # --------------------------------------------------------
    # BOT TOKEN VALIDATION
    # --------------------------------------------------------

    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing. "
            "Check your environment variables or config.py."
        )

    # --------------------------------------------------------
    # APPLICATION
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

    # ========================================================
    # SET BALANCE CONVERSATION HANDLER
    # ========================================================

    app.add_handler(
        build_setbalance_handler()
    )

    # ========================================================
    # APPLICATION READY
    # ========================================================

    logger.info("Telegram application configured successfully")

    return app


# ============================================================
# MAIN
# ============================================================

def main():
    """
    Start the TrendGuard AI Telegram bot.
    """

    logger.info("Starting TrendGuard AI...")

    # --------------------------------------------------------
    # BUILD APPLICATION
    # --------------------------------------------------------

    app = build_application()

    logger.info("Telegram application built successfully")

    # --------------------------------------------------------
    # START BOT
    #
    # post_init() will automatically run during startup.
    #
    # post_init():
    #     1. Initializes database
    #     2. Starts scheduler
    # --------------------------------------------------------

    logger.info("Starting Telegram polling...")

    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
    )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()