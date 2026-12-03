"""Capture the README screenshots and the demo GIF from the built app.

Every shot is of the real frontend running against the backend's sample
endpoints (`/demo/org`), so no key and no database are needed.

    cd backend && uvicorn app.main:app --port 8000 &
    cd frontend && npm run build && npx vite preview --port 5173 &
    python docs/scripts/take_screenshots.py          # needs `pip install playwright`

Writes PNGs to docs/images/ and frames for the GIF to /tmp/modus-frames/.
MODUS_BASE overrides the frontend address and MODUS_SHOTS_OUT the output
folder, for a second copy of the app on other ports.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

# The GIF is assembled from the frames with ffmpeg:
#   ffmpeg -framerate 1/1.8 -pattern_type glob -i '/tmp/modus-frames/f*.png' \
#     -vf "fps=10,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];[b][p]paletteuse" \
#     -loop 0 docs/images/demo-tour.gif

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(os.environ.get("MODUS_SHOTS_OUT", ROOT / "docs" / "images"))
FRAMES = Path("/tmp/modus-frames")
BASE = os.environ.get("MODUS_BASE", "http://localhost:5173")


def prepare(page: Page, theme: str = "light") -> None:
    page.add_init_script(
        f"localStorage.setItem('modus-mode', 'sample'); localStorage.setItem('modus-theme', '{theme}');"
    )


def settle(page: Page) -> None:
    page.wait_for_load_state("networkidle")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(450)


def nav(page: Page, label: str) -> None:
    page.locator(".sidebar-nav").get_by_role("button", name=label, exact=True).click()
    settle(page)


def shot(page: Page, name: str, full: bool = False) -> None:
    path = OUT / f"{name}.png"
    page.screenshot(path=str(path), full_page=full)
    print("wrote", path)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    for old in FRAMES.glob("*.png"):
        old.unlink()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        prepare(page)
        page.goto(f"{BASE}/#dashboard")
        settle(page)
        page.wait_for_selector(".stat-grid")
        shot(page, "dashboard")
        frame = 0

        def grab() -> None:
            nonlocal frame
            page.screenshot(path=str(FRAMES / f"f{frame:02d}.png"))
            frame += 1

        grab()

        nav(page, "Workflows")
        shot(page, "workflows")
        grab()

        page.get_by_role("button", name="Custom cake order intake").first.click()
        settle(page)
        shot(page, "workflow-steps")
        grab()
        page.get_by_role("tab", name="Diagram").click()
        page.wait_for_selector(".diagram-card svg", timeout=20000)
        settle(page)
        shot(page, "workflow-diagram")

        nav(page, "Workflows")
        page.get_by_role("button", name="Weekly supplier reorder and invoice check").first.click()
        settle(page)
        page.get_by_role("tab", name="SOP").click()
        settle(page)
        shot(page, "workflow-sop")
        grab()

        nav(page, "Adoption map")
        shot(page, "adoption-map")
        grab()
        page.locator(".reason-head").filter(has_text="Email the customer a confirmation").first.click()
        page.wait_for_timeout(300)
        page.locator(".reason-item.open").scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        shot(page, "adoption-reasoning")
        grab()

        nav(page, "People")
        shot(page, "people")
        grab()

        nav(page, "Roles")
        page.locator(".roles-person").filter(has_text="Priya Sethi").click()
        settle(page)
        shot(page, "role-priya", full=True)
        grab()

        nav(page, "Workshop kit")
        shot(page, "workshop-kit")
        grab()

        # Capture, with the any-file panel open. Creating a workflow needs
        # Postgres, so the two calls it makes are answered by a stub here.
        page.route(
            "**/workflows",
            lambda route: route.fulfill(json={"workflow_id": "00000000-0000-4000-8000-0000000000aa", "status": "capturing"}, status=201)
            if route.request.method == "POST" else route.continue_(),
        )
        page.route("**/workflows/*/sources", lambda route: route.fulfill(json=[]))
        nav(page, "Overview")
        page.get_by_role("button", name="Capture a workflow").click()
        settle(page)
        page.fill("#workflow-name", "Weekly rota and holiday cover")
        page.fill("#workflow-unit", "Front of house")
        page.get_by_role("radio", name="I do this task").click()
        page.locator("form button[type=submit]").click()
        page.wait_for_selector(".addsource")
        page.get_by_role("tab", name="File").click()
        settle(page)
        shot(page, "capture-any-file")
        grab()

        dark = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        prepare(dark, theme="dark")
        dark.goto(f"{BASE}/#adoption")
        settle(dark)
        dark.wait_for_selector(".rollout")
        dark.screenshot(path=str(OUT / "adoption-map-dark.png"))
        print("wrote", OUT / "adoption-map-dark.png")
        dark.goto(f"{BASE}/#dashboard")
        dark.reload()
        settle(dark)
        dark.wait_for_selector(".stat-grid")
        dark.screenshot(path=str(OUT / "dashboard-dark.png"))
        print("wrote", OUT / "dashboard-dark.png")
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
