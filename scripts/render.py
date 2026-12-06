"""Take a screenshot of one of the site's image pages (card.html, banner.html, poster.html).

The repo is served on a free local port, the page opens in Chromium with reduced motion, and the
screenshot is taken when assets/js/still.js has set data-ready on <html>.
"""

import functools
import http.server
import threading
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def render(
    page_path: str,
    shots: list[tuple[str, Path]],
    width: int,
    height: int,
    prepare: Callable[[Page], None] | None = None,
) -> None:
    """Render page_path once per (theme, output) pair in shots."""
    handler = functools.partial(Quiet, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/{page_path}"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for theme, out in shots:
                page = browser.new_page(
                    viewport={"width": width, "height": height},
                    color_scheme=theme,
                    reduced_motion="reduce",
                )
                page.goto(url, wait_until="networkidle")
                page.wait_for_selector("html[data-ready]", state="attached")
                if prepare:
                    prepare(page)
                    page.evaluate("document.fonts.ready")
                out.parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=out)
                page.close()
                print(f"wrote {out.relative_to(ROOT)}")
            browser.close()
    finally:
        server.shutdown()
