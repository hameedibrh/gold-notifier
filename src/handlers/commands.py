import logging
import io
from datetime import datetime, date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from src.database.manager import DatabaseManager
from src.services.price_fetcher import PriceFetcher, PriceFetchError
from src.services.analytics import AnalyticsService
from src.utils.constants import COUNTRIES, KARATS, WEIGHT_UNITS, BOT_COMMANDS
from src.utils.formatters import (
    format_price_message, format_all_karats_message, format_compare_message,
    format_average_message, format_highlow_message, format_trend_message,
    format_volatility_message, format_portfolio_message, format_price,
)

logger = logging.getLogger(__name__)


def get_services(context: ContextTypes.DEFAULT_TYPE):
    return (
        context.bot_data["db"],
        context.bot_data["fetcher"],
        context.bot_data["analytics"],
    )


async def ensure_user(db: DatabaseManager, update: Update) -> dict:
    user = update.effective_user
    return await db.upsert_user(user.id, user.username or "", user.first_name or "")


# ── /start ──

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    user_data = await ensure_user(db, update)

    keyboard = [
        [InlineKeyboardButton("\U0001f30d Set Country", callback_data="menu:country")],
        [InlineKeyboardButton("\U0001f4b0 Set Karat", callback_data="menu:karat")],
        [InlineKeyboardButton("⚖️ Set Weight Unit", callback_data="menu:unit")],
        [InlineKeyboardButton("\U0001f514 Subscribe to Updates", callback_data="sub:on")],
    ]

    await update.message.reply_text(
        f"\U0001f3c6 *Welcome to Gold Notifier!*\n\n"
        f"Get real-time gold prices from 30+ countries, "
        f"track trends, set alerts, and manage your gold portfolio.\n\n"
        f"*Quick Setup:*\n"
        f"1️⃣ Set your country\n"
        f"2️⃣ Choose karat preference\n"
        f"3️⃣ Subscribe for hourly updates\n\n"
        f"Current: {COUNTRIES.get(user_data['country'], {}).get('flag', '')} "
        f"{user_data['currency']} | {KARATS[user_data['karat']]['label']}\n\n"
        f"Type /help to see all commands.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


# ── /help ──

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    sections = {
        "\U0001f4b0 Prices": [
            "/price — Current gold price",
            "/price\\_all — All karat prices",
            "/compare — Compare countries",
            "/convert — Weight/price converter",
        ],
        "\U0001f4ca Analytics": [
            "/average — Price vs year average",
            "/trend — Price trend analysis",
            "/highlow — Year high & low",
            "/history — Price chart",
            "/volatility — Volatility analysis",
        ],
        "\U0001f514 Notifications": [
            "/subscribe — Hourly updates",
            "/unsubscribe — Stop updates",
            "/alert — Set price alert",
            "/alerts — View alerts",
        ],
        "\U0001f4bc Portfolio": [
            "/portfolio — View holdings",
            "/addgold — Add gold",
            "/removegold — Remove gold",
            "/pnl — Profit/loss",
        ],
        "⚙️ Settings": [
            "/settings — View preferences",
            "/country — Set country",
            "/currency — Set currency",
            "/karat — Set karat",
            "/unit — Set weight unit",
        ],
    }

    lines = ["\U0001f4d6 *Gold Notifier — Commands*\n"]
    for section, cmds in sections.items():
        lines.append(f"\n*{section}*")
        lines.extend(cmds)

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


# ── /price ──

async def price_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, fetcher, _ = get_services(context)
    user_data = await ensure_user(db, update)

    try:
        price = await fetcher.get_price(user_data["currency"], user_data["karat"])
        msg = format_price_message(price, user_data)

        keyboard = [
            [
                InlineKeyboardButton("All Karats", callback_data="cmd:price_all"),
                InlineKeyboardButton("Compare", callback_data="cmd:compare"),
            ],
            [
                InlineKeyboardButton("vs Average", callback_data="cmd:average"),
                InlineKeyboardButton("Trend", callback_data="cmd:trend"),
            ],
        ]
        await update.message.reply_text(
            msg, parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )
    except PriceFetchError as e:
        await update.message.reply_text(f"❌ Error fetching price: {e}")


# ── /price_all ──

async def price_all_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, fetcher, _ = get_services(context)
    user_data = await ensure_user(db, update)

    try:
        prices = await fetcher.get_all_karats(user_data["currency"])
        msg = format_all_karats_message(prices, user_data)
        await update.message.reply_text(msg, parse_mode="Markdown")
    except PriceFetchError as e:
        await update.message.reply_text(f"❌ Error: {e}")


# ── /compare ──

async def compare_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, fetcher, _ = get_services(context)
    user_data = await ensure_user(db, update)

    args = context.args
    if args:
        codes = [a.upper() for a in args]
        currencies = []
        for c in codes:
            if c in COUNTRIES:
                currencies.append(COUNTRIES[c]["currency"])
            elif len(c) == 3:
                currencies.append(c)
    else:
        default_codes = ["US", "GB", "EU", "IN", "AE", "SA", "CN", "JP"]
        currencies = [COUNTRIES[c]["currency"] for c in default_codes]

    try:
        prices = await fetcher.get_multi_currency_price(currencies, user_data["karat"])
        msg = format_compare_message(prices, user_data["karat"])
        await update.message.reply_text(msg, parse_mode="Markdown")
    except PriceFetchError as e:
        await update.message.reply_text(f"❌ Error: {e}")


# ── /convert ──

async def convert_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, fetcher, _ = get_services(context)
    user_data = await ensure_user(db, update)
    args = context.args

    if not args or len(args) < 2:
        await update.message.reply_text(
            "⚖️ *Gold Converter*\n\n"
            "Usage: `/convert <amount> <from_unit> [to_unit]`\n\n"
            "Examples:\n"
            "  `/convert 10 gram ounce`\n"
            "  `/convert 1 tola gram`\n"
            "  `/convert 100 gram` (shows value)\n\n"
            f"Units: {', '.join(WEIGHT_UNITS.keys())}",
            parse_mode="Markdown",
        )
        return

    try:
        amount = float(args[0])
        from_unit = args[1].lower()
        to_unit = args[2].lower() if len(args) > 2 else None

        if from_unit not in WEIGHT_UNITS:
            await update.message.reply_text(f"❌ Unknown unit: {from_unit}")
            return

        from_grams = amount * WEIGHT_UNITS[from_unit]["to_grams"]

        if to_unit:
            if to_unit not in WEIGHT_UNITS:
                await update.message.reply_text(f"❌ Unknown unit: {to_unit}")
                return
            result = from_grams / WEIGHT_UNITS[to_unit]["to_grams"]
            await update.message.reply_text(
                f"⚖️ *Conversion*\n\n"
                f"{amount:.2f} {WEIGHT_UNITS[from_unit]['label']} = "
                f"{result:.4f} {WEIGHT_UNITS[to_unit]['label']}",
                parse_mode="Markdown",
            )
        else:
            price = await fetcher.get_price(user_data["currency"], user_data["karat"])
            value = price["price_gram"] * from_grams
            await update.message.reply_text(
                f"\U0001f4b0 *Gold Value*\n\n"
                f"{amount:.2f} {WEIGHT_UNITS[from_unit]['label']} of "
                f"{KARATS[user_data['karat']]['label']}\n"
                f"= {format_price(value, user_data['currency'])}",
                parse_mode="Markdown",
            )
    except ValueError:
        await update.message.reply_text("❌ Invalid amount. Use a number.")
    except PriceFetchError as e:
        await update.message.reply_text(f"❌ Error: {e}")


# ── /average ──

async def average_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, analytics = get_services(context)
    user_data = await ensure_user(db, update)

    data = await analytics.get_year_comparison(user_data["currency"], user_data["karat"])
    if not data:
        await update.message.reply_text(
            "\U0001f4ca Not enough historical data yet. "
            "The bot needs to collect price data over time.\n"
            "Check back in a few days!"
        )
        return

    msg = format_average_message(data, user_data["currency"], user_data["karat"])
    await update.message.reply_text(msg, parse_mode="Markdown")


# ── /trend ──

async def trend_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, analytics = get_services(context)
    user_data = await ensure_user(db, update)

    data = await analytics.get_trend(user_data["currency"], user_data["karat"])
    if not data:
        await update.message.reply_text(
            "\U0001f4c8 Not enough data for trend analysis yet. Check back later!"
        )
        return

    msg = format_trend_message(data, user_data["currency"], user_data["karat"])
    await update.message.reply_text(msg, parse_mode="Markdown")


# ── /highlow ──

async def highlow_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, analytics = get_services(context)
    user_data = await ensure_user(db, update)

    data = await analytics.get_year_high_low(user_data["currency"], user_data["karat"])
    if not data:
        await update.message.reply_text(
            "\U0001f4ca Not enough data yet. Check back later!"
        )
        return

    msg = format_highlow_message(data, user_data["currency"], user_data["karat"])
    await update.message.reply_text(msg, parse_mode="Markdown")


# ── /history (chart) ──

async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, analytics = get_services(context)
    user_data = await ensure_user(db, update)

    days = 30
    if context.args:
        try:
            days = int(context.args[0])
            days = min(max(days, 1), 365)
        except ValueError:
            pass

    chart_data = await analytics.generate_chart_data(
        user_data["currency"], user_data["karat"], days
    )
    if not chart_data or len(chart_data) < 2:
        await update.message.reply_text(
            "\U0001f4c8 Not enough data for a chart. "
            "Need at least 2 data points. Check back later!"
        )
        return

    dates = []
    prices = []
    for ts, price in chart_data:
        if isinstance(ts, str):
            dt = datetime.fromisoformat(ts)
        else:
            dt = ts
        dates.append(dt)
        prices.append(price)

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(dates, prices, color="#FFD700", linewidth=2)
    ax.fill_between(dates, prices, alpha=0.15, color="#FFD700")
    ax.set_title(
        f"Gold Price ({KARATS[user_data['karat']]['label']}) — "
        f"{user_data['currency']} — Last {days} days",
        fontsize=14, fontweight="bold",
    )
    ax.set_ylabel(f"Price per gram ({user_data['currency']})")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.grid(True, alpha=0.3)
    fig.autofmt_xdate()
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)

    await update.message.reply_photo(
        photo=buf,
        caption=f"\U0001f4c8 Gold price chart — last {days} days",
    )


