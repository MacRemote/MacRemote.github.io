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
