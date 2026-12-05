"""Automated Chromium/Edge/Chrome headless preview screenshotter for generated demo sites."""

from __future__ import annotations

import asyncio
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

from app.config import resolve_safe_demo_dir
from app.models import CaptureResult, Lead


def _launch_chromium(playwright: Any) -> Any:
    """Launch headless Chromium using channel override, bundled Chromium, Edge, or Chrome."""
    preferred = os.getenv("PLAYWRIGHT_BROWSER_CHANNEL", "").strip()
    channels: list[str | None] = (
        [preferred] if preferred else [None, "msedge", "chrome"]
    )
    last_exc: Exception | None = None
    for channel in channels:
        try:
            if channel:
                return playwright.chromium.launch(channel=channel, headless=True)
            return playwright.chromium.launch(headless=True)
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            continue
    raise RuntimeError(
        "No hay navegador Chromium disponible. "
        f"Instala navegadores con: playwright install chromium ({last_exc})"
    )


def _capture_sync(demo_dir: Path) -> tuple[bool, str]:
    """Serve demo_dir briefly over localhost and capture desktop + mobile PNGs via Chromium."""
    if not (demo_dir / "index.html").exists():
        return False, "No existe index.html en el demo generado."

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return (
            False,
            "Playwright no está instalado. Ejecuta: pip install playwright && "
            "playwright install chromium",
        )

    class _QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args: object, **kwargs: object) -> None:
            super().__init__(*args, directory=str(demo_dir), **kwargs)  # type: ignore[arg-type]

        def log_message(self, format: str, *args: object) -> None:
            return None

    server = ThreadingHTTPServer(("127.0.0.1", 0), _QuietHandler)
    port = int(server.server_address[1])
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()

    desktop_path = demo_dir / "preview_desktop.png"
    mobile_path = demo_dir / "preview_mobile.png"

    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            try:
                desktop_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                page = desktop_ctx.new_page()
                page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="networkidle")
                page.wait_for_timeout(350)
                page.screenshot(path=str(desktop_path), full_page=False)
                desktop_ctx.close()

                mobile_ctx = browser.new_context(viewport={"width": 390, "height": 844})
                m_page = mobile_ctx.new_page()
                m_page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="networkidle")
                m_page.wait_for_timeout(350)
                m_page.screenshot(path=str(mobile_path), full_page=False)
                mobile_ctx.close()
            finally:
                browser.close()
        return True, "Capturas desktop (1280x800) y móvil (390x844) listas para WhatsApp."
    except Exception as exc:  # noqa: BLE001
        return False, f"Error capturando con navegador headless: {type(exc).__name__}: {exc}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)


async def capture_demo_previews(lead: Lead, generated_root: Path) -> CaptureResult:
    """Capture desktop and mobile PNG previews inside a worker thread safe for uvicorn."""
    if not lead.demo_slug:
        return CaptureResult(
            ok=False,
            message="Primero genera la web demo del negocio antes de capturar fotos.",
            lead=lead,
        )

    try:
        demo_dir = resolve_safe_demo_dir(generated_root, lead.demo_slug)
    except ValueError:
        return CaptureResult(ok=False, message="Slug de demo inválido.", lead=lead)

    ok, msg = await asyncio.to_thread(_capture_sync, demo_dir)
    if not ok:
        return CaptureResult(ok=False, message=msg, lead=lead)

    return CaptureResult(
        ok=True,
        message=msg,
        desktop_url=f"/demos/{lead.demo_slug}/preview_desktop.png",
        mobile_url=f"/demos/{lead.demo_slug}/preview_mobile.png",
        lead=lead,
    )
