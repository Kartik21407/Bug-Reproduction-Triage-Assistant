"""Starts the real backend for the Playwright end-to-end GUI tests.

The browser tests in frontend/e2e/ drive the real React app, which talks to
this real FastAPI server. Nothing in the application is faked. The server only
gets a throwaway SQLite database file, created fresh on every start, so the
suite needs no Docker or PostgreSQL and never touches anyone's data.

It runs with no Gemini key, so analysis takes its documented fallback path
(NFR-12): every extracted field is Missing and nothing is invented. Triage,
masking, the generated report and every other step run exactly as they do in
production.

Usage (Playwright starts it by itself; see frontend/playwright.config.ts):
    python system_tests/e2e_server.py [--port 8001]
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DB_FILE = Path(tempfile.gettempdir()) / "bug-triage-e2e.sqlite3"


def configure_environment() -> None:
    """Sets every setting the server reads, before the app is imported. Values
    are forced, not defaulted, so a developer's own .env or shell (with a real
    database URL or a real Gemini key) can never leak into a test run."""
    from cryptography.fernet import Fernet

    os.environ.update(
        {
            "ENVIRONMENT": "local",
            "DATABASE_URL": f"sqlite:///{DB_FILE.as_posix()}",
            "JWT_SECRET_KEY": "e2e-only-secret-not-used-anywhere-else",
            "SESSION_EXPIRE_MINUTES": "60",
            "COOKIE_SECURE": "false",
            "GEMINI_API_KEY": "",
            "TOKEN_ENCRYPTION_KEY": Fernet.generate_key().decode(),
            "CORPUS_SYNC_INTERVAL_MINUTES": "0",
            "CORPUS_SYNC_REPOSITORY": "",
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    DB_FILE.unlink(missing_ok=True)
    configure_environment()

    os.chdir(BACKEND_DIR)
    sys.path.insert(0, str(BACKEND_DIR))

    import uvicorn

    from app.db import Base, engine
    from app.main import app

    Base.metadata.create_all(bind=engine)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
