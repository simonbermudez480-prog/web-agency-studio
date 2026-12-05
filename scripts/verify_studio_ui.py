"""Playwright visual audit for Studio CRM, multi-architecture demos & Repuestos Tokio."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import httpx
from playwright.sync_api import sync_playwright


def _assert_no_overflow(page: Any, label: str) -> None:
    metrics = page.evaluate(
        "() => ({ scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth })"
    )
    if metrics["scrollW"] > metrics["innerW"] + 1:
        sw, iw = metrics["scrollW"], metrics["innerW"]
        raise AssertionError(f"Horizontal overflow on {label}: scrollWidth={sw} > innerWidth={iw}")


def _assert_tokio_metrics(page: Any, label: str) -> None:
    """Measure design-taste-frontend layout/image/typography checks inside Edge."""
    data = page.evaluate(
        """() => {
            const imgs = Array.from(document.querySelectorAll('img'));
            const brokenImgs = imgs
                .filter(i => !i.complete || i.naturalWidth === 0)
                .map(i => i.src);
            const headings = Array.from(document.querySelectorAll('h1, h2, h3'));
            const tallHeads = headings
                .filter(h => {
                    const cs = getComputedStyle(h);
                    const lh = parseFloat(cs.lineHeight) || (parseFloat(cs.fontSize) * 1.1);
                    return h.getBoundingClientRect().height > (lh * 2.45);
                })
                .map(h => h.textContent.trim());
            const bodySize = parseFloat(getComputedStyle(document.body).fontSize);
            return { brokenImgs, tallHeads, bodySize, imgCount: imgs.length };
        }"""
    )
    if data["imgCount"] < 4 or data["brokenImgs"]:
        raise AssertionError(f"{label} image check failed: {data}")
    if data["tallHeads"]:
        raise AssertionError(f"{label} headlines exceed 2 lines: {data['tallHeads']}")
    if data["bodySize"] < 16:
        raise AssertionError(f"{label} body font size < 16px: {data['bodySize']}")


def run_visual_audit(base_url: str, screenshots_dir: Path) -> list[Path]:
    """Capture desktop/mobile screenshots and verify UI rotation + zero errors."""
    screenshots_dir.mkdir(parents=True, exist_ok=True)
    captured: list[Path] = []

    with httpx.Client(timeout=15.0) as client:
        leads = client.get(f"{base_url}/api/leads").json().get("leads", [])

    def _find_demo(lead_id: int, fallback_vertical: str) -> str:
        by_id = next((ld.get("demo_local_url") for ld in leads if ld["id"] == lead_id), None)
        if by_id:
            return str(by_id)
        by_v = next(
            (
                ld.get("demo_local_url")
                for ld in leads
                if ld.get("vertical") == fallback_vertical and ld.get("demo_local_url")
            ),
            None,
        )
        if not by_v:
            raise RuntimeError(f"Missing demo for lead={lead_id} / vertical={fallback_vertical}")
        return str(by_v)

    tokio_demo = _find_demo(71, "autopartes")
    res_demo = _find_demo(72, "restaurante")
    srv_demo = _find_demo(28, "servicios")
    daylight_demo = _find_demo(74, "autopartes")

    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        try:
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.on(
                "console",
                lambda m: console_errors.append(m.text) if m.type == "error" else None,
            )
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # 1. Studio CRM Dark + verify Regenerar rotates style & updates live iframe on #74
            page.goto(f"{base_url}/?theme=dark", wait_until="networkidle")
            page.wait_for_selector(".lead-card")

            card_74 = page.locator(".lead-card[data-lead-id='74']")
            if card_74.count():
                card_74.click()
                page.wait_for_selector("#inspector-content:not([hidden])")
                ver_before = page.locator("#insp-version-badge").inner_text()
                style_before = page.locator("#insp-style-badge").inner_text()
                page.click("#insp-generate-btn")
                page.wait_for_function(
                    "(prev) => document.querySelector('#insp-version-badge')?.innerText !== prev",
                    arg=ver_before,
                )
                ver_after = page.locator("#insp-version-badge").inner_text()
                style_after = page.locator("#insp-style-badge").inner_text()
                iframe_src = page.locator("#insp-live-frame").get_attribute("src") or ""
                if style_after == style_before or "v=" not in iframe_src:
                    raise AssertionError(
                        f"Regenerate check failed: {ver_before}/{style_before} -> "
                        f"{ver_after}/{style_after}, iframe={iframe_src}"
                    )
                # Switch lead #74 back to daylight_press explicitly via selector for screenshot
                page.select_option("#insp-style-select", "daylight_press")
                page.click("#insp-generate-btn")
                page.wait_for_timeout(400)
                page.select_option("#insp-style-select", "auto")

            # Select Repuestos Tokio (#71) to verify Antigravity Bespoke + Live Iframe in Studio
            card_71 = page.locator(".lead-card[data-lead-id='71']")
            if card_71.count():
                card_71.click()
            else:
                page.locator(".lead-card").first.click()
            page.wait_for_selector("#inspector-content:not([hidden])")
            page.fill("#reply-input-text", "Buenas, soy el dueño, cuánto sale para un Corolla?")
            page.click("#analyze-reply-btn")
            page.wait_for_selector("#copilot-result-box:not([hidden])")
            page.evaluate(
                "() => { const t = document.getElementById('crm-toast'); if (t) t.hidden = true; }"
            )
            page.wait_for_timeout(500)
            _assert_no_overflow(page, "Studio CRM Desktop Dark")
            p1 = screenshots_dir / "studio_dark_desktop.png"
            page.screenshot(path=str(p1), full_page=True)
            captured.append(p1)

            # 2. Studio CRM Desktop Light
            page.click("#theme-toggle")
            page.wait_for_timeout(300)
            if not page.evaluate("() => document.documentElement.classList.contains('light')"):
                raise AssertionError("Theme toggle failed to switch CRM Studio to html.light")
            _assert_no_overflow(page, "Studio CRM Desktop Light")
            p2 = screenshots_dir / "studio_light_desktop.png"
            page.screenshot(path=str(p2), full_page=True)
            captured.append(p2)

            # 3. Studio CRM Mobile 375px
            page.click("#theme-toggle")
            page.set_viewport_size({"width": 375, "height": 812})
            page.wait_for_timeout(300)
            _assert_no_overflow(page, "Studio CRM Mobile 375px")
            p3 = screenshots_dir / "studio_mobile_375.png"
            page.screenshot(path=str(p3), full_page=False)
            captured.append(p3)

            # 4. Repuestos Tokio (Antigravity Bespoke) Desktop 1440px + Tablet + Mobile 390px
            page.set_viewport_size({"width": 1440, "height": 900})
            page.goto(f"{base_url}{tokio_demo}", wait_until="networkidle")
            page.wait_for_selector(".part-add-btn")
            page.locator(".part-add-btn").first.click()
            # Trigger IntersectionObserver reveals across full-page chapters before screenshot
            total_h = page.evaluate("() => document.body.scrollHeight")
            for frac in (0.2, 0.4, 0.6, 0.8, 1.0, 0.0):
                page.evaluate("(y) => window.scrollTo(0, y)", int(total_h * frac))
                page.wait_for_timeout(160)
            page.wait_for_timeout(450)
            _assert_no_overflow(page, "Tokio Bespoke Desktop")
            _assert_tokio_metrics(page, "Tokio Bespoke Desktop")
            p4 = screenshots_dir / "demo_tokio_bespoke_desktop.png"
            page.screenshot(path=str(p4), full_page=True)
            captured.append(p4)

            page.set_viewport_size({"width": 768, "height": 900})
            page.wait_for_timeout(250)
            _assert_no_overflow(page, "Tokio Bespoke Tablet 768px")

            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(350)
            _assert_no_overflow(page, "Tokio Bespoke Mobile 390px")
            p5 = screenshots_dir / "demo_tokio_bespoke_mobile.png"
            page.screenshot(path=str(p5), full_page=False)
            captured.append(p5)

            # 5. Restaurante (Editorial Poster)
            page.set_viewport_size({"width": 1440, "height": 900})
            page.goto(f"{base_url}{res_demo}", wait_until="networkidle")
            page.wait_for_selector(".item-card .add-btn")
            page.locator(".item-card .add-btn").first.click()
            page.wait_for_timeout(300)
            _assert_no_overflow(page, "Demo Restaurante Editorial Poster")
            p6 = screenshots_dir / "demo_restaurante_editorial.png"
            page.screenshot(path=str(p6), full_page=False)
            captured.append(p6)

            # 6. Servicios Taller (Noir Atelier)
            page.goto(f"{base_url}{srv_demo}", wait_until="networkidle")
            page.wait_for_selector(".item-card")
            page.wait_for_timeout(300)
            _assert_no_overflow(page, "Demo Servicios Noir Atelier")
            p7 = screenshots_dir / "demo_servicios_noir.png"
            page.screenshot(path=str(p7), full_page=False)
            captured.append(p7)

            # 7. Autopartes Vidrios Venezuela (Daylight Press)
            page.goto(f"{base_url}{daylight_demo}", wait_until="networkidle")
            page.wait_for_selector(".item-card .add-btn")
            page.locator(".item-card .add-btn").first.click()
            page.wait_for_timeout(300)
            _assert_no_overflow(page, "Demo Autopartes Daylight Press")
            p8 = screenshots_dir / "demo_autopartes_daylight.png"
            page.screenshot(path=str(p8), full_page=False)
            captured.append(p8)

            ctx.close()
        finally:
            browser.close()

    if console_errors:
        raise AssertionError(f"Browser console errors detected: {console_errors}")
    if page_errors:
        raise AssertionError(f"Browser page errors detected: {page_errors}")

    return captured


def main() -> None:
    """CLI entrypoint for visual verification."""
    parser = argparse.ArgumentParser(description="Verify Web Agency Studio UI screenshots")
    parser.add_argument("--base-url", default="http://127.0.0.1:8780")
    args = parser.parse_args()

    studio_root = Path(__file__).resolve().parent.parent
    paths = run_visual_audit(args.base_url, studio_root / "screenshots")
    print(f"Captured {len(paths)} verified screenshots (0 console/page errors):")
    for p in paths:
        print(f" - {p}")


if __name__ == "__main__":
    main()
