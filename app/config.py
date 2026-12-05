"""Configuration helpers and path-safety guards for Web Agency Studio."""

from __future__ import annotations

import os
from pathlib import Path


def read_env_setting(key: str, studio_root: Path | None = None, default: str = "") -> str:
    """Read a setting from OS environment first, then fallback to `<studio_root>/.env`."""
    env_val = os.getenv(key, "").strip()
    if env_val:
        return env_val

    if studio_root is not None:
        env_file = studio_root / ".env"
        if env_file.exists():
            for raw_line in env_file.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.strip() == key:
                    return v.strip().strip('"').strip("'")
    return default


def resolve_safe_demo_dir(generated_root: Path, demo_slug: str) -> Path:
    """Validate demo_slug as a single safe directory name inside generated_root."""
    slug = demo_slug.strip()
    if not slug or "/" in slug or "\\" in slug or ".." in slug or Path(slug).name != slug:
        raise ValueError("Invalid demo_slug path")

    base = generated_root.resolve()
    candidate = (base / slug).resolve()
    if not candidate.is_relative_to(base) or candidate == base:
        raise ValueError("Invalid demo_slug path")
    return candidate
