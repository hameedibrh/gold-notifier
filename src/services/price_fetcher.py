import aiohttp
import logging
import random
from datetime import datetime, timedelta, timezone
from config.settings import (
    GOLD_API_KEY, GOLDAPI_BASE_URL, OPEN_ER_API_URL,
    FRANKFURTER_API_URL, TROY_OUNCE_GRAMS,
    GOLD_PRICE_PROVIDER, EXCHANGE_RATE_PROVIDER,
)
from src.utils.constants import KARATS

logger = logging.getLogger(__name__)


class PriceFetchError(Exception):
    pass


class GoldPriceCache:
    def __init__(self, ttl_seconds: int = 7200):
        self.ttl = ttl_seconds
        self._gold_data: dict | None = None
        self._gold_fetched_at: datetime | None = None
        self._rates: dict | None = None
        self._rates_fetched_at: datetime | None = None

    def get_gold(self) -> dict | None:
        if self._gold_data and self._gold_fetched_at:
            if datetime.now(timezone.utc) - self._gold_fetched_at < timedelta(seconds=self.ttl):
                return self._gold_data
        return None

    def set_gold(self, data: dict):
        self._gold_data = data
        self._gold_fetched_at = datetime.now(timezone.utc)

    def get_rates(self) -> dict | None:
        if self._rates and self._rates_fetched_at:
            if datetime.now(timezone.utc) - self._rates_fetched_at < timedelta(seconds=self.ttl):
                return self._rates
        return None

    def set_rates(self, rates: dict):
        self._rates = rates
        self._rates_fetched_at = datetime.now(timezone.utc)

    @property
    def gold_age_minutes(self) -> int | None:
        if self._gold_fetched_at:
            return int((datetime.now(timezone.utc) - self._gold_fetched_at).total_seconds() / 60)
        return None


