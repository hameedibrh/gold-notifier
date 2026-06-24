import pytest
from unittest.mock import AsyncMock, patch
from datetime import datetime

from src.services.price_fetcher import PriceFetcher, GoldPriceCache


class TestGoldPriceCache:
    def test_empty_cache(self):
        cache = GoldPriceCache(ttl_seconds=3600)
        assert cache.get_gold() is None
        assert cache.get_rates() is None

    def test_set_and_get(self):
        cache = GoldPriceCache(ttl_seconds=3600)
        data = {"price_gram_24k": 78.5}
        cache.set_gold(data)
        assert cache.get_gold() == data

    def test_age(self):
        cache = GoldPriceCache(ttl_seconds=3600)
        cache.set_gold({"test": 1})
        assert cache.gold_age_minutes is not None
        assert cache.gold_age_minutes >= 0

    def test_rates_cache(self):
        cache = GoldPriceCache(ttl_seconds=3600)
        rates = {"EUR": 0.92, "GBP": 0.79}
        cache.set_rates(rates)
        assert cache.get_rates() == rates


class TestPriceFetcher:
    def test_get_prices_dict(self):
        fetcher = PriceFetcher()
        gold_data = {"price_gram_24k": 78.5}
        rate = 1.0
        prices = fetcher.get_prices_dict(gold_data, rate)

        assert "24k" in prices
        assert "22k" in prices
        assert "18k" in prices
        assert "oz" in prices
        assert prices["24k"] == 78.5
        assert prices["22k"] < prices["24k"]
        assert prices["18k"] < prices["22k"]

    def test_get_prices_dict_with_rate(self):
        fetcher = PriceFetcher()
        gold_data = {"price_gram_24k": 78.5}
        rate = 83.0  # INR
        prices = fetcher.get_prices_dict(gold_data, rate)

        assert prices["24k"] == round(78.5 * 83.0, 2)

    def test_demo_data(self):
        data = PriceFetcher._demo_gold_data()
        required_keys = [
            "price_oz", "price_gram_24k", "price_gram_22k",
            "price_gram_18k", "change_pct", "timestamp",
        ]
        for key in required_keys:
            assert key in data
        assert data["price_gram_24k"] > 0
        assert data["price_gram_22k"] < data["price_gram_24k"]
