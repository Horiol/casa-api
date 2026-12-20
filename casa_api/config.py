"""Settings from environment variables (on the Pi: /etc/casa-api.env)."""
import os
from pathlib import Path

# SQLite database written by the daily price job (read-only here).
BASKET_DB = Path(os.environ.get("CASA_API_BASKET_DB", "/var/lib/casa/cesta/super.db"))

# Requests per minute per client IP before answering 429.
RATE_LIMIT_PER_MINUTE = int(os.environ.get("CASA_API_RATE_LIMIT_PER_MINUTE", "60"))

# Browser origins allowed to call the API (CORS). Every endpoint is a public GET
# without credentials, so any origin is allowed by default.
CORS_ORIGINS = [o.strip() for o in os.environ.get("CASA_API_CORS_ORIGINS", "*").split(",") if o.strip()]
