import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from src.database.manager import DatabaseManager
from src.services.price_fetcher import PriceFetcher, PriceFetchError
from src.services.analytics import AnalyticsService
from src.utils.constants import COUNTRIES, KARATS, WEIGHT_UNITS
from src.utils.formatters import (
    format_all_karats_message, format_compare_message,
    format_average_message, format_trend_message,
)

logger = logging.getLogger(__name__)


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data
    if not data or ":" not in data:
        return

    action, value = data.split(":", 1)
    db: DatabaseManager = context.bot_data["db"]
    fetcher: PriceFetcher = context.bot_data["fetcher"]
    analytics: AnalyticsService = context.bot_data["analytics"]
    user_id = query.from_user.id

    user_data = await db.get_user(user_id)
    if not user_data:
        user_data = await db.upsert_user(
            user_id, query.from_user.username or "",
            query.from_user.first_name or "",
        )

    if action == "country":
        if value not in COUNTRIES:
            await query.edit_message_text("❌ Invalid country.")
            return
        country = COUNTRIES[value]
        await db.update_user(user_id, country=value, currency=country["currency"],
                             weight_unit=country["unit"])
        await query.edit_message_text(
            f"✅ Country set to {country['flag']} *{country['name']}*\n"
            f"Currency: {country['currency']}\n"
            f"Default unit: {WEIGHT_UNITS[country['unit']]['label']}\n\n"
            f"Use /settings to see all preferences.",
            parse_mode="Markdown",
        )

    elif action == "currency":
        await db.update_user(user_id, currency=value)
        await query.edit_message_text(
            f"✅ Currency set to *{value}*",
            parse_mode="Markdown",
        )

    elif action == "karat":
        if value not in KARATS:
            await query.edit_message_text("❌ Invalid karat.")
            return
        await db.update_user(user_id, karat=value)
        await query.edit_message_text(
            f"✅ Default karat set to *{KARATS[value]['label']}*",
            parse_mode="Markdown",
        )

    elif action == "unit":
        if value not in WEIGHT_UNITS:
            await query.edit_message_text("❌ Invalid unit.")
            return
        await db.update_user(user_id, weight_unit=value)
        await query.edit_message_text(
            f"✅ Weight unit set to *{WEIGHT_UNITS[value]['label']}*",
            parse_mode="Markdown",
        )

    elif action == "sub":
        subscribed = 1 if value == "on" else 0
        await db.update_user(user_id, subscribed=subscribed)
        if subscribed:
            await query.edit_message_text(
                "\U0001f514 *Subscribed to hourly updates!*\n"
                "Use /unsubscribe to stop.",
                parse_mode="Markdown",
            )
        else:
            await query.edit_message_text(
                "\U0001f515 *Unsubscribed from updates.*",
                parse_mode="Markdown",
            )

    elif action == "menu":
        if value == "country":
            rows = []
            items = list(COUNTRIES.items())
            for i in range(0, len(items), 3):
                row = [
                    InlineKeyboardButton(
                        f"{info['flag']} {code}",
                        callback_data=f"country:{code}",
                    )
                    for code, info in items[i:i + 3]
                ]
                rows.append(row)
            await query.edit_message_text(
                "\U0001f30d *Select your country:*",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(rows),
            )

        elif value == "karat":
            rows = [
                [InlineKeyboardButton(info["label"], callback_data=f"karat:{k}")]
                for k, info in KARATS.items()
            ]
            await query.edit_message_text(
                "\U0001f4b0 *Select default karat:*",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(rows),
            )

        elif value == "unit":
            rows = [
                [InlineKeyboardButton(
                    f"{info['label']} ({info['symbol']})",
                    callback_data=f"unit:{key}",
                )]
                for key, info in WEIGHT_UNITS.items()
            ]
            await query.edit_message_text(
                "⚖️ *Select weight unit:*",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(rows),
            )

        elif value == "currency":
            currencies = sorted({info["currency"] for info in COUNTRIES.values()})
            rows = []
            for i in range(0, len(currencies), 4):
                row = [
                    InlineKeyboardButton(c, callback_data=f"currency:{c}")
                    for c in currencies[i:i + 4]
                ]
                rows.append(row)
            await query.edit_message_text(
                "\U0001f4b1 *Select your currency:*",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(rows),
            )

    elif action == "cmd":
        user_data = await db.get_user(user_id)
        try:
            if value == "price_all":
                prices = await fetcher.get_all_karats(user_data["currency"])
                msg = format_all_karats_message(prices, user_data)
                await query.edit_message_text(msg, parse_mode="Markdown")

            elif value == "compare":
                default_codes = ["US", "GB", "EU", "IN", "AE", "SA", "CN", "JP"]
                currencies = [COUNTRIES[c]["currency"] for c in default_codes]
                prices = await fetcher.get_multi_currency_price(currencies, user_data["karat"])
                msg = format_compare_message(prices, user_data["karat"])
                await query.edit_message_text(msg, parse_mode="Markdown")

            elif value == "average":
                data = await analytics.get_year_comparison(user_data["currency"], user_data["karat"])
                if data:
                    msg = format_average_message(data, user_data["currency"], user_data["karat"])
                    await query.edit_message_text(msg, parse_mode="Markdown")
                else:
                    await query.edit_message_text(
                        "\U0001f4ca Not enough historical data yet."
                    )

            elif value == "trend":
                data = await analytics.get_trend(user_data["currency"], user_data["karat"])
                if data:
                    msg = format_trend_message(data, user_data["currency"], user_data["karat"])
                    await query.edit_message_text(msg, parse_mode="Markdown")
                else:
                    await query.edit_message_text(
                        "\U0001f4c8 Not enough data for trend analysis yet."
                    )

        except PriceFetchError as e:
            await query.edit_message_text(f"❌ Error: {e}")
