"""The demo scene: still frame, the Scene API, theme repaint and fit."""

import pytest


def visible_slide(page):
    return page.evaluate(
        "[...document.querySelectorAll('[data-part=slide]')].findIndex(s => s.checkVisibility({visibilityProperty: true}))"
    )


def test_still_frame_without_js(page_at):
    page = page_at("/", js=False)
    assert page.locator("[data-part=laser]").is_visible()
    assert visible_slide(page) == 1
    assert page.locator("[data-part=label]").inner_text().strip() == "HOLD · LASER"
    assert page.locator("[data-part=thumb]").is_visible()


def test_scene_api_switches_slides_and_tools(page_at):
    page = page_at("/?test&noauto")
    page.evaluate(
        """async () => {
          const { Scene } = await import('/assets/js/scene.js');
          const s = new Scene(document.getElementById('demo'));
          s.slide(3);
          s.tool('spotlight', false);
        }"""
    )
    page.wait_for_timeout(300)  # the slide fade
    assert visible_slide(page) == 3
    assert page.locator("[data-part=spot]").is_visible()
    assert not page.locator("[data-part=laser]").is_visible()
    assert page.errors == []


def test_theme_repaint(page_at):
    page = page_at("/?test&noauto")
    parts = {
        "[data-part=surface]": "backgroundColor",
        ".mr-mac__bezel": "backgroundColor",
        ".mr-screen": "backgroundColor",
        ".mr-phone__body": "backgroundColor",
        ".mr-bars i:last-child": "backgroundColor",
        "[data-part=label]": "color",
        ".mr-art--pair .mr-art__alert": "backgroundColor",
        ".mr-step": "backgroundColor",
    }
    read = """parts => Object.entries(parts).map(([sel, prop]) =>
        getComputedStyle(document.querySelector(sel))[prop])"""
    page.evaluate("document.documentElement.dataset.theme = 'light'")
    light = page.evaluate(read, parts)
    page.evaluate("document.documentElement.dataset.theme = 'dark'")
    dark = page.evaluate(read, parts)
    for sel, a, b in zip(parts, light, dark):
        assert a != b, sel
    assert page.errors == []


@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("width", [390, 860, 1280])
def test_no_horizontal_scroll(page_at, theme, width):
    page = page_at("/?test&noauto", theme=theme, width=width)
    assert page.evaluate("document.documentElement.scrollWidth") <= width
