import logging
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
)

from config.settings import TELEGRAM_BOT_TOKEN, DATABASE_PATH
from src.database.manager import DatabaseManager
from src.services.price_fetcher import PriceFetcher
from src.services.analytics import AnalyticsService
from src.services.scheduler import SchedulerService
from src.handlers.commands import (
    start_command, help_command, price_command, price_all_command,
    compare_command, convert_command, average_command, trend_command,
    highlow_command, history_command, volatility_command,
    subscribe_command, unsubscribe_command, alert_command, alerts_command,
    alert_remove_command, settings_command, country_command, currency_command,
    karat_command, unit_command, countries_command,
    portfolio_command, addgold_command, removegold_command, pnl_command,
    about_command,
)
from src.handlers.callbacks import callback_handler
from src.utils.constants import BOT_COMMANDS

logger = logging.getLogger(__name__)


async def post_init(app: Application):
    db: DatabaseManager = app.bot_data["db"]
    await db.initialize()
    await app.bot.set_my_commands(BOT_COMMANDS)

    scheduler = app.bot_data["scheduler"]
    scheduler.setup()

    logger.info("Bot initialized successfully")


async def post_shutdown(app: Application):
    logger.info("Bot shutting down")


def create_bot() -> Application:
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN not set. "
            "Get one from @BotFather on Telegram and add to .env"
        )

    db = DatabaseManager(DATABASE_PATH)
    fetcher = PriceFetcher()
    analytics = AnalyticsService(db)

    app = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    app.bot_data["db"] = db
    app.bot_data["fetcher"] = fetcher
    app.bot_data["analytics"] = analytics
    app.bot_data["scheduler"] = SchedulerService(app, db, fetcher, analytics)

    handlers = [
        CommandHandler("start", start_command),
        CommandHandler("help", help_command),
        CommandHandler("price", price_command),
        CommandHandler("price_all", price_all_command),
        CommandHandler("compare", compare_command),
        CommandHandler("convert", convert_command),
        CommandHandler("average", average_command),
        CommandHandler("trend", trend_command),
        CommandHandler("highlow", highlow_command),
        CommandHandler("history", history_command),
        CommandHandler("volatility", volatility_command),
        CommandHandler("subscribe", subscribe_command),
        CommandHandler("unsubscribe", unsubscribe_command),
        CommandHandler("alert", alert_command),
        CommandHandler("alerts", alerts_command),
        CommandHandler("alert_remove", alert_remove_command),
        CommandHandler("settings", settings_command),
        CommandHandler("country", country_command),
        CommandHandler("currency", currency_command),
        CommandHandler("karat", karat_command),
        CommandHandler("unit", unit_command),
        CommandHandler("countries", countries_command),
        CommandHandler("portfolio", portfolio_command),
        CommandHandler("addgold", addgold_command),
        CommandHandler("removegold", removegold_command),
        CommandHandler("pnl", pnl_command),
        CommandHandler("about", about_command),
        CallbackQueryHandler(callback_handler),
    ]
    for handler in handlers:
        app.add_handler(handler)

    return app
