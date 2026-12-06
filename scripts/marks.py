"""Draw the MacRemote marks as SVG: the wordmark and the Laser ring icon.

uv run scripts/marks.py   (or `just marks`)

The geometry is a port of the app's MarkGeometry.swift and MarkRenderer.swift
(MacRemote/Packages/MacRemoteKit/Sources/MacRemoteDesign/). Keep the numbers in step with them.

It writes assets/img/wordmark.svg, assets/img/icon.svg and favicon.svg, and it refreshes the
inline copies in the HTML files between `<!-- mark:NAME:PREFIX -->` and `<!-- /mark -->`. Inline
copies take their colors from the page (--mr-quiet for frame strokes, --mr-accent for detail
strokes), so they follow the page theme. Each inline copy has its own id prefix for its mask.
"""

import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

W, H, GAP, PAD = 64, 72, 18, 8
TEXT = "MACREMOTE"
LASER = "#FF3B3B"
# Fallback colors for standalone files: the app's accent quiet step and accent (dark, light).
COLORS = {
    "dark": ("oklch(0.6 0.065 205)", "oklch(0.76 0.06 205)"),
    "light": ("oklch(0.64 0.06 205)", "oklch(0.52 0.07 205)"),
}


def f(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def line(*points):
    return "M" + " L".join(f"{f(x)} {f(y)}" for x, y in points)


def frame(a, b):
    return ("double", line(a, b))


def detail(*points):
    return ("single", line(*points), points[0], points[-1])


def letter(c: str):
    w, h = W, W / 2
    if c == "M":
        return [
            frame((0, 72), (0, 0)),
            frame((w, 72), (w, 0)),
            detail((w * 0.27, 10), (h, 34), (w * 0.73, 10)),
        ]
    if c == "A":
        top, left, peak, bar_y = 6, 2, h - 5, 46
        bar_x = left + (peak - left) * (72 - bar_y) / (72 - top)
        return [
            frame((left, 72), (peak, top)),
            frame((w - peak, top), (w - left, 72)),
            detail((bar_x + 9, bar_y), (w - bar_x - 9, bar_y)),
        ]
    if c == "C":
        d = (
            f"M{f(w - 2)} 2 L18 2 Q2 2 2 18 L2 54 Q2 70 18 70 L{f(w - 2)} 70"
        )
        return [("double", d)]
    if c == "R":
        bowl = f"M14 0 L{f(w - 16)} 0 Q{f(w)} 0 {f(w)} 16 L{f(w)} 20 Q{f(w)} 36 {f(w - 16)} 36 L14 36"
        return [
            frame((0, 72), (0, 0)),
            ("single", bowl, (14, 0), (14, 36)),
            frame((w - 18, 48), (w - 2, 72)),
        ]
    if c == "E":
        return [
            frame((0, 0), (0, 72)),
            detail((14, 0), (w, 0)),
            detail((14, 36), (w - 8, 36)),
            detail((14, 72), (w, 72)),
        ]
    if c == "O":
        d = (
            f"M{f(h + 4)} 0 L{f(w - 16)} 0 Q{f(w)} 0 {f(w)} 16 L{f(w)} 56 Q{f(w)} 72 {f(w - 16)} 72"
            " L16 72 Q0 72 0 56 L0 16 Q0 0 16 0"
        )
        return [("double", d)]
    if c == "T":
        return [detail((0, 0), (w, 0)), frame((h, 14), (h, 72))]
    return []


def laser_ring():
    cx = cy = 36
    r = 28

    def at(deg):
        a = math.radians(deg)
        return cx + r * math.cos(a), cy + r * math.sin(a)

    # SwiftUI arc from -20° to 290°, increasing angle (clockwise on a y-down screen): 310°.
    (sx, sy), (ex, ey) = at(-20), at(290)
    ring = f"M{f(sx)} {f(sy)} A{r} {r} 0 1 1 {f(ex)} {f(ey)}"
    return [("double", ring), detail((50, 22), (64, 8))]


def translate(d: str, dx: float) -> str:
    """Shift every x coordinate of a path made of M, L, Q commands (absolute)."""
    out = []
    for cmd, args in re.findall(r"([MLQ])([^MLQ]*)", d):
        nums = [float(n) for n in args.split()]
        moved = [f(n + dx) if i % 2 == 0 else f(n) for i, n in enumerate(nums)]
        out.append(cmd + " ".join(moved))
    return " ".join(out)


def strokes_svg(strokes, lines, prefix, box):
    """SVG elements for strokes. A double stroke is a wide stroke with a narrower one cut out."""
    line_w, offset, dot = lines
    x, y, bw, bh = box
    cut = [s[1] for s in strokes if s[0] == "double"]
    parts = [
        f'<mask id="{prefix}-cut" maskUnits="userSpaceOnUse" x="{f(x)}" y="{f(y)}"'
        f' width="{f(bw)}" height="{f(bh)}">',
        f'<rect x="{f(x)}" y="{f(y)}" width="{f(bw)}" height="{f(bh)}" fill="#fff"/>',
        *(
            f'<path d="{d}" fill="none" stroke="#000" stroke-width="{f(2 * offset - line_w)}"'
            ' stroke-linejoin="round"/>'
            for d in cut
        ),
        "</mask>",
    ]
    for s in strokes:
        if s[0] == "double":
            parts.append(
                f'<path class="mr-frame" d="{s[1]}" fill="none" stroke-width="{f(2 * offset + line_w)}"'
                f' stroke-linejoin="round" mask="url(#{prefix}-cut)"/>'
            )
        else:
            _, d, (ax, ay), (bx, by) = s
            parts.append(
                f'<path class="mr-detail" d="{d}" fill="none" stroke-width="{f(line_w)}"'
                ' stroke-linecap="round" stroke-linejoin="round"/>'
            )
            for px, py in ((ax, ay), (bx, by)):
                parts.append(f'<circle class="mr-dot" cx="{f(px)}" cy="{f(py)}" r="{f(dot)}"/>')
    return parts


def wordmark_strokes():
    strokes = []
    for i, c in enumerate(TEXT):
        dx = i * (W + GAP)
        for s in letter(c):
            if s[0] == "double":
                strokes.append(("double", translate(s[1], dx)))
            else:
                _, d, (ax, ay), (bx, by) = s
                strokes.append(("single", translate(d, dx), (ax + dx, ay), (bx + dx, by)))
    return strokes


WORD_W = len(TEXT) * W + (len(TEXT) - 1) * GAP
WORD_BOX = (-PAD, -PAD, WORD_W + 2 * PAD, H + 2 * PAD)
ICON_BOX = (-PAD, -PAD, 72 + 2 * PAD, 72 + 2 * PAD)


def style(standalone: bool) -> str:
    if not standalone:
        return ""
    (dq, da), (lq, la) = COLORS["dark"], COLORS["light"]
    return (
        "<style>"
        f".mr-frame{{stroke:{dq}}}.mr-detail{{stroke:{da}}}.mr-dot,.mr-center{{fill:{da}}}"
        "@media (prefers-color-scheme: light){"
        f".mr-frame{{stroke:{lq}}}.mr-detail{{stroke:{la}}}.mr-dot,.mr-center{{fill:{la}}}"
        "}</style>"
    )


def svg_open(box, cls, label):
    x, y, w, h = box
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" class="{cls}" viewBox="{f(x)} {f(y)} {f(w)} {f(h)}"'
        f' role="img" aria-label="{label}">'
    )


