"""Search and share metadata: head tags, JSON-LD, robots, sitemap, the card and the 404 page."""

import json
import re
import struct
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://macremote.github.io/"
GITHUB = "https://github.com/MacRemote/MacRemote"


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta, self.links, self.ld, self.anchors = {}, [], [], []
        self.title, self._in_title, self._in_ld = "", False, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            key = a.get("name") or a.get("property")
            if key:
                self.meta.setdefault(key, []).append(a)
        elif tag == "link":
            self.links.append(a)
        elif tag == "title":
            self._in_title = True
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld = True
            self.ld.append("")
        elif tag == "a":
            self.anchors.append(a.get("href", ""))

    def handle_endtag(self, tag):
        self._in_title = self._in_title and tag != "title"
        self._in_ld = self._in_ld and tag != "script"

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_ld:
            self.ld[-1] += data


def parse(name):
    h = Head()
    h.feed((ROOT / name).read_text())
    return h


def content(h, key):
    return h.meta[key][0]["content"]


def png_size(path):
    data = path.read_bytes()[:24]
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def test_title_and_description():
    h = parse("index.html")
    assert 0 < len(h.title.strip()) <= 60, h.title
    assert 50 <= len(content(h, "description")) <= 160


def test_canonical_and_icons():
    h = parse("index.html")
    rels = {(l.get("rel"), l.get("href")) for l in h.links}
    assert ("canonical", SITE) in rels
    assert ("icon", "favicon.svg") in rels
    assert ("apple-touch-icon", "apple-touch-icon.png") in rels
    media = sorted(m.get("media", "") for m in h.meta["theme-color"])
    assert media == ["(prefers-color-scheme: dark)", "(prefers-color-scheme: light)"]


def test_open_graph_and_twitter():
    h = parse("index.html")
    assert content(h, "og:type") == "website"
    assert content(h, "og:url") == SITE
    assert content(h, "og:image") == SITE + "card.png"
    assert content(h, "og:image:width") == "1200"
    assert content(h, "og:image:height") == "630"
    for key in ["og:title", "og:description", "og:image:alt", "og:site_name"]:
        assert content(h, key)
    assert content(h, "twitter:card") == "summary_large_image"
    for key in ["twitter:title", "twitter:description", "twitter:image"]:
        assert content(h, key)
    assert png_size(ROOT / "card.png") == (1200, 630)


def test_json_ld():
    h = parse("index.html")
    assert len(h.ld) == 1
    graph = json.loads(h.ld[0])["@graph"]
    types = {node["@type"]: node for node in graph}
    assert types["WebSite"]["url"] == SITE
    app = types["SoftwareApplication"]
    assert app["name"] == "MacRemote" and app["description"] and app["url"] == SITE
    assert app["applicationCategory"] == "BusinessApplication"
    assert app["operatingSystem"] == "iOS 26, macOS 26"
    assert app["offers"]["price"] == "0" and app["offers"]["priceCurrency"] == "USD"
    assert app["license"] == "https://opensource.org/licenses/MIT"
    assert GITHUB in app["sameAs"]
    assert app["image"] == SITE + "card.png"
    # Only schema.org properties of SoftwareApplication (codeRepository is SoftwareSourceCode's).
    assert "codeRepository" not in app


def test_robots_and_sitemap():
    robots = (ROOT / "robots.txt").read_text().splitlines()
    assert "User-agent: *" in robots and "Allow: /" in robots
    assert f"Sitemap: {SITE}sitemap.xml" in robots
    locs = re.findall(r"<loc>(.*?)</loc>", (ROOT / "sitemap.xml").read_text())
    assert locs == [SITE]


def test_noindex_pages():
    for name in ["404.html", "card.html"]:
        assert "noindex" in content(parse(name), "robots"), name


def test_404_links_home_and_github():
    hrefs = parse("404.html").anchors
    assert "/" in hrefs and GITHUB in hrefs


def test_404_renders_cleanly(page_at):
    page = page_at("/404.html")
    assert page.locator("h1").count() == 1
    assert page.errors == []
