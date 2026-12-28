"""Entry point for hosting (Vercel looks for `app` here). Locally: uv run uvicorn fivefactor.api:app"""

from fivefactor.api import app  # noqa: F401
