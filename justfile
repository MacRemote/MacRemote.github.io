set shell := ["bash", "-euo", "pipefail", "-c"]

prettier_globs := '"**/*.{css,js,mjs,html,md,json,yml,yaml}"'

# List recipes
default:
    @just --list

# Install tooling and the Python environment
bootstrap:
    brew bundle
    uv sync
    uv run playwright install chromium

# Serve the site at http://localhost:8000
serve port="8000":
    uv run python -m http.server {{ port }}

# Format everything, or only the given files
fmt *files:
    #!/usr/bin/env bash
    set -euo pipefail
    if [[ -n "{{ files }}" ]]; then
        prettier --write --ignore-unknown {{ files }}
    else
        prettier --write {{ prettier_globs }}
        just --fmt --unstable
    fi

# Check formatting without changing files
check:
    prettier --check {{ prettier_globs }}
    just --fmt --check --unstable

# Run the unit tests and the browser checks
test:
    node --test "tests/js/*.test.mjs"
    uv run pytest -q

# Redraw the wordmark, the icon and the favicon, and refresh their inline copies
marks:
    uv run scripts/marks.py

# Rebuild the Kode Mono subset (network: fetches the font license)
fonts:
    uv run scripts/fonts.py

# Render the share card (card.png) from card.html
card:
    uv run scripts/card.py

# Render the README banners (assets/readme/) from banner.html
banner:
    uv run scripts/banner.py

# Render the promo poster (assets/promo/poster.png) from poster.html
poster:
    uv run scripts/poster.py
