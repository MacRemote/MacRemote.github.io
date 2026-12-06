"""The brand marks, the touch icon and the Kode Mono subset."""

import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def classes(svg, name):
    return [e for e in svg.iter() if name in (e.get("class") or "").split()]


def test_wordmark_geometry():
    svg = ET.parse(ROOT / "assets/img/wordmark.svg").getroot()
    # 9 letters * 64 + 8 gaps * 18 = 720, plus padding 8 on each side.
    assert svg.get("viewBox") == "-8 -8 736 88"
    # Frame strokes per MarkGeometry.letter: M2 A2 C1 R2 E1 M2 O1 T1 E1. The R bowl and the E
    # arms are detail strokes.
    assert len(classes(svg, "mr-frame")) == 13


def test_icon_and_touch_icon():
    assert ET.parse(ROOT / "assets/img/icon.svg").getroot().get("viewBox") == "-8 -8 88 88"
    assert ET.parse(ROOT / "favicon.svg").getroot().get("viewBox") == "-8 -8 88 88"
    assert Image.open(ROOT / "apple-touch-icon.png").size == (180, 180)


def test_kode_mono_subset():
    assert (ROOT / "assets/fonts/kode-mono-latin.woff2").stat().st_size < 60_000
    assert "SIL Open Font License" in (ROOT / "assets/fonts/OFL.txt").read_text()


def test_kode_mono_covers_every_mono_character(page_at):
    """Each character drawn in Kode Mono (page text and the demo's labels) is in the subset."""
    import re

    from fontTools.ttLib import TTFont

    cmap = TTFont(ROOT / "assets/fonts/kode-mono-latin.woff2").getBestCmap()
    page = page_at("/?test&noauto")
    text = page.evaluate(
        """[...document.querySelectorAll('body *')]
             .filter(e => getComputedStyle(e).fontFamily.startsWith('"Kode Mono"'))
             .map(e => [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.data).join(''))
             .join('')"""
    )
    for name in ["attract.js", "demo.js"]:
        source = (ROOT / "assets/js" / name).read_text()
        text += "".join(re.findall(r'label\(\s*[`"]([^`"]*)[`"]', source))
    missing = sorted({c for c in text if not c.isspace() and ord(c) not in cmap})
    assert missing == []
