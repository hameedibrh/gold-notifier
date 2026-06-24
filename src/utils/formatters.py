from datetime import datetime, timezone
from src.utils.constants import (
    COUNTRIES, KARATS, WEIGHT_UNITS, CURRENCY_SYMBOLS,
)


def format_price(value: float, currency: str, compact: bool = False) -> str:
    symbol = CURRENCY_SYMBOLS.get(currency, currency)
    if currency in ("JPY", "KRW", "IDR"):
        formatted = f"{value:,.0f}"
    elif value >= 10000:
        formatted = f"{value:,.0f}" if compact else f"{value:,.2f}"
    else:
        formatted = f"{value:,.2f}"
    return f"{symbol}{formatted}"


def format_weight(unit: str) -> str:
    info = WEIGHT_UNITS.get(unit, WEIGHT_UNITS["gram"])
    return info["symbol"]


def change_emoji(pct: float) -> str:
    if pct > 1:
        return "\U0001f7e2⬆️"
    elif pct > 0:
        return "\U0001f7e2↗️"
    elif pct < -1:
        return "\U0001f534⬇️"
    elif pct < 0:
        return "\U0001f534↘️"
    return "⚪➡️"


def trend_emoji(direction: str) -> str:
    return {"up": "\U0001f4c8", "down": "\U0001f4c9", "stable": "➖"}.get(direction, "➖")


def format_price_message(price_data: dict, user: dict) -> str:
    currency = price_data["currency"]
    karat = price_data["karat"]
    country_code = user.get("country", "US")
    country = COUNTRIES.get(country_code, COUNTRIES["US"])
    unit = user.get("weight_unit", "gram")
    unit_info = WEIGHT_UNITS.get(unit, WEIGHT_UNITS["gram"])

    price_per_unit = price_data["price_gram"] * unit_info["to_grams"]
    change = price_data.get("change_pct", 0)
    emoji = change_emoji(change)

    ts = price_data.get("timestamp", datetime.now(timezone.utc))
    if isinstance(ts, str):
        ts = datetime.fromisoformat(ts)
    time_str = ts.strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        f"\U0001f3c6 *Gold Price Update*",
        f"\U0001f4c5 {time_str}",
        "",
        f"{country['flag']} *{country['name']}* ({currency})",
        f"━" * 20,
        f"\U0001f4b0 *{KARATS[karat]['label']}*",
        f"   Per {unit_info['label']}: {format_price(price_per_unit, currency)}",
        f"   Per Gram: {format_price(price_data['price_gram'], currency)}",
        f"   Per Ounce: {format_price(price_data['price_oz'], currency)}",
        "",
        f"{emoji} Change: {change:+.2f}%",
    ]
    return "\n".join(lines)


def format_all_karats_message(all_prices: dict, user: dict) -> str:
    meta = all_prices.get("meta", {})
    currency = meta.get("currency", "USD")
    country_code = user.get("country", "US")
    country = COUNTRIES.get(country_code, COUNTRIES["US"])
    unit = user.get("weight_unit", "gram")
    unit_info = WEIGHT_UNITS.get(unit, WEIGHT_UNITS["gram"])
    change = meta.get("change_pct", 0)
    emoji = change_emoji(change)

    lines = [
        f"\U0001f3c6 *All Karat Prices*",
        f"{country['flag']} {country['name']} ({currency})",
        f"━" * 20,
    ]

    for k in ["24", "22", "21", "18", "14"]:
        if k not in all_prices:
            continue
        p = all_prices[k]
        per_unit = p["price_gram"] * unit_info["to_grams"]
        lines.append(
            f"*{KARATS[k]['label']}*: "
            f"{format_price(per_unit, currency)}/{unit_info['symbol']}"
        )

    lines.extend(["", f"{emoji} Daily change: {change:+.2f}%"])
    return "\n".join(lines)


def format_compare_message(prices: list[dict], karat: str) -> str:
    lines = [
        f"\U0001f30d *Price Comparison* — {KARATS[karat]['label']}",
        f"━" * 24,
    ]
    for p in prices:
        curr = p["currency"]
        for code, info in COUNTRIES.items():
            if info["currency"] == curr:
                flag = info["flag"]
                break
        else:
            flag = "\U0001f3f3️"
        lines.append(
            f"{flag} {curr}: {format_price(p['price_gram'], curr)}/g "
            f"| {format_price(p['price_oz'], curr)}/oz"
        )
    return "\n".join(lines)


def format_average_message(data: dict, currency: str, karat: str) -> str:
    direction = data["direction"]
    if direction == "above":
        emoji = "\U0001f4c8"
        word = "ABOVE"
    elif direction == "below":
        emoji = "\U0001f4c9"
        word = "BELOW"
    else:
        emoji = "⚖️"
        word = "AT"

    lines = [
        f"\U0001f4ca *Year Average Analysis* — {KARATS[karat]['label']}",
        f"━" * 24,
        f"\U0001f4b0 Current: {format_price(data['current'], currency)}/g",
        f"\U0001f4c5 Year Avg: {format_price(data['average'], currency)}/g",
        "",
        f"{emoji} *{abs(data['difference_pct']):.2f}% {word}* year average",
        f"   Difference: {format_price(abs(data['difference']), currency)}/g",
    ]
    return "\n".join(lines)


