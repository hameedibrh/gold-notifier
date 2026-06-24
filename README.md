# Gold Notifier Bot 🏆

A Telegram bot that delivers real-time gold prices from 30+ countries, supports multiple karats (24K, 22K, 21K, 18K, 14K), and provides analytics like year averages, trends, volatility, and portfolio tracking.

![Python](https://img.shields.io/badge/python-3.10+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Telegram Bot API](https://img.shields.io/badge/Telegram%20Bot%20API-v21-blue.svg)

## Features

### 💰 Price Tracking
- **Real-time gold prices** from GoldAPI.io (LBMA benchmark data)
- **30+ countries** with local currency conversion
- **5 karat options**: 24K, 22K, 21K, 18K, 14K
- **8 weight units**: Gram, Troy Ounce, Tola, Baht, Tael, Sovereign, Kilogram, 10 Grams
- **Cross-country comparison** in a single view

### 📊 Analytics & Insights
- **Year average comparison** — see if current price is above or below the yearly average
- **Price trend analysis** — 1-day, 3-day, 7-day, 30-day, 90-day trends
- **Year high/low** with visual range indicator
- **Volatility analysis** with standard deviation and coefficient of variation
- **Price history charts** — configurable time range (1–365 days)

### 🔔 Notifications
- **Hourly price updates** with year-average comparison
- **Custom price alerts** — set above/below thresholds
- **Auto-alert checking** every 5 minutes

### 💼 Portfolio Management
- **Track gold holdings** with purchase price, date, and notes
- **Real-time P&L** calculation per holding and total
- **Multi-karat portfolio** support

### ⚖️ Converter
- Convert between weight units (gram ↔ ounce ↔ tola, etc.)
- Calculate gold value for any weight amount

## Quick Start

### Prerequisites
- Python 3.10+
- A Telegram Bot Token ([get from @BotFather](https://t.me/BotFather))
- A GoldAPI key ([free signup at goldapi.io](https://www.goldapi.io))

### 1. Clone & Install

```bash
git clone https://github.com/your-username/gold-notifier.git
cd gold-notifier
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
```

Edit `.env` and fill in:
```
TELEGRAM_BOT_TOKEN=your_token_here
GOLD_API_KEY=your_goldapi_key_here
```

### 3. Run

```bash
python main.py
```

### Docker

```bash
cp .env.example .env
# Edit .env with your tokens
docker compose up -d
```

## Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome & setup wizard |
| `/help` | Show all commands |
| `/price` | Current gold price in your currency |
| `/price_all` | All karat prices at once |
| `/compare` | Compare prices across 8 countries |
| `/compare US GB IN AE` | Compare specific countries |
| `/convert 10 gram ounce` | Convert weight units |
| `/convert 100 gram` | Calculate gold value |
| `/average` | Current price vs year average |
| `/trend` | Price trend (1d to 90d) |
| `/highlow` | Year high & low with range bar |
| `/history` | Price chart (default 30 days) |
| `/history 90` | Price chart for 90 days |
| `/volatility` | Price volatility analysis |
| `/volatility 90` | Volatility over 90 days |
| `/subscribe` | Start hourly price updates |
| `/unsubscribe` | Stop hourly updates |
| `/alert above 80` | Alert when price > $80/g |
| `/alert below 70` | Alert when price < $70/g |
| `/alerts` | View active alerts |
| `/alert_remove 1` | Remove alert #1 |
| `/portfolio` | View gold holdings & P&L |
| `/addgold 24 10 78.50` | Add 10g of 24K at $78.50/g |
| `/addgold 22 50 72 2024-01-15 Wedding` | Add with date & notes |
| `/removegold 1` | Remove holding #1 |
| `/pnl` | Portfolio profit/loss summary |
| `/settings` | View/change preferences |
| `/country` | Set country |
| `/currency` | Set currency |
| `/karat` | Set default karat |
| `/unit` | Set weight unit |
| `/countries` | List all 30 supported countries |
| `/about` | Bot info & stats |

## Supported Countries

| Region | Countries |
|--------|-----------|
| Americas | 🇺🇸 US, 🇨🇦 Canada, 🇧🇷 Brazil, 🇲🇽 Mexico |
| Europe | 🇬🇧 UK, 🇪🇺 EU, 🇨🇭 Switzerland, 🇷🇺 Russia, 🇹🇷 Turkey |
| Middle East | 🇦🇪 UAE, 🇸🇦 Saudi Arabia, 🇰🇼 Kuwait, 🇧🇭 Bahrain, 🇶🇦 Qatar, 🇴🇲 Oman, 🇪🇬 Egypt |
| South Asia | 🇮🇳 India, 🇵🇰 Pakistan, 🇧🇩 Bangladesh, 🇱🇰 Sri Lanka |
| East Asia | 🇨🇳 China, 🇯🇵 Japan, 🇰🇷 South Korea, 🇭🇰 Hong Kong |
| Southeast Asia | 🇸🇬 Singapore, 🇲🇾 Malaysia, 🇹🇭 Thailand, 🇮🇩 Indonesia |
| Oceania | 🇦🇺 Australia |
| Africa | 🇿🇦 South Africa |

## Configuration

All configuration is via environment variables (`.env` file):

| Variable | Default | Description |
|----------|---------|-------------|
| `TELEGRAM_BOT_TOKEN` | *(required)* | Telegram bot token |
| `GOLD_API_KEY` | *(required)* | GoldAPI.io API key |
| `PRICE_FETCH_INTERVAL` | `7200` | Seconds between API fetches (2 hours) |
| `NOTIFICATION_INTERVAL` | `3600` | Seconds between user notifications (1 hour) |
| `DATABASE_PATH` | `data/gold_notifier.db` | SQLite database path |
| `LOG_LEVEL` | `INFO` | Logging level |
| `DEFAULT_TIMEZONE` | `UTC` | Default timezone |
| `GOLD_PRICE_PROVIDER` | `goldapi` | Price provider (`goldapi` or `demo`) |
| `EXCHANGE_RATE_PROVIDER` | `open_er_api` | Exchange rate source |

### Demo Mode

Set `GOLD_PRICE_PROVIDER=demo` to run without a GoldAPI key (uses simulated prices). Useful for development and testing.

## Architecture

```
gold-notifier/
├── main.py                     # Entry point
├── config/
│   └── settings.py             # Environment config
├── src/
│   ├── bot.py                  # Bot setup & handler registration
│   ├── handlers/
│   │   ├── commands.py         # All command handlers
│   │   └── callbacks.py        # Inline keyboard callbacks
│   ├── services/
│   │   ├── price_fetcher.py    # Gold price + exchange rate APIs
│   │   ├── analytics.py        # Price analysis & statistics
│   │   └── scheduler.py        # Scheduled price fetches & notifications
│   ├── database/
│   │   └── manager.py          # SQLite operations
│   └── utils/
│       ├── constants.py        # Countries, karats, weight units
│       └── formatters.py       # Message formatting
├── data/                       # SQLite database (auto-created)
├── tests/                      # Test suite
├── Dockerfile                  # Container build
└── docker-compose.yml          # Container orchestration
```

### Data Flow

1. **Scheduler** fetches gold spot price (USD) from GoldAPI.io every 2 hours
2. **Exchange rates** fetched from Open Exchange Rates API (free, no key needed)
3. **Prices calculated** for all currencies using: `spot_price × exchange_rate × karat_purity`
4. **Historical data** stored in SQLite for trend/average analysis
5. **Notifications** sent hourly to subscribed users with year-average comparison
6. **Alerts** checked every 5 minutes against user-set thresholds

### API Usage

**GoldAPI.io free tier**: ~300 requests/month. With the default 2-hour fetch interval, the bot uses ~360/month for a single currency. The bot caches aggressively, so actual usage depends on how many unique currencies are subscribed.

To stay within limits:
- Increase `PRICE_FETCH_INTERVAL` to 10800 (3 hours) for ~240 requests/month
- Use `demo` mode for testing
- Consider a paid plan for production bots with many users

**Exchange Rates**: Uses open.er-api.com (completely free, no key required).

## Development

### Testing with Demo Mode

```bash
# Only need a Telegram token for demo mode
TELEGRAM_BOT_TOKEN=your_token GOLD_PRICE_PROVIDER=demo python main.py
```

### Running Tests

```bash
python -m pytest tests/ -v
```

### Adding a New Country

Edit `src/utils/constants.py` and add to the `COUNTRIES` dict:

```python
"XX": {"name": "Country Name", "currency": "XXX", "flag": "🏳️", "unit": "gram"},
```

Also add the currency symbol to `CURRENCY_SYMBOLS` if needed.

### Adding a New Price Provider

1. Add a `_fetch_yourprovider()` method to `PriceFetcher` in `src/services/price_fetcher.py`
2. Return the same dict format as `_fetch_goldapi()`
3. Add the provider name to the `fetch_gold_usd()` switch

## License

MIT — see [LICENSE](LICENSE)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## Acknowledgments

- [GoldAPI.io](https://www.goldapi.io) — Gold price data (LBMA benchmark)
- [Open Exchange Rates](https://open.er-api.com) — Currency conversion
- [python-telegram-bot](https://python-telegram-bot.org) — Telegram Bot framework
