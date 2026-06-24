import os
from dotenv import load_dotenv

load_dotenv()


TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
GOLD_API_KEY = os.getenv("GOLD_API_KEY", "")

PRICE_FETCH_INTERVAL = int(os.getenv("PRICE_FETCH_INTERVAL", "7200"))
NOTIFICATION_INTERVAL = int(os.getenv("NOTIFICATION_INTERVAL", "3600"))

DATABASE_PATH = os.getenv("DATABASE_PATH", "data/gold_notifier.db")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
DEFAULT_TIMEZONE = os.getenv("DEFAULT_TIMEZONE", "UTC")

ADMIN_USER_ID = os.getenv("ADMIN_USER_ID", "")
EXCHANGE_RATE_PROVIDER = os.getenv("EXCHANGE_RATE_PROVIDER", "open_er_api")
GOLD_PRICE_PROVIDER = os.getenv("GOLD_PRICE_PROVIDER", "goldapi")

GOLDAPI_BASE_URL = "https://www.goldapi.io/api"
OPEN_ER_API_URL = "https://open.er-api.com/v6/latest/USD"
FRANKFURTER_API_URL = "https://api.frankfurter.app/latest?from=USD"

TROY_OUNCE_GRAMS = 31.1035
