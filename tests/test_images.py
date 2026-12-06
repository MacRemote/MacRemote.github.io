"""The README banners and the promo poster: sizes, noindex, and QR codes that decode."""

import shutil
import subprocess

import pytest
from test_seo import ROOT, content, parse, png_size

IMAGES = {
    "assets/readme/banner-dark.png": (1280, 400),
    "assets/readme/banner-light.png": (1280, 400),
    "assets/promo/poster.png": (1440, 2400),
}


@pytest.mark.parametrize("path,size", IMAGES.items())
def test_image_size(path, size):
    assert png_size(ROOT / path) == size


@pytest.mark.parametrize("name", ["banner.html", "poster.html"])
def test_render_pages_are_noindex(name):
    assert "noindex" in content(parse(name), "robots")


@pytest.mark.skipif(not shutil.which("zbarimg"), reason="zbarimg is not installed")
def test_poster_qr_codes_decode():
    out = subprocess.run(
        ["zbarimg", "--quiet", "--raw", str(ROOT / "assets/promo/poster.png")],
        capture_output=True,
        text=True,
    ).stdout.split()
    assert sorted(out) == ["https://github.com/MacRemote/MacRemote", "https://macremote.github.io/"]