# ── /volatility ──

async def volatility_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, analytics = get_services(context)
    user_data = await ensure_user(db, update)

    days = 30
    if context.args:
        try:
            days = int(context.args[0])
            days = min(max(days, 7), 365)
        except ValueError:
            pass

    data = await analytics.get_volatility(user_data["currency"], user_data["karat"], days)
    if not data:
        await update.message.reply_text(
            "\U0001f4ca Not enough data for volatility analysis. Check back later!"
        )
        return

    msg = format_volatility_message(data, user_data["currency"], user_data["karat"])
    await update.message.reply_text(msg, parse_mode="Markdown")


# ── /subscribe & /unsubscribe ──

async def subscribe_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    user_data = await ensure_user(db, update)

    await db.update_user(user_data["user_id"], subscribed=1)
    await update.message.reply_text(
        "\U0001f514 *Subscribed to hourly gold price updates!*\n\n"
        f"You'll receive {KARATS[user_data['karat']]['label']} prices in "
        f"{user_data['currency']} every hour.\n\n"
        "Use /settings to change preferences.\n"
        "Use /unsubscribe to stop.",
        parse_mode="Markdown",
    )


async def unsubscribe_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    user_data = await ensure_user(db, update)

    await db.update_user(user_data["user_id"], subscribed=0)
    await update.message.reply_text(
        "\U0001f515 *Unsubscribed from price updates.*\n\n"
        "You can re-subscribe anytime with /subscribe.",
        parse_mode="Markdown",
    )


