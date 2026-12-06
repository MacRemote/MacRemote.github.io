"""Browser fixtures: a static server for the repo and Playwright pages that collect errors."""

import functools
import http.server
import socket
import threading
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def base_url():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    handler = functools.partial(_Quiet, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def page_at(browser, base_url):
    """Open a path. Analytics requests are blocked; console errors land in page.errors."""
    contexts = []

    def open_page(
        path="/",
        *,
        theme="dark",
        width=1280,
        height=800,
        reduced=False,
        touch=False,
        js=True,
    ):
        context = browser.new_context(
            viewport={"width": width, "height": height},
            color_scheme=theme,
            reduced_motion="reduce" if reduced else "no-preference",
            has_touch=touch,
            is_mobile=touch,
            java_script_enabled=js,
        )
        contexts.append(context)
        # Analytics never leaves the test: the gtag script is an empty file.
        for pattern in ("**/*googletagmanager.com/**", "**/*google-analytics.com/**"):
            context.route(
                pattern,
                lambda r: r.fulfill(status=200, content_type="text/javascript", body=""),
            )
        page = context.new_page()
        page.errors = []
        page.on("console", lambda m: m.type == "error" and page.errors.append(m.text))
        page.on("pageerror", lambda e: page.errors.append(str(e)))
        page.goto(base_url + path, wait_until="networkidle")
        return page

    yield open_page
    for c in contexts:
        c.close()
