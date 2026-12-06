"""Render the 1200x630 share card, card.png, from card.html in the dark theme.

uv run scripts/card.py   (or `just card`)
"""

from render import ROOT, render

if __name__ == "__main__":
    render("card.html", [("dark", ROOT / "card.png")], 1200, 630)
