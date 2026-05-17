#!/usr/bin/env python3
"""Convenience launcher for the AI Image Studio backend."""
from __future__ import annotations

import uvicorn

from app.config import get_settings


def main() -> None:
    s = get_settings()
    uvicorn.run(
        "app.main:app",
        host=s.host,
        port=s.port,
        reload=s.debug,
        log_level="info",
    )


if __name__ == "__main__":
    main()
