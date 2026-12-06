"""Render the 1440x2400 promo poster, assets/promo/poster.png, from poster.html (dark only).

uv run scripts/poster.py   (or `just poster`)

Each `[data-qr]` tile gets a QR code for its URL, made with segno at error level H, so the icon
fits in a cleared square in the middle. The modules stay square: some decoders fail on round ones.
"""

import segno
from marks import icon
from render import ROOT, render


def qr(url: str, index: int) -> str:
    code = segno.make(url, error="h", boost_error=False)
    rows = [list(r) for r in code.matrix]
    n = len(rows)
    hole = round(n * 0.26) | 1  # an odd number of modules, so that it centers
    lo = (n - hole) // 2
    cells = "".join(
        f"M{c} {r}h1v1h-1z"
        for r in range(n)
        for c in range(n)
        if rows[r][c] and not (lo - 1 <= r <= lo + hole and lo - 1 <= c <= lo + hole)
    )
    logo = icon(f"qr{index}").replace("<svg ", '<svg width="100%" height="100%" ', 1)
    return (
        f'<svg class="qr" viewBox="0 0 {n} {n}" role="img" aria-label="{url}">'
        f'<path d="{cells}"/><svg x="{lo}" y="{lo}" width="{hole}" height="{hole}">{logo}</svg></svg>'
    )


def fill_codes(page) -> None:
    urls = page.eval_on_selector_all("[data-qr]", "els => els.map(e => e.dataset.qr)")
    for i, url in enumerate(urls):
        page.eval_on_selector(f'[data-qr="{url}"]', "(el, svg) => (el.innerHTML = svg)", qr(url, i))


if __name__ == "__main__":
    render(
        "poster.html",
        [("dark", ROOT / "assets" / "promo" / "poster.png")],
        1440,
        2400,
        prepare=fill_codes,
    )
