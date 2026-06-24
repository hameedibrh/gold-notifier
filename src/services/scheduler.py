import logging
from datetime import datetime
from telegram.ext import Application

from config.settings import NOTIFICATION_INTERVAL, PRICE_FETCH_INTERVAL, TROY_OUNCE_GRAMS
from src.database.manager import DatabaseManager
from src.services.price_fetcher import PriceFetcher, PriceFetchError
from src.services.analytics import AnalyticsService
from src.utils.formatters import format_subscription_message, format_alert_message
from src.utils.constants import KARATS

logger = logging.getLogger(__name__)


class SchedulerService:
    def __init__(self, app: Application, db: DatabaseManager,
                 fetcher: PriceFetcher, analytics: AnalyticsService):
        self.app = app
        self.db = db
        self.fetcher = fetcher
        self.analytics = analytics

    def setup(self):
        job_queue = self.app.job_queue
        job_queue.run_repeating(
            self._fetch_and_store_prices,
            interval=PRICE_FETCH_INTERVAL,
            first=10,
            name="fetch_prices",
        )
        job_queue.run_repeating(
            self._send_notifications,
            interval=NOTIFICATION_INTERVAL,
            first=60,
            name="send_notifications",
        )
        job_queue.run_repeating(
            self._check_alerts,
            interval=300,
            first=120,
            name="check_alerts",
        )
        logger.info(
            "Scheduler started: fetch every %ds, notify every %ds",
            PRICE_FETCH_INTERVAL, NOTIFICATION_INTERVAL,
        )

    async def _fetch_and_store_prices(self, context):
        logger.info("Fetching gold prices...")
        try:
            gold = await self.fetcher.fetch_gold_usd()
            rates = await self.fetcher.fetch_exchange_rates()
            rates["USD"] = 1.0

            stored_currencies = set()
            subscribers = await self.db.get_subscribed_users()
            currencies_needed = {u["currency"] for u in subscribers}
            currencies_needed.add("USD")

            for currency in currencies_needed:
                rate = rates.get(currency, 1.0)
                prices = self.fetcher.get_prices_dict(gold, rate)
                await self.db.save_price(currency, prices, gold.get("change_pct", 0))
                stored_currencies.add(currency)

            logger.info("Stored prices for %d currencies", len(stored_currencies))
        except PriceFetchError as e:
            logger.error("Failed to fetch prices: %s", e)
        except Exception:
            logger.exception("Unexpected error in price fetch")

    async def _send_notifications(self, context):
        subscribers = await self.db.get_subscribed_users()
        if not subscribers:
            return

        logger.info("Sending notifications to %d subscribers", len(subscribers))
        sent = 0

        for user in subscribers:
            try:
                price_data = await self.fetcher.get_price(
                    user["currency"], user["karat"]
                )
                avg_data = await self.analytics.get_year_comparison(
                    user["currency"], user["karat"]
                )
                msg = format_subscription_message(price_data, user, avg_data)
                await context.bot.send_message(
                    chat_id=user["user_id"],
                    text=msg,
                    parse_mode="Markdown",
                )
                sent += 1
            except Exception:
                logger.exception("Failed to notify user %s", user["user_id"])

        logger.info("Sent %d/%d notifications", sent, len(subscribers))

    async def _check_alerts(self, context):
        alerts = await self.db.get_pending_alerts()
        if not alerts:
            return

        for alert in alerts:
            try:
                price = await self.fetcher.get_price(alert["currency"], alert["karat"])
                current_gram = price["price_gram"]
                target = alert["target_price"]
                unit = alert.get("unit", "gram")

                from src.utils.constants import WEIGHT_UNITS
                unit_info = WEIGHT_UNITS.get(unit, WEIGHT_UNITS["gram"])
                current_in_unit = current_gram * unit_info["to_grams"]

                triggered = False
                if alert["direction"] == "above" and current_in_unit >= target:
                    triggered = True
                elif alert["direction"] == "below" and current_in_unit <= target:
                    triggered = True

                if triggered:
                    msg = format_alert_message(alert, current_in_unit)
                    await context.bot.send_message(
                        chat_id=alert["user_id"],
                        text=msg,
                        parse_mode="Markdown",
                    )
                    await self.db.mark_alert_triggered(alert["id"])
                    logger.info("Alert %d triggered for user %s", alert["id"], alert["user_id"])

            except Exception:
                logger.exception("Error checking alert %s", alert["id"])
