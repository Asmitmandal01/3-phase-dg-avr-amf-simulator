"""Capture crisp desktop screenshots of all three simulator views into results/.

Requires Playwright Chromium installed and the FastAPI server serving the built frontend
on http://127.0.0.1:8000.
"""

from __future__ import annotations

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
URL = os.environ.get("SIM_URL", "http://127.0.0.1:8000")


def main() -> None:
    with sync_playwright() as p:
        # Try installed Playwright chromium or system chrome
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 940}, device_scale_factor=1.5)
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(800)

        # 1. Load & Sizing Calculator (Noida Auto-Parts Plant)
        page.screenshot(path=str(RESULTS_DIR / "ui_sizing_noida.png"), full_page=True)
        print("Saved results/ui_sizing_noida.png")

        # 2. Switch to Leh High-Altitude Hub (3,500 m) to highlight derating & go to AVR/Gov
        page.select_option("#site-preset-select", "leh_high_alt")
        page.wait_for_timeout(700)
        page.screenshot(path=str(RESULTS_DIR / "ui_sizing_leh.png"), full_page=False)
        print("Saved results/ui_sizing_leh.png")

        # 3. AVR & Governor Transient Simulator (with pinned baseline vs Soft PID overlay)
        page.click("#send-to-transient-btn")
        page.wait_for_timeout(700)
        page.click("#transient-pin-btn")
        page.wait_for_timeout(200)
        page.get_by_role("button", name="Soft", exact=True).click()
        page.wait_for_timeout(700)
        page.screenshot(path=str(RESULTS_DIR / "ui_avr_governor.png"), full_page=True)
        print("Saved results/ui_avr_governor.png")

        # 4. AMF Switchgear & 12 Fault Scenarios (with FS-07 welded-breaker scenario selected)
        page.click("#tab-amf")
        page.wait_for_timeout(1200)
        # Select FS-07 row so replay report & welded-breaker SLD state appear cleanly
        fs07 = page.locator("tr", has_text="FS-07")
        if fs07.count() > 0:
            fs07.first.click()
            page.wait_for_timeout(1000)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        page.screenshot(path=str(RESULTS_DIR / "ui_amf_switchgear.png"), full_page=True)
        print("Saved results/ui_amf_switchgear.png")

        browser.close()


if __name__ == "__main__":
    main()
