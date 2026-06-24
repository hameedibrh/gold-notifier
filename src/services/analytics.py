import logging
from src.database.manager import DatabaseManager

logger = logging.getLogger(__name__)


class AnalyticsService:
    def __init__(self, db: DatabaseManager):
        self.db = db

    async def get_year_comparison(self, currency: str, karat: str = "24") -> dict | None:
        avg = await self.db.get_year_average(currency, karat)
        latest = await self.db.get_latest_price(currency)
        if not avg or not latest:
            return None

        col = f"price_per_gram_{karat}k"
        current = latest.get(col, 0)
        if avg == 0:
            return None

        diff = current - avg
        diff_pct = (diff / avg) * 100

        return {
            "current": round(current, 2),
            "average": round(avg, 2),
            "difference": round(diff, 2),
            "difference_pct": round(diff_pct, 2),
            "direction": "above" if diff > 0 else "below" if diff < 0 else "at",
        }

    async def get_year_high_low(self, currency: str, karat: str = "24") -> dict | None:
        hl = await self.db.get_year_high_low(currency, karat)
        latest = await self.db.get_latest_price(currency)
        if not hl or not latest:
            return None

        col = f"price_per_gram_{karat}k"
        current = latest.get(col, 0)

        return {
            "high": round(hl["high"], 2),
            "low": round(hl["low"], 2),
            "current": round(current, 2),
            "range": round(hl["high"] - hl["low"], 2),
            "position_pct": round(
                ((current - hl["low"]) / (hl["high"] - hl["low"])) * 100, 1
            ) if hl["high"] != hl["low"] else 50.0,
        }

    async def get_trend(self, currency: str, karat: str = "24") -> dict | None:
        col = f"price_per_gram_{karat}k"
        latest = await self.db.get_latest_price(currency)
        if not latest:
            return None

        current = latest.get(col, 0)
        changes = {}

        for label, days in [("1d", 1), ("3d", 3), ("7d", 7), ("30d", 30), ("90d", 90)]:
            past = await self.db.get_price_at_days_ago(currency, karat, days)
            if past and past > 0:
                pct = ((current - past) / past) * 100
                changes[label] = {
                    "past_price": round(past, 2),
                    "change_pct": round(pct, 2),
                    "direction": "up" if pct > 0.1 else "down" if pct < -0.1 else "stable",
                }

        if not changes:
            return None

        short_term = changes.get("3d", changes.get("1d", {}))
        direction = short_term.get("direction", "stable")

        return {
            "current": round(current, 2),
            "overall_trend": direction,
            "changes": changes,
        }

    async def get_volatility(self, currency: str, karat: str = "24", days: int = 30) -> dict | None:
        history = await self.db.get_price_history(currency, days)
        if len(history) < 3:
            return None

        col = f"price_per_gram_{karat}k"
        prices = [h[col] for h in history if h.get(col)]
        if len(prices) < 3:
            return None

        mean = sum(prices) / len(prices)
        variance = sum((p - mean) ** 2 for p in prices) / len(prices)
        std_dev = variance ** 0.5
        cv = (std_dev / mean) * 100 if mean else 0

        daily_changes = []
        for i in range(1, len(prices)):
            if prices[i - 1] > 0:
                change = ((prices[i] - prices[i - 1]) / prices[i - 1]) * 100
                daily_changes.append(change)

        max_daily = max(daily_changes) if daily_changes else 0
        min_daily = min(daily_changes) if daily_changes else 0

        if cv < 1:
            level = "Low"
        elif cv < 3:
            level = "Moderate"
        elif cv < 5:
            level = "High"
        else:
            level = "Very High"

        return {
            "std_dev": round(std_dev, 2),
            "cv_pct": round(cv, 2),
            "level": level,
            "max_daily_change": round(max_daily, 2),
            "min_daily_change": round(min_daily, 2),
            "mean": round(mean, 2),
            "data_points": len(prices),
            "days": days,
        }

    async def generate_chart_data(self, currency: str, karat: str = "24",
                                  days: int = 30) -> list[tuple] | None:
        history = await self.db.get_price_history(currency, days)
        if len(history) < 2:
            return None

        col = f"price_per_gram_{karat}k"
        return [(h["fetched_at"], h[col]) for h in history if h.get(col)]
