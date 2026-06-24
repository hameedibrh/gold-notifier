# Architecture

## Overview

Gold Notifier is a Telegram bot built with `python-telegram-bot` v21 (async). It fetches gold spot prices from GoldAPI.io, converts them to 30+ currencies using free exchange rate APIs, and delivers notifications to subscribed users.

## Components

### Entry Point (`main.py`)
Configures logging, creates the data directory, and starts the bot polling loop.

### Bot Setup (`src/bot.py`)
- Builds the `Application` instance
- Registers all command and callback handlers
- Initializes shared services (database, price fetcher, analytics, scheduler)
- Services are stored in `app.bot_data` and accessed by all handlers

### Handlers (`src/handlers/`)

**commands.py** — Every `/command` the bot responds to. Each handler:
1. Ensures the user exists in the database (auto-creates on first interaction)
2. Fetches data from services
3. Formats and sends a response

**callbacks.py** — Handles inline keyboard button presses. Routes by `action:value` pattern (e.g., `country:US`, `karat:24`).

### Services (`src/services/`)

**price_fetcher.py** — Core pricing engine.
- Fetches gold spot price (USD/oz) from GoldAPI.io
- Fetches exchange rates from Open Exchange Rates API
- Caches both with configurable TTL (default 2 hours)
- Calculates per-gram prices for any karat/currency combination
- Includes demo mode with simulated data

**analytics.py** — Statistical analysis using historical database records.
- Year average comparison (above/below)
- Trend analysis (1d through 90d)
- High/low tracking
- Volatility (std deviation, coefficient of variation)
- Chart data generation

**scheduler.py** — Background jobs via `python-telegram-bot`'s `JobQueue`:
- Price fetch: runs every `PRICE_FETCH_INTERVAL` seconds
- Notifications: runs every `NOTIFICATION_INTERVAL` seconds
- Alert checking: runs every 5 minutes

### Database (`src/database/manager.py`)

SQLite via `aiosqlite` (async). Four tables:
- `users` — preferences, subscription status
- `price_history` — all fetched prices (for analytics)
- `alerts` — user-defined price alerts
- `portfolio` — gold holdings for P&L tracking

### Utils (`src/utils/`)

**constants.py** — All reference data: countries (30), karats (5), weight units (8), currency symbols, bot command list.

**formatters.py** — Pure functions that convert data dicts into formatted Telegram messages with emoji, tables, and visual indicators.

## Data Flow

```
GoldAPI.io ──► PriceFetcher (cache) ──► Handlers ──► Telegram
                    │                       │
Open ER API ────────┘                       │
                                            │
SQLite DB ◄── Scheduler (store) ◄───────────┘
    │
    └──► AnalyticsService ──► Handlers ──► Telegram
```

## Price Calculation

```
price_per_gram(currency, karat) =
    (spot_usd / 31.1035)     # USD per gram (24K)
    × exchange_rate           # convert to local currency
    × (karat_purity / 0.999)  # adjust for karat
```

## Caching Strategy

- Gold spot price: cached for `PRICE_FETCH_INTERVAL` (default 2 hours)
- Exchange rates: cached for `PRICE_FETCH_INTERVAL` (default 2 hours)
- Historical data: stored permanently in SQLite
- Notifications use the latest cached price (don't trigger new API calls)

## Error Handling

- API failures: logged, previous cached value used if available
- Individual notification failures: caught per-user, don't block others
- Database errors: logged, operations fail gracefully
- Invalid user input: helpful error messages with usage examples