# ── /alert ──

async def alert_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    user_data = await ensure_user(db, update)
    args = context.args

    if not args or len(args) < 2:
        await update.message.reply_text(
            "\U0001f514 *Set Price Alert*\n\n"
            "Usage: `/alert <above|below> <price>`\n\n"
            "Examples:\n"
            f"  `/alert above 80` — notify when price goes above "
            f"{format_price(80, user_data['currency'])}/g\n"
            f"  `/alert below 75` — notify when price drops below "
            f"{format_price(75, user_data['currency'])}/g\n\n"
            f"Alerts use your settings: {user_data['currency']}, "
            f"{KARATS[user_data['karat']]['label']}",
            parse_mode="Markdown",
        )
        return

    direction = args[0].lower()
    if direction not in ("above", "below"):
        await update.message.reply_text("❌ Direction must be 'above' or 'below'.")
        return

    try:
        target = float(args[1])
    except ValueError:
        await update.message.reply_text("❌ Invalid price. Use a number.")
        return

    alert_id = await db.create_alert(
        user_data["user_id"], user_data["currency"],
        user_data["karat"], direction, target, user_data["weight_unit"],
    )
    emoji = "\U0001f4c8" if direction == "above" else "\U0001f4c9"
    await update.message.reply_text(
        f"{emoji} *Alert #{alert_id} created!*\n\n"
        f"Direction: {direction.upper()}\n"
        f"Target: {format_price(target, user_data['currency'])}/g\n"
        f"Karat: {KARATS[user_data['karat']]['label']}\n\n"
        "You'll be notified when the target is hit.",
        parse_mode="Markdown",
    )


# ── /alerts ──

