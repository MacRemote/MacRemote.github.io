"""Render the 1280x400 README banners, assets/readme/banner-dark.png and banner-light.png, from
banner.html.

uv run scripts/banner.py   (or `just banner`)
"""

from render import ROOT, render

if __name__ == "__main__":
    out = ROOT / "assets" / "readme"
    render(
        "banner.html",
        [("dark", out / "banner-dark.png"), ("light", out / "banner-light.png")],
        1280,
        400,
    )
