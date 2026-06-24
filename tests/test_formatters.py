import pytest
from src.utils.formatters import (
    format_price, change_emoji, trend_emoji, format_weight,
)


class TestFormatPrice:
    def test_usd(self):
        assert format_price(78.50, "USD") == "$78.50"

    def test_inr(self):
        assert format_price(6500, "INR") == "₹6,500.00"

    def test_jpy_no_decimals(self):
        assert format_price(12345, "JPY") == "¥12,345"

    def test_large_number_compact(self):
        result = format_price(100000, "USD", compact=True)
        assert result == "$100,000"

    def test_unknown_currency(self):
        assert format_price(100, "XYZ") == "XYZ100.00"


class TestChangeEmoji:
    def test_strong_up(self):
        assert "⬆️" in change_emoji(2.0)

    def test_mild_up(self):
        assert "↗️" in change_emoji(0.5)

    def test_strong_down(self):
        assert "⬇️" in change_emoji(-2.0)

    def test_mild_down(self):
        assert "↘️" in change_emoji(-0.5)

    def test_flat(self):
        assert "➡️" in change_emoji(0.0)


class TestTrendEmoji:
    def test_up(self):
        assert trend_emoji("up") == "\U0001f4c8"

    def test_down(self):
        assert trend_emoji("down") == "\U0001f4c9"

    def test_stable(self):
        assert trend_emoji("stable") == "➖"

    def test_unknown(self):
        assert trend_emoji("whatever") == "➖"


class TestFormatWeight:
    def test_gram(self):
        assert format_weight("gram") == "g"

    def test_ounce(self):
        assert format_weight("ounce") == "oz t"

    def test_tola(self):
        assert format_weight("tola") == "tola"

    def test_unknown_defaults(self):
        assert format_weight("unknown") == "g"