async def alerts_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    user_data = await ensure_user(db, update)

    alerts = await db.get_user_alerts(user_data["user_id"])
    if not alerts:
        await update.message.reply_text(
            "\U0001f514 No active alerts. Use /alert to create one."
        )
        return

    lines = ["\U0001f514 *Your Active Alerts*\n"]
    for a in alerts:
        emoji = "\U0001f4c8" if a["direction"] == "above" else "\U0001f4c9"
        lines.append(
            f"{emoji} #{a['id']}: {a['direction'].upper()} "
            f"{format_price(a['target_price'], a['currency'])}/g "
            f"({KARATS[a['karat']]['label']})"
        )

    lines.append("\nTo remove: `/alert_remove <id>`")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


# ── /alert_remove ──

async def alert_remove_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    user_data = await ensure_user(db, update)

    if not context.args:
        await update.message.reply_text("Usage: `/alert_remove <id>`", parse_mode="Markdown")
        return

    try:
        alert_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("❌ Invalid alert ID.")
        return

    removed = await db.delete_alert(alert_id, user_data["user_id"])
    if removed:
        await update.message.reply_text(f"✅ Alert #{alert_id} removed.")
    else:
        await update.message.reply_text(f"❌ Alert #{alert_id} not found.")


# ── /settings ──

