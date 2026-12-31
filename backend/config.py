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
BUFFER_API_KEY = os.environ.get("BUFFER_API_KEY")
GOOGLE_SERVICE_ACCOUNT_JSON = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
CORS_ORIGINS = [origin.strip() for origin in (os.environ.get("CORS_ORIGINS") or "*").split(",")]

# The address of the site, for the search engines. Vercel tells which one is the main address of the project.
_vercel_host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")
SITE_URL = (os.environ.get("SITE_URL") or (f"https://{_vercel_host}" if _vercel_host else "")).rstrip("/")
DOMAIN = "fotbollsliv.com"  # Where Google finds us. The address for tests is hidden from it, see vercel.json.

STOCKHOLM = ZoneInfo("Europe/Stockholm")