def format_highlow_message(data: dict, currency: str, karat: str) -> str:
    pos = data["position_pct"]
    if pos > 80:
        indicator = "\U0001f525 Near year HIGH"
    elif pos < 20:
        indicator = "❄️ Near year LOW"
    else:
        indicator = "⚖️ Mid-range"

    bar_len = 20
    filled = int(pos / 100 * bar_len)
    bar = "█" * filled + "░" * (bar_len - filled)

    lines = [
        f"\U0001f4ca *Year High/Low* — {KARATS[karat]['label']}",
        f"━" * 24,
        f"\U0001f4c8 Year High: {format_price(data['high'], currency)}/g",
        f"\U0001f4c9 Year Low: {format_price(data['low'], currency)}/g",
        f"\U0001f4b0 Current: {format_price(data['current'], currency)}/g",
        "",
        f"Range: {format_price(data['range'], currency)}/g",
        f"`[{bar}]` {pos:.1f}%",
        f"{indicator}",
    ]
    return "\n".join(lines)


def format_trend_message(data: dict, currency: str, karat: str) -> str:
    overall = trend_emoji(data["overall_trend"])
    lines = [
        f"\U0001f4c8 *Price Trend* — {KARATS[karat]['label']}",
        f"━" * 24,
        f"\U0001f4b0 Current: {format_price(data['current'], currency)}/g",
        f"{overall} Overall: *{data['overall_trend'].upper()}*",
        "",
    ]

    period_labels = {"1d": "1 Day", "3d": "3 Days", "7d": "1 Week", "30d": "1 Month", "90d": "3 Months"}
    for period, label in period_labels.items():
        if period in data["changes"]:
            c = data["changes"][period]
            e = trend_emoji(c["direction"])
            lines.append(f"{e} {label}: {c['change_pct']:+.2f}%")

    return "\n".join(lines)


def format_volatility_message(data: dict, currency: str, karat: str) -> str:
    level_emoji = {
        "Low": "\U0001f7e2", "Moderate": "\U0001f7e1",
        "High": "\U0001f7e0", "Very High": "\U0001f534",
    }
    emoji = level_emoji.get(data["level"], "⚪")

    lines = [
        f"\U0001f4ca *Volatility Analysis* — {KARATS[karat]['label']}",
        f"━" * 24,
        f"{emoji} Volatility: *{data['level']}* ({data['cv_pct']:.2f}%)",
        f"\U0001f4b0 Mean Price: {format_price(data['mean'], currency)}/g",
        f"\U0001f4cf Std Deviation: {format_price(data['std_dev'], currency)}",
        f"\U0001f4c8 Max Daily Change: {data['max_daily_change']:+.2f}%",
        f"\U0001f4c9 Min Daily Change: {data['min_daily_change']:+.2f}%",
        f"\U0001f4c5 Period: {data['days']} days ({data['data_points']} data points)",
    ]
    return "\n".join(lines)


def format_portfolio_message(holdings: list[dict], current_prices: dict, currency: str) -> str:
    if not holdings:
        return "\U0001f4bc *Your Portfolio*\n\nNo holdings yet. Use /addgold to add."

    total_invested = 0
    total_current = 0
    lines = [f"\U0001f4bc *Gold Portfolio* ({currency})", f"━" * 24]

    for i, h in enumerate(holdings, 1):
        karat = h["karat"]
        grams = h["weight_grams"]
        bought_at = h["purchase_price_per_gram"]
        invested = bought_at * grams
        total_invested += invested

        current_gram = current_prices.get(karat, {}).get("price_gram", 0)
        current_val = current_gram * grams
        total_current += current_val

        pnl = current_val - invested
        pnl_pct = (pnl / invested * 100) if invested else 0
        pnl_emoji = "\U0001f7e2" if pnl >= 0 else "\U0001f534"

        lines.extend([
            f"\n*#{i}* — {KARATS[karat]['label']}",
            f"   Weight: {grams:.2f}g",
            f"   Bought: {format_price(bought_at, currency)}/g",
            f"   Current: {format_price(current_gram, currency)}/g",
            f"   {pnl_emoji} P&L: {format_price(abs(pnl), currency)} ({pnl_pct:+.1f}%)",
        ])

    total_pnl = total_current - total_invested
    total_pnl_pct = (total_pnl / total_invested * 100) if total_invested else 0
    summary_emoji = "\U0001f7e2" if total_pnl >= 0 else "\U0001f534"

    lines.extend([
        "", f"━" * 24,
        f"\U0001f4b0 Total Invested: {format_price(total_invested, currency)}",
        f"\U0001f3af Current Value: {format_price(total_current, currency)}",
        f"{summary_emoji} Total P&L: {format_price(abs(total_pnl), currency)} ({total_pnl_pct:+.1f}%)",
    ])
    return "\n".join(lines)


def format_alert_message(alert: dict, current_price: float) -> str:
    direction = "\U0001f4c8 ABOVE" if alert["direction"] == "above" else "\U0001f4c9 BELOW"
    return (
        f"\U0001f514 *Price Alert Triggered!*\n\n"
        f"{direction} target reached!\n"
        f"Target: {format_price(alert['target_price'], alert['currency'])}/g\n"
        f"Current: {format_price(current_price, alert['currency'])}/g\n"
        f"Karat: {KARATS[alert['karat']]['label']}"
    )


def format_subscription_message(price_data: dict, user: dict, avg_data: dict | None = None) -> str:
    msg = format_price_message(price_data, user)

    if avg_data:
        direction = avg_data["direction"]
        if direction == "above":
            emoji = "\U0001f4c8"
        elif direction == "below":
            emoji = "\U0001f4c9"
        else:
            emoji = "⚖️"
        msg += (
            f"\n\n{emoji} vs Year Avg: "
            f"*{abs(avg_data['difference_pct']):.2f}% {direction.upper()}*"
        )

    return msg
