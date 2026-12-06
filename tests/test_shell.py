def test_shell_loads_facet_and_ga4(page_at):
    page = page_at("/")
    html = page.locator("html")
    assert html.get_attribute("data-accent") == "teal"
    assert html.get_attribute("data-f-ga4") == "G-L5R9EMG1KG"
    assert "Geist" in page.evaluate("getComputedStyle(document.body).fontFamily")
    assert page.errors == []
