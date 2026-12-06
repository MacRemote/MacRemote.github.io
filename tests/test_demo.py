"""The playable demo: pointer, touch and keyboard paths."""

import pytest


def surface_center(page):
    box = page.locator("[data-part=surface]").bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def slide_index(page):
    return page.evaluate("window.__mrDemo.scene.index")


def laser_center(page):
    box = page.locator("[data-part=laser]").bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def test_tap_changes_slide(page_at):
    page = page_at("/?test&noauto")
    start = slide_index(page)
    x, y = surface_center(page)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.up()
    page.wait_for_timeout(100)
    assert slide_index(page) == start + 1
    page.wait_for_timeout(100)
    assert page.locator("[data-part=live]").inner_text() == "Next slide"
    assert page.errors == []


def test_hold_shows_laser_and_follows_slow_moves(page_at):
    page = page_at("/?test&noauto")
    page.evaluate("window.__mrDemo.scene.clear()")
    x, y = surface_center(page)
    page.mouse.move(x, y)
    page.mouse.down()
    page.wait_for_timeout(400)
    assert page.locator("[data-part=laser]").is_visible()
    before = laser_center(page)
    # Aim toward the top left of the Mac at about 150 px/s: aiming, not a flick.
    for _ in range(40):
        x, y = x - 6, y - 3
        page.mouse.move(x, y)
        page.wait_for_timeout(30)
    after = laser_center(page)
    assert after[0] < before[0] - 40
    assert page.evaluate("window.__mrDemo.engine.tool") == "laser"
    page.mouse.up()
    page.wait_for_timeout(250)
    assert not page.locator("[data-part=laser]").is_visible()


def test_flick_up_spotlight_keeps_aim(page_at):
    page = page_at("/?test&noauto")
    x, y = surface_center(page)
    page.mouse.move(x, y)
    page.mouse.down()
    page.wait_for_timeout(400)
    aim = page.evaluate("[window.__mrDemo.scene.u, window.__mrDemo.scene.v]")
    for _ in range(6):
        y -= 25
        page.mouse.move(x, y)
        page.wait_for_timeout(12)
    page.wait_for_timeout(250)
    assert page.locator("[data-part=spot]").is_visible()
    after = page.evaluate("[window.__mrDemo.scene.u, window.__mrDemo.scene.v]")
    assert abs(after[0] - aim[0]) < 0.02 and abs(after[1] - aim[1]) < 0.02


def gesture(page, x, y, distance=300):
    """Scroll by touch from (x, y) and return scrollY."""
    cdp = page.context.new_cdp_session(page)
    cdp.send(
        "Input.synthesizeScrollGesture",
        {"x": x, "y": y, "yDistance": -distance, "gestureSourceType": "touch", "speed": 800},
    )
    page.wait_for_timeout(600)
    return page.evaluate("scrollY")


@pytest.fixture
def touch_scroll(page_at):
    """Touch scroll on the page, with snap off, so that the result shows touch-action alone.

    Synthetic touch scrolls do nothing in headless Chromium on Linux (CI), even on a plain tall
    page. A control page checks that first; without it, the tests skip, and
    test_only_the_phone_screen_blocks_touch_scrolling still covers the rule there."""
    control = page_at("/404.html", width=390, height=844, touch=True)
    control.evaluate("document.body.style.minHeight = '5000px'")
    if gesture(control, 195, 500) == 0:
        pytest.skip("synthetic touch scrolls do not work in this browser")

    def scroll(page, x, y):
        page.evaluate("document.documentElement.style.scrollSnapType = 'none'")
        return gesture(page, x, y)

    return scroll


def test_touch_outside_phone_scrolls_page(page_at, touch_scroll):
    page = page_at("/?test&noauto", width=390, height=844, touch=True)
    box = page.locator(".mr-mac").bounding_box()
    assert touch_scroll(page, box["x"] + box["width"] / 2, box["y"] + box["height"] / 2) >= 150


