import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
UPLOAD_ROOT = PROJECT_ROOT / "uploads" / "analyses"
ANALYSIS_OUTPUT_ROOT = PROJECT_ROOT / "outputs" / "analyses"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

# Local secrets live in D:\TemperVision\.env and are never committed to Git.
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_DATABASE_PATH = BACKEND_ROOT / "tampervision.db"
LOCAL_DATABASE_URL = f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"
DATABASE_MODE = os.getenv("DATABASE_MODE", "local").strip().lower()

if DATABASE_MODE == "local":
    # Personal/local development stores all data in backend/tampervision.db.
    # An old Supabase DATABASE_URL in .env is intentionally ignored in this mode.
    DATABASE_URL = LOCAL_DATABASE_URL
elif DATABASE_MODE in {"postgresql", "supabase"}:
    DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is required when DATABASE_MODE is postgresql or supabase."
        )
else:
    raise RuntimeError(
        "DATABASE_MODE must be 'local', 'postgresql', or 'supabase'."
    )

TAMPERVISION_SECRET_KEY = os.getenv(
    "TAMPERVISION_SECRET_KEY", "tampervision-local-development-secret-change-me"
)
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
