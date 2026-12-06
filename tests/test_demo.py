"""The playable demo: pointer, touch and keyboard paths."""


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


def test_touch_outside_phone_scrolls_page(page_at):
    page = page_at("/?test&noauto", width=390, height=844, touch=True)
    box = page.locator(".mr-mac").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    cdp = page.context.new_cdp_session(page)
    cdp.send(
        "Input.synthesizeScrollGesture",
        {"x": x, "y": y, "yDistance": -300, "gestureSourceType": "touch", "speed": 800},
    )
    page.wait_for_timeout(300)
    assert page.evaluate("scrollY") > 0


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
