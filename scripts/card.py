"""Render the 1200x630 share card: serve the repo, open card.html in the dark theme with reduced
motion, and save a screenshot as card.png.

uv run scripts/card.py   (or `just card`)
"""

import functools
import http.server
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main() -> None:
    handler = functools.partial(Quiet, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/card.html"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(
                viewport={"width": 1200, "height": 630},
                color_scheme="dark",
                reduced_motion="reduce",
            )
            page.goto(url, wait_until="networkidle")
            page.wait_for_selector("html[data-ready]", state="attached")
            page.wait_for_timeout(300)
            page.screenshot(path=ROOT / "card.png")
            browser.close()
    finally:
        server.shutdown()
    print("wrote card.png")


if __name__ == "__main__":
    main()
