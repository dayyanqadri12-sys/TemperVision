import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"

# Local secrets live in D:\TemperVision\.env and are never committed to Git.
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_DATABASE_PATH = BACKEND_ROOT / "tampervision.db"
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"
TAMPERVISION_SECRET_KEY = os.getenv(
    "TAMPERVISION_SECRET_KEY", "tampervision-local-development-secret-change-me"
)
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