def test_touch_on_phone_screen_does_not_scroll(page_at, touch_scroll):
    page = page_at("/?test&noauto", width=390, height=844, touch=True)
    page.locator("[data-part=surface]").scroll_into_view_if_needed()
    start = page.evaluate("scrollY")
    box = page.locator("[data-part=surface]").bounding_box()
    end = touch_scroll(page, box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    assert abs(end - start) < 30


def test_only_the_phone_screen_blocks_touch_scrolling(page_at):
    # touch-action applies from the touched element up to the root: every part around the phone
    # screen, and each of its ancestors, must allow panning.
    page = page_at("/?test&noauto", width=390, height=844, touch=True)
    actions = page.evaluate(
        """sels => Object.fromEntries(sels.map(sel => {
             const seen = [];
             for (let e = document.querySelector(sel); e; e = e.parentElement)
               seen.push(getComputedStyle(e).touchAction);
             return [sel, seen];
           }))""",
        [
            ".mr-hero__copy h1",
            ".mr-mac",
            ".mr-phone__body",
            "[data-part=timer]",
            "[data-part=ping]",
            "#demo-caption",
            "[data-part=surface]",
        ],
    )
    for sel, chain in actions.items():
        if sel == "[data-part=surface]":
            assert chain[0] == "none" and set(chain[1:]) == {"auto"}, chain
        else:
            assert set(chain) == {"auto"}, (sel, chain)


def test_keyboard_path(page_at):
    page = page_at("/?test&noauto")
    start = slide_index(page)
    page.locator("#demo").focus()
    page.keyboard.press("ArrowRight")
    assert slide_index(page) == start + 1
    page.keyboard.press("ArrowLeft")
    assert slide_index(page) == start
    page.keyboard.down("l")
    assert page.locator("[data-part=laser]").is_visible()
    page.keyboard.up("l")


def hold_at_center(page):
    page.evaluate("window.__mrDemo.scene.clear()")
    x, y = surface_center(page)
    page.mouse.move(x, y)
    page.mouse.down()
    page.wait_for_timeout(400)
    return x, y


def aim_now(page):
    return page.evaluate("[window.__mrDemo.scene.u, window.__mrDemo.scene.v]")


def test_aim_holds_still_during_a_flick(page_at):
    # The flick is the thumb: the laser must not dart up and back while the flick is read.
    page = page_at("/?test&noauto")
    x, y = hold_at_center(page)
    start = aim_now(page)
    worst = 0
    for _ in range(6):
        y -= 25
        page.mouse.move(x, y)
        worst = max(worst, abs(aim_now(page)[1] - start[1]))
        page.wait_for_timeout(12)
    assert worst < 0.02, worst


def test_slow_aim_after_a_flick_keeps_the_tool(page_at):
    # Flick up for the spotlight, then aim it at once: the tool stays and the aim moves.
    page = page_at("/?test&noauto")
    x, y = hold_at_center(page)
    for _ in range(6):
        y -= 25
        page.mouse.move(x, y)
        page.wait_for_timeout(12)
    before = aim_now(page)
    for _ in range(30):  # about 130 px/s, up
        y -= 4
        page.mouse.move(x, y)
        page.wait_for_timeout(30)
    tool = page.evaluate("[window.__mrDemo.engine.tool, window.__mrDemo.engine.locked]")
    assert tool == ["spotlight", False]
    assert aim_now(page)[1] < before[1] - 0.05
    page.mouse.up()


def test_reduced_motion_first_tap_clears_the_still_laser(page_at):
    page = page_at("/?test", reduced=True)
    assert page.locator("[data-part=laser]").is_visible()
    x, y = surface_center(page)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.up()
    page.wait_for_timeout(300)
    assert not page.locator("[data-part=laser]").is_visible()


def test_keyboard_lock_survives_releasing_the_laser_key(page_at):
    # Hold L, press S to lock the spotlight, release L: the spotlight stays on, locked.
    page = page_at("/?test&noauto")
    page.evaluate("window.__mrDemo.scene.clear()")
    page.locator("#demo").focus()
    page.keyboard.down("l")
    page.keyboard.press("s")
    page.keyboard.up("l")
    page.wait_for_timeout(300)
    assert page.evaluate("window.__mrDemo.engine.locked") is True
    assert page.locator("[data-part=spot]").is_visible()
    # Arrows aim the locked spotlight; S unlocks it.
    page.keyboard.press("s")
    page.wait_for_timeout(300)
    assert page.evaluate("window.__mrDemo.engine.locked") is False
    assert not page.locator("[data-part=spot]").is_visible()


def test_aim_reads_layout_once_not_every_frame(page_at):
    page = page_at("/?test&noauto")
    reads = page.evaluate(
        """() => {
          let n = 0;
          const orig = Element.prototype.getBoundingClientRect;
          Element.prototype.getBoundingClientRect = function () { n++; return orig.call(this); };
          const s = window.__mrDemo.scene;
          for (let i = 0; i < 50; i++) s.aim(0.3 + i * 0.005, 0.4);
          Element.prototype.getBoundingClientRect = orig;
          return n;
        }"""
    )
    assert reads <= 6, reads
