import pytest
from unittest.mock import AsyncMock, MagicMock
from src.services.analytics import AnalyticsService


@pytest.fixture
def mock_db():
    db = AsyncMock()
    return db


@pytest.fixture
def analytics(mock_db):
    return AnalyticsService(mock_db)


class TestYearComparison:
    @pytest.mark.asyncio
    async def test_above_average(self, analytics, mock_db):
        mock_db.get_year_average.return_value = 75.0
        mock_db.get_latest_price.return_value = {
            "price_per_gram_24k": 80.0,
        }
        result = await analytics.get_year_comparison("USD", "24")
        assert result is not None
        assert result["direction"] == "above"
        assert result["difference_pct"] > 0

    @pytest.mark.asyncio
    async def test_below_average(self, analytics, mock_db):
        mock_db.get_year_average.return_value = 80.0
        mock_db.get_latest_price.return_value = {
            "price_per_gram_24k": 75.0,
        }
        result = await analytics.get_year_comparison("USD", "24")
        assert result["direction"] == "below"
        assert result["difference_pct"] < 0

    @pytest.mark.asyncio
    async def test_no_data(self, analytics, mock_db):
        mock_db.get_year_average.return_value = None
        mock_db.get_latest_price.return_value = None
        result = await analytics.get_year_comparison("USD", "24")
        assert result is None


class TestVolatility:
    @pytest.mark.asyncio
    async def test_insufficient_data(self, analytics, mock_db):
        mock_db.get_price_history.return_value = [{"price_per_gram_24k": 78}]
        result = await analytics.get_volatility("USD", "24", 30)
        assert result is None

    @pytest.mark.asyncio
    async def test_with_data(self, analytics, mock_db):
        mock_db.get_price_history.return_value = [
            {"price_per_gram_24k": 75.0},
            {"price_per_gram_24k": 78.0},
            {"price_per_gram_24k": 76.0},
            {"price_per_gram_24k": 80.0},
            {"price_per_gram_24k": 77.0},
        ]
        result = await analytics.get_volatility("USD", "24", 30)
        assert result is not None
        assert result["data_points"] == 5
        assert result["std_dev"] > 0
        assert result["level"] in ("Low", "Moderate", "High", "Very High")
