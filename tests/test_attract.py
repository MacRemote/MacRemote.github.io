"""The attract loop: it plays by itself, gives way to the visitor, and stays polite."""


def state(page, expr):
    return page.evaluate(f"window.__mrDemo.attract.{expr}")


def test_autoplay_advances_slides(page_at):
    page = page_at("/?test")
    start = page.evaluate("window.__mrDemo.scene.index")
    seen = {start}
    for _ in range(20):
        page.wait_for_timeout(200)
        seen.add(page.evaluate("window.__mrDemo.scene.index"))
    assert len(seen) > 1
    assert page.locator("[data-mr-attract-toggle]").is_visible()
    assert page.errors == []


def test_input_stops_attract_and_clears(page_at):
    page = page_at("/?test")
    page.wait_for_function("window.__mrDemo.attract.stepName === 'aim'", timeout=8000)
    assert page.locator("[data-part=laser]").is_visible()
    box = page.locator("[data-part=surface]").bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.wait_for_timeout(250)  # the laser fade
    assert state(page, "running") is False
    assert not page.locator("[data-part=laser]").is_visible()
    assert page.locator("[data-part=ghost]").is_hidden()
    page.mouse.up()


def test_resumes_after_idle(page_at):
    page = page_at("/?test")
    page.locator("#demo").focus()
    page.keyboard.press("ArrowRight")
    assert state(page, "running") is False
    page.wait_for_timeout(8600)
    assert state(page, "running") is True


def test_pauses_offscreen_without_burst(page_at):
    page = page_at("/?test", height=700)
    page.wait_for_timeout(500)
    page.evaluate("window.scrollTo(0, document.querySelector('#cover').offsetHeight + 200)")
    # Snap may land exactly on the first panel: the hero is then just out of view.
    assert page.evaluate("scrollY") >= page.evaluate("document.querySelector('#cover').offsetHeight")
    page.wait_for_timeout(200)
    before = state(page, "stepIndex")
    page.wait_for_timeout(3000)
    assert state(page, "stepIndex") == before
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(300)
    assert state(page, "stepIndex") - before <= 1


def test_user_pause_sticks(page_at):
    page = page_at("/?test")
    page.locator("[data-mr-attract-toggle]").click()
    assert page.locator("[data-mr-attract-toggle]").inner_text() == "Play"
    before = state(page, "stepIndex")
    page.wait_for_timeout(1500)
    assert state(page, "stepIndex") == before


def test_reduced_motion_never_plays(page_at):
    page = page_at("/?test", reduced=True)
    page.wait_for_timeout(2500)
    assert page.evaluate("window.__mrDemo.scene.index") == 1
    assert page.locator("[data-part=laser]").is_visible()
    assert page.locator("[data-mr-attract-toggle]").is_hidden()


def test_unhandled_keys_do_not_stop_the_loop(page_at):
    page = page_at("/?test")
    page.locator("#demo").focus()
    page.keyboard.press("Shift")
    page.keyboard.press("Tab")
    page.wait_for_timeout(100)
    assert state(page, "running") is True


def test_pause_button_says_its_action_once(page_at):
    # The label alone tells the state (Pause / Play); aria-pressed would say it twice.
    page = page_at("/?test")
    toggle = page.locator("[data-mr-attract-toggle]")
    assert toggle.get_attribute("aria-pressed") is None
    toggle.click()
    assert toggle.inner_text() == "Play"
    assert toggle.get_attribute("aria-pressed") is None
