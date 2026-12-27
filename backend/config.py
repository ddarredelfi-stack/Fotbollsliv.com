"""The settings from the environment. They are documented in .env.example."""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
DATA_DIR = ROOT_DIR / "data"
load_dotenv(ROOT_DIR / ".env")

# "or" lets an empty variable mean "use the default"
MONGO_URL = os.environ.get("MONGO_URL") or os.environ.get("MONGODB_URI")
DB_NAME = os.environ.get("DB_NAME") or "fotbollsliv"
CRON_SECRET = os.environ.get("CRON_SECRET")
ADMIN_SETUP_CODE = os.environ.get("ADMIN_SETUP_CODE")
CORS_ORIGINS = [origin.strip() for origin in (os.environ.get("CORS_ORIGINS") or "*").split(",")]

STOCKHOLM = ZoneInfo("Europe/Stockholm")
