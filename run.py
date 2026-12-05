"""CLI entrypoint for Web Agency Studio (Venezuela)."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import uvicorn

STUDIO_ROOT = Path(__file__).resolve().parent
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))


def main() -> None:
    """Launch the local FastAPI CRM and demo factory server."""
    default_host = os.getenv("HOST", "127.0.0.1").strip() or "127.0.0.1"
    default_port = int(os.getenv("PORT", "8780").strip() or "8780")

    parser = argparse.ArgumentParser(description="Web Agency Studio (Venezuela)")
    parser.add_argument("--host", default=default_host)
    parser.add_argument("--port", type=int, default=default_port)
    args = parser.parse_args()

    uvicorn.run(
        "app.server:app",
        host=args.host,
        port=args.port,
        log_level="info",
        app_dir=str(STUDIO_ROOT),
    )


if __name__ == "__main__":
    main()
