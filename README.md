<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/banner-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="assets/readme/banner-light.png" />
  <img alt="MacRemote: your iPhone as a presenter remote for your Mac" src="assets/readme/banner-light.png" />
</picture>

This repository is the source of the MacRemote website, **[macremote.github.io](https://macremote.github.io/)**.
The app is in [MacRemote/MacRemote](https://github.com/MacRemote/MacRemote).

The site is one static page. The hero has a live demo: a drawn iPhone controls a drawn Mac. Tap,
swipe, hold and flick on the phone screen, and the slides, the laser and the spotlight respond.
Feature panels follow the hero. The page uses [facet](https://shengtuo.me/facet/) for its layout,
and it follows the light or dark theme of the system.

## Requirements

- macOS with [Homebrew](https://brew.sh/)
- [uv](https://docs.astral.sh/uv/) for the Python tools
- [Node.js](https://nodejs.org/) for the gesture unit tests (`brew bundle` installs it)

## Commands

The `justfile` holds all commands. Install the tools first:

```sh
brew bundle
just bootstrap
```

| Command       | What it does                                                           |
| ------------- | ---------------------------------------------------------------------- |
| `just serve`  | Serve the site at `http://localhost:8000`.                             |
| `just test`   | Run the gesture unit tests (Node) and the browser checks (Playwright). |
| `just check`  | Check the formatting.                                                  |
| `just fmt`    | Format the files.                                                      |
| `just marks`  | Draw the wordmark, the icon and the favicon again.                     |
| `just card`   | Render the share card, `card.png`.                                     |
| `just banner` | Render the README banners in `assets/readme/`.                         |
| `just poster` | Render the promo poster, `assets/promo/poster.png`.                    |

## How the images are made

The share card, the banners and the poster are HTML pages (`card.html`, `banner.html` and
`poster.html`). Each page copies the demo scene from `index.html`. A script opens the page in
Chromium and saves a screenshot. To change an image, edit its page or its script. Do not edit the
PNG files.

<p align="center">
  <img src="assets/promo/poster.png" width="420" alt="The MacRemote poster: the wordmark, the demo scene, the gestures and QR codes for the source and the website" />
</p>

## License

The site is under the [MIT License](LICENSE). Kode Mono is under the SIL Open Font License
(`assets/fonts/OFL.txt`).
