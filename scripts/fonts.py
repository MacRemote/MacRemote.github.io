"""Build the Kode Mono subset, assets/fonts/kode-mono-latin.woff2, and its license.

uv run scripts/fonts.py   (or `just fonts`)

The source is the TTF that the apps bundle. The width and roundness axes are pinned to their
defaults; the weight axis stays variable. The subset keeps Basic Latin and the few symbols the
page's status text uses.
"""

import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT.parent / "MacRemote/Packages/MacRemoteKit/Sources/MacRemoteDesign/Resources/KodeMono.ttf"
)
OUT = ROOT / "assets" / "fonts"
OFL_URL = "https://raw.githubusercontent.com/isaozler/kode-mono/main/OFL.txt"
# Basic Latin, the middle dot, the times sign, the minus sign, the ellipsis, the bullet and arrows.
# tests/test_assets.py checks that every character the page draws in Kode Mono is here.
UNICODES = [
    *range(0x20, 0x7F),
    *(0xB7, 0xD7, 0x2212, 0x2026, 0x2022),
    *(0x2190, 0x2191, 0x2192, 0x2193),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    font = TTFont(SOURCE, lazy=False)
    options = subset.Options()
    options.flavor = "woff2"
    options.layout_features = ["*"]
    options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    sub = subset.Subsetter(options)
    sub.populate(unicodes=UNICODES)
    sub.subset(font)
    axes = {a.axisTag: a.defaultValue for a in font["fvar"].axes if a.axisTag != "wght"}
    font = instancer.instantiateVariableFont(font, axes)
    font.flavor = "woff2"
    font.save(OUT / "kode-mono-latin.woff2")
    with urllib.request.urlopen(OFL_URL, timeout=30) as r:
        (OUT / "OFL.txt").write_bytes(r.read())


if __name__ == "__main__":
    main()