async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    user_data = await ensure_user(db, update)

    country = COUNTRIES.get(user_data["country"], {})
    flag = country.get("flag", "")
    name = country.get("name", user_data["country"])
    unit_info = WEIGHT_UNITS.get(user_data["weight_unit"], WEIGHT_UNITS["gram"])

    keyboard = [
        [InlineKeyboardButton("\U0001f30d Country", callback_data="menu:country"),
         InlineKeyboardButton("\U0001f4b0 Karat", callback_data="menu:karat")],
        [InlineKeyboardButton("⚖️ Weight Unit", callback_data="menu:unit"),
         InlineKeyboardButton("\U0001f4b1 Currency", callback_data="menu:currency")],
    ]

    sub_status = "✅ Active" if user_data["subscribed"] else "❌ Inactive"
    await update.message.reply_text(
        f"⚙️ *Your Settings*\n\n"
        f"{flag} Country: *{name}*\n"
        f"\U0001f4b1 Currency: *{user_data['currency']}*\n"
        f"\U0001f4b0 Default Karat: *{KARATS[user_data['karat']]['label']}*\n"
        f"⚖️ Weight Unit: *{unit_info['label']}*\n"
        f"\U0001f514 Hourly Updates: {sub_status}\n\n"
        "Tap a button to change:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


# ── /country ──

async def country_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    await ensure_user(db, update)

    rows = []
    items = list(COUNTRIES.items())
    for i in range(0, len(items), 3):
        row = []
        for code, info in items[i:i + 3]:
            row.append(InlineKeyboardButton(
                f"{info['flag']} {code}",
                callback_data=f"country:{code}",
            ))
        rows.append(row)

    await update.message.reply_text(
        "\U0001f30d *Select your country:*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(rows),
    )


# ── /currency ──

async def currency_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    await ensure_user(db, update)

    currencies = sorted({info["currency"] for info in COUNTRIES.values()})
    rows = []
    for i in range(0, len(currencies), 4):
        row = [
            InlineKeyboardButton(c, callback_data=f"currency:{c}")
            for c in currencies[i:i + 4]
        ]
        rows.append(row)

    await update.message.reply_text(
        "\U0001f4b1 *Select your currency:*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(rows),
    )


# ── /karat ──

async def karat_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    await ensure_user(db, update)

    rows = [
        [InlineKeyboardButton(info["label"], callback_data=f"karat:{k}")]
        for k, info in KARATS.items()
    ]
    await update.message.reply_text(
        "\U0001f4b0 *Select default karat:*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(rows),
    )


# ── /unit ──

async def unit_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    await ensure_user(db, update)

    rows = [
        [InlineKeyboardButton(
            f"{info['label']} ({info['symbol']})",
            callback_data=f"unit:{key}",
        )]
        for key, info in WEIGHT_UNITS.items()
    ]
    await update.message.reply_text(
        "⚖️ *Select weight unit:*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(rows),
    )


# ── /countries ──

async def countries_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lines = ["\U0001f30d *Supported Countries*\n"]
    for code, info in COUNTRIES.items():
        lines.append(f"{info['flag']} {info['name']} ({code}) — {info['currency']}")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


# ── /portfolio ──

async def portfolio_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, fetcher, _ = get_services(context)
    user_data = await ensure_user(db, update)

    holdings = await db.get_holdings(user_data["user_id"])
    try:
        current_prices = await fetcher.get_all_karats(user_data["currency"])
    except PriceFetchError:
        current_prices = {}

    msg = format_portfolio_message(holdings, current_prices, user_data["currency"])
    await update.message.reply_text(msg, parse_mode="Markdown")


# ── /addgold ──

async def addgold_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    user_data = await ensure_user(db, update)
    args = context.args

    if not args or len(args) < 3:
        await update.message.reply_text(
            "\U0001f4bc *Add Gold Holding*\n\n"
            "Usage: `/addgold <karat> <weight_grams> <price_per_gram> [date] [notes]`\n\n"
            "Examples:\n"
            "  `/addgold 24 10 78.50`\n"
            "  `/addgold 22 50 72.00 2024-01-15 Wedding gift`\n\n"
            "Date format: YYYY-MM-DD (defaults to today)",
            parse_mode="Markdown",
        )
        return

    karat = args[0]
    if karat not in KARATS:
        await update.message.reply_text(
            f"❌ Invalid karat. Choose: {', '.join(KARATS.keys())}"
        )
        return

    try:
        weight = float(args[1])
        price = float(args[2])
    except ValueError:
        await update.message.reply_text("❌ Invalid weight or price.")
        return

    purchase_date = date.today().isoformat()
    notes = ""
    if len(args) > 3:
        try:
            date.fromisoformat(args[3])
            purchase_date = args[3]
            notes = " ".join(args[4:]) if len(args) > 4 else ""
        except ValueError:
            notes = " ".join(args[3:])

    holding_id = await db.add_holding(
        user_data["user_id"], karat, weight, price,
        user_data["currency"], purchase_date, notes,
    )
    await update.message.reply_text(
        f"✅ *Holding #{holding_id} added!*\n\n"
        f"Karat: {KARATS[karat]['label']}\n"
        f"Weight: {weight:.2f}g\n"
        f"Price: {format_price(price, user_data['currency'])}/g\n"
        f"Date: {purchase_date}\n"
        f"{'Notes: ' + notes if notes else ''}\n\n"
        "View with /portfolio",
        parse_mode="Markdown",
    )


# ── /removegold ──

async def removegold_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    user_data = await ensure_user(db, update)

    if not context.args:
        await update.message.reply_text(
            "Usage: `/removegold <id>`\nSee IDs with /portfolio",
            parse_mode="Markdown",
        )
        return

    try:
        holding_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("❌ Invalid holding ID.")
        return

    removed = await db.remove_holding(holding_id, user_data["user_id"])
    if removed:
        await update.message.reply_text(f"✅ Holding #{holding_id} removed.")
    else:
        await update.message.reply_text(f"❌ Holding #{holding_id} not found.")


# ── /pnl ──

async def pnl_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, fetcher, _ = get_services(context)
    user_data = await ensure_user(db, update)

    holdings = await db.get_holdings(user_data["user_id"])
    if not holdings:
        await update.message.reply_text("No holdings. Use /addgold to add gold.")
        return

    try:
        prices = await fetcher.get_all_karats(user_data["currency"])
    except PriceFetchError as e:
        await update.message.reply_text(f"❌ Error: {e}")
        return

    total_invested = 0
    total_current = 0

    for h in holdings:
        invested = h["purchase_price_per_gram"] * h["weight_grams"]
        total_invested += invested
        current_gram = prices.get(h["karat"], {}).get("price_gram", 0)
        total_current += current_gram * h["weight_grams"]

    pnl = total_current - total_invested
    pnl_pct = (pnl / total_invested * 100) if total_invested else 0
    emoji = "\U0001f7e2" if pnl >= 0 else "\U0001f534"

    await update.message.reply_text(
        f"{emoji} *Portfolio P&L*\n\n"
        f"Holdings: {len(holdings)}\n"
        f"Total Invested: {format_price(total_invested, user_data['currency'])}\n"
        f"Current Value: {format_price(total_current, user_data['currency'])}\n\n"
        f"{emoji} *{'Profit' if pnl >= 0 else 'Loss'}: "
        f"{format_price(abs(pnl), user_data['currency'])} ({pnl_pct:+.1f}%)*",
        parse_mode="Markdown",
    )


# ── /about ──

async def about_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db, _, _ = get_services(context)
    total = await db.get_total_users()
    subs = await db.get_total_subscribers()

    await update.message.reply_text(
        f"\U0001f3c6 *Gold Notifier Bot*\n\n"
        f"Real-time gold prices from 30+ countries.\n"
        f"Track, analyze, and get notified.\n\n"
        f"\U0001f4ca Users: {total} | Subscribers: {subs}\n\n"
        f"\U0001f30d Open Source\n"
        f"github.com/your-username/gold-notifier\n\n"
        f"Data: GoldAPI.io + Open Exchange Rates",
        parse_mode="Markdown",
    )