def wordmark(prefix="wm", standalone=False, bold=False) -> str:
    """The wordmark. `bold` uses the app's small-size line weights (MarkStyle.monochrome)."""
    lines = (5.5, 6.5, 6) if bold else (2.8, 3.5, 4.2)
    pad = 11 if bold else PAD
    box = (-pad, -pad, WORD_W + 2 * pad, H + 2 * pad)
    parts = [svg_open(box, "mr-wordmark", "MacRemote"), style(standalone)]
    parts += strokes_svg(wordmark_strokes(), lines, prefix, box)
    return "".join(parts) + "</svg>"


def icon(prefix="ic", standalone=False, glow=False) -> str:
    parts = [svg_open(ICON_BOX, "mr-icon", "MacRemote"), style(standalone)]
    center_r = 7.5
    if glow:
        g = center_r * 2.6
        parts.append(
            f'<radialGradient id="{prefix}-glow"><stop offset="0" stop-color="{LASER}" stop-opacity=".75"/>'
            f'<stop offset=".4" stop-color="{LASER}" stop-opacity=".35"/>'
            f'<stop offset="1" stop-color="{LASER}" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="{prefix}-hot"><stop offset="0" stop-color="#ffd9d1"/>'
            f'<stop offset=".75" stop-color="{LASER}"/></radialGradient>'
            f'<circle cx="36" cy="36" r="{f(g)}" fill="url(#{prefix}-glow)"/>'
        )
    parts += strokes_svg(laser_ring(), (2.6, 3.8, 4), prefix, ICON_BOX)
    fill = f' fill="url(#{prefix}-hot)"' if glow else ""
    cls = "mr-laser-dot" if glow else "mr-center"
    parts.append(f'<circle class="{cls}" cx="36" cy="36" r="{f(center_r)}"{fill}/>')
    return "".join(parts) + "</svg>"


INLINE = re.compile(
    r"(<!-- mark:(wordmark|wordmark-bold|icon|laser):([a-z0-9-]+) -->)(.*?)(<!-- /mark -->)", re.S
)


def inline(kind: str, prefix: str) -> str:
    # The id prefix names the place and the kind, so that two marks in one place (the nav's icon
    # and wordmark) never share a mask id.
    if kind.startswith("wordmark"):
        return wordmark(f"{prefix}-wm", bold=kind == "wordmark-bold")
    return icon(f"{prefix}-ic", glow=kind == "laser")


def refresh_html() -> list[Path]:
    changed = []
    for path in sorted(ROOT.glob("*.html")):
        text = path.read_text()
        new = INLINE.sub(lambda m: m[1] + inline(m[2], m[3]) + m[5], text)
        if new != text:
            path.write_text(new)
            changed.append(path)
    return changed


def main() -> None:
    img = ROOT / "assets" / "img"
    img.mkdir(parents=True, exist_ok=True)
    (img / "wordmark.svg").write_text(wordmark(standalone=True) + "\n")
    (img / "icon.svg").write_text(icon(standalone=True) + "\n")
    (ROOT / "favicon.svg").write_text(icon("fav", standalone=True, glow=True) + "\n")
    for path in refresh_html():
        print(f"refreshed {path.name}", file=sys.stderr)


if __name__ == "__main__":
    main()