class PriceFetcher:
    def __init__(self, cache_ttl: int = 7200):
        self.cache = GoldPriceCache(cache_ttl)

    async def fetch_gold_usd(self) -> dict:
        cached = self.cache.get_gold()
        if cached:
            logger.debug("Using cached gold price (age: %s min)", self.cache.gold_age_minutes)
            return cached

        if GOLD_PRICE_PROVIDER == "demo":
            data = self._demo_gold_data()
        else:
            data = await self._fetch_goldapi()

        self.cache.set_gold(data)
        return data

    async def fetch_exchange_rates(self) -> dict:
        cached = self.cache.get_rates()
        if cached:
            return cached

        if EXCHANGE_RATE_PROVIDER == "frankfurter":
            rates = await self._fetch_frankfurter_rates()
        else:
            rates = await self._fetch_open_er_rates()

        self.cache.set_rates(rates)
        return rates

    async def get_price(self, currency: str = "USD", karat: str = "24") -> dict:
        gold = await self.fetch_gold_usd()
        if currency == "USD":
            rate = 1.0
        else:
            rates = await self.fetch_exchange_rates()
            rate = rates.get(currency)
            if rate is None:
                raise PriceFetchError(f"Currency {currency} not supported")

        base_24k = gold["price_gram_24k"]
        karat_factor = KARATS[karat]["purity"] / KARATS["24"]["purity"]

        price_gram = base_24k * rate * karat_factor
        price_oz = price_gram * TROY_OUNCE_GRAMS

        return {
            "currency": currency,
            "karat": karat,
            "price_gram": round(price_gram, 2),
            "price_oz": round(price_oz, 2),
            "price_kg": round(price_gram * 1000, 2),
            "change_pct": gold.get("change_pct", 0),
            "high_usd": gold.get("high", 0),
            "low_usd": gold.get("low", 0),
            "timestamp": gold.get("timestamp", datetime.now(timezone.utc)),
            "cached": self.cache.get_gold() is not None,
        }

    async def get_all_karats(self, currency: str = "USD") -> dict:
        gold = await self.fetch_gold_usd()
        if currency == "USD":
            rate = 1.0
        else:
            rates = await self.fetch_exchange_rates()
            rate = rates.get(currency, 1.0)

        result = {}
        for k, info in KARATS.items():
            factor = info["purity"] / KARATS["24"]["purity"]
            price_gram = gold["price_gram_24k"] * rate * factor
            result[k] = {
                "price_gram": round(price_gram, 2),
                "price_oz": round(price_gram * TROY_OUNCE_GRAMS, 2),
            }

        result["meta"] = {
            "currency": currency,
            "change_pct": gold.get("change_pct", 0),
            "timestamp": gold.get("timestamp", datetime.now(timezone.utc)),
        }
        return result

    async def get_multi_currency_price(self, currencies: list[str], karat: str = "24") -> list[dict]:
        gold = await self.fetch_gold_usd()
        rates = await self.fetch_exchange_rates()
        rates["USD"] = 1.0

        karat_factor = KARATS[karat]["purity"] / KARATS["24"]["purity"]
        results = []
        for curr in currencies:
            rate = rates.get(curr)
            if rate is None:
                continue
            price_gram = gold["price_gram_24k"] * rate * karat_factor
            results.append({
                "currency": curr,
                "karat": karat,
                "price_gram": round(price_gram, 2),
                "price_oz": round(price_gram * TROY_OUNCE_GRAMS, 2),
            })
        return results

    def get_prices_dict(self, gold_data: dict, rate: float) -> dict:
        base = gold_data["price_gram_24k"] * rate
        return {
            "24k": round(base * KARATS["24"]["purity"] / KARATS["24"]["purity"], 2),
            "22k": round(base * KARATS["22"]["purity"] / KARATS["24"]["purity"], 2),
            "21k": round(base * KARATS["21"]["purity"] / KARATS["24"]["purity"], 2),
            "18k": round(base * KARATS["18"]["purity"] / KARATS["24"]["purity"], 2),
            "14k": round(base * KARATS["14"]["purity"] / KARATS["24"]["purity"], 2),
            "oz": round(base * TROY_OUNCE_GRAMS, 2),
        }

    # --- API providers ---

    async def _fetch_goldapi(self) -> dict:
        if not GOLD_API_KEY:
            raise PriceFetchError(
                "GOLD_API_KEY not set. Get a free key at https://www.goldapi.io"
            )
        url = f"{GOLDAPI_BASE_URL}/XAU/USD"
        headers = {"x-access-token": GOLD_API_KEY, "Content-Type": "application/json"}

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    if resp.status == 429:
                        raise PriceFetchError("API rate limit reached. Try again later.")
                    if resp.status != 200:
                        text = await resp.text()
                        raise PriceFetchError(f"GoldAPI error {resp.status}: {text}")
                    data = await resp.json()
        except aiohttp.ClientError as e:
            raise PriceFetchError(f"Network error fetching gold price: {e}")

        return {
            "price_oz": data.get("price", 0),
            "price_gram_24k": data.get("price_gram_24k", 0),
            "price_gram_22k": data.get("price_gram_22k", 0),
            "price_gram_21k": data.get("price_gram_21k", 0),
            "price_gram_18k": data.get("price_gram_18k", 0),
            "price_gram_14k": data.get("price_gram_14k", 0),
            "open": data.get("open_price", 0),
            "high": data.get("high_price", 0),
            "low": data.get("low_price", 0),
            "prev_close": data.get("prev_close_price", 0),
            "change": data.get("ch", 0),
            "change_pct": data.get("chp", 0),
            "timestamp": datetime.now(timezone.utc),
        }

    async def _fetch_open_er_rates(self) -> dict:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(OPEN_ER_API_URL, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    if resp.status != 200:
                        raise PriceFetchError(f"Exchange rate API error: {resp.status}")
                    data = await resp.json()
                    return data.get("rates", {})
        except aiohttp.ClientError as e:
            raise PriceFetchError(f"Network error fetching exchange rates: {e}")

    async def _fetch_frankfurter_rates(self) -> dict:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(FRANKFURTER_API_URL, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    if resp.status != 200:
                        raise PriceFetchError(f"Frankfurter API error: {resp.status}")
                    data = await resp.json()
                    return data.get("rates", {})
        except aiohttp.ClientError as e:
            raise PriceFetchError(f"Network error fetching exchange rates: {e}")

    @staticmethod
    def _demo_gold_data() -> dict:
        base = 2450.0 + random.uniform(-50, 50)
        gram_24k = base / TROY_OUNCE_GRAMS
        return {
            "price_oz": round(base, 2),
            "price_gram_24k": round(gram_24k, 2),
            "price_gram_22k": round(gram_24k * 0.9167, 2),
            "price_gram_21k": round(gram_24k * 0.875, 2),
            "price_gram_18k": round(gram_24k * 0.750, 2),
            "price_gram_14k": round(gram_24k * 0.5833, 2),
            "open": round(base - random.uniform(0, 20), 2),
            "high": round(base + random.uniform(5, 30), 2),
            "low": round(base - random.uniform(5, 30), 2),
            "prev_close": round(base - random.uniform(-10, 10), 2),
            "change": round(random.uniform(-15, 15), 2),
            "change_pct": round(random.uniform(-0.8, 0.8), 2),
            "timestamp": datetime.now(timezone.utc),
        }
