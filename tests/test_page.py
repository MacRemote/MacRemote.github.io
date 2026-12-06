"""The whole page: structure, links, fit, contrast and copy facts."""

import re

import pytest

PANELS = ["gestures", "laser", "air-mouse", "pairing", "wifi", "private", "how", "get"]
GITHUB = "https://github.com/MacRemote/MacRemote"

# Contrast of an element's text on its first opaque background, computed in the browser: a
# 1x1 canvas turns any CSS color (oklch included) into sRGB.
CONTRAST = """el => {
  const ctx = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const rgba = c => { ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = c; ctx.fillRect(0, 0, 1, 1);
    return [...ctx.getImageData(0, 0, 1, 1).data]; };
  let bg = null;
  for (let n = el; n && !bg; n = n.parentElement) {
    const c = rgba(getComputedStyle(n).backgroundColor);
    if (c[3] === 255) bg = c;
  }
  bg ??= rgba(getComputedStyle(document.body).backgroundColor);
  const fgc = rgba(getComputedStyle(el).color);
  const a = fgc[3] / 255;
  const fg = [0, 1, 2].map(i => fgc[i] * a + bg[i] * (1 - a));
  const lum = c => { const [r, g, b] = c.map(v => { v /= 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const [l1, l2] = [lum(fg), lum(bg)].sort((x, y) => y - x);
  return (l1 + 0.05) / (l2 + 0.05);
}"""


def test_one_h1_and_panel_h2s(page_at):
    page = page_at("/?test&noauto")
    assert page.locator("h1").count() == 1
    for pid in PANELS:
        assert page.locator(f"#{pid} h2").count() == 1, pid


def test_nav_anchors_resolve(page_at):
    page = page_at("/?test&noauto")
    for href in page.eval_on_selector_all("a[href^='#']", "els => els.map(e => e.hash)"):
        assert page.locator(href).count() == 1, href


def test_github_links(page_at):
    page = page_at("/?test&noauto")
    links = page.eval_on_selector_all(
        "a[href*='github.com']", "els => els.map(e => [e.href, e.target, e.rel])"
    )
    assert len(links) >= 3
    for href, target, rel in links:
        assert href == GITHUB
        if target == "_blank":
            assert "noopener" in rel


@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("width", [360, 390, 860, 1280, 1440])
def test_no_horizontal_scroll_full_page(page_at, theme, width):
    page = page_at("/?test&noauto", theme=theme, width=width)
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(100)
    assert page.evaluate("document.documentElement.scrollWidth") <= width


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_text_contrast(page_at, theme):
    page = page_at("/?test", theme=theme)
    selectors = [
        ".mr-hero h1",
        ".mr-hero__copy p:not(.f-kicker)",
        ".f-panel h2",
        ".f-panel p:not(.f-kicker)",
        ".mr-step p",
        ".f-footer",
        ".mr-nav-cta",
        ".mr-attract-toggle",
    ]
    for sel in selectors:
        for i in range(page.locator(sel).count()):
            ratio = page.locator(sel).nth(i).evaluate(CONTRAST)
            assert ratio >= 4.5, f"{sel} #{i}: {ratio:.2f}"


def test_copy_facts(page_at):
    page = page_at("/?test&noauto")
    text = page.locator("body").inner_text()
    assert "iOS 26" in text and "macOS 26" in text
    assert "Coming soon" in text
    assert "iOS 26 or later" in text and "macOS 26 or later" in text
    assert "peer-to-peer Wi-Fi" in text.split("Requires")[-1]
    assert "Ready in a minute" not in text
    caption = page.locator("#demo-caption").inner_text()
    assert "you move the phone, not your thumb" in caption
    assert "+" in caption and "−" in caption
    assert "slide number" not in text.lower() and "speaker notes" not in text.lower()
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if "Bluetooth" in sentence:
            assert "motion" in sentence, sentence


def test_panel_art_still_under_reduced_motion(page_at):
    page = page_at("/?test&noauto", reduced=True)
    running = page.evaluate(
        """document.getAnimations().filter(a =>
             a.effect?.target?.closest?.('.mr-art') && a.playState === 'running').length"""
    )
    assert running == 0


def test_nav_fits_on_a_phone(page_at):
    page = page_at("/?test&noauto", width=360)
    nav = page.locator("nav.f-nav")
    assert nav.evaluate("n => n.scrollWidth <= n.clientWidth + 1")
    assert page.locator("nav.f-nav .mr-nav-cta").is_visible()


def overlaps(a, b):
    return not (
        a["x"] + a["width"] <= b["x"]
        or b["x"] + b["width"] <= a["x"]
        or a["y"] + a["height"] <= b["y"]
        or b["y"] + b["height"] <= a["y"]
    )


@pytest.mark.parametrize("width", [390, 860, 1280])
def test_pause_button_clear_of_caption(page_at, width):
    page = page_at("/?test", width=width, height=900)
    toggle = page.locator(".mr-attract-toggle").bounding_box()
    caption = page.locator("#demo-caption").bounding_box()
    assert not overlaps(toggle, caption)


@pytest.mark.parametrize("width", [1024, 1280, 1440])
def test_section_dots_clear_of_the_phone(page_at, width):
    page = page_at("/?test&noauto", width=width, height=800)
    dots = page.locator("nav.f-dots").bounding_box()
    phone = page.locator(".mr-phone").bounding_box()
    assert dots and phone
    assert not overlaps(dots, phone)
