# stremio-aflam

Two Stremio addons, both served from GitHub Pages:

1. **أفلام ومسلسلات عربية**: a Stremio addon listing full Arabic films, plays, series and kids' shows from the official YouTube channels of their producers and TV stations. It stores titles and YouTube links only. Videos play from YouTube.
   Address: `https://adham3322.github.io/stremio-aflam/manifest.json`
2. **Addon Updater**: a small addon whose gear button opens a page that checks every installed Stremio addon and updates the ones that changed.
   Address: `https://adham3322.github.io/stremio-aflam/updater/manifest.json`
   Page: `https://adham3322.github.io/stremio-aflam/updater/configure/`

## How it is built

- `channels.json`: the channels to read.
- `names.json`: hand corrections to titles, and titles to leave out.
- `collect.py`: reads the public listings of those channels.
- `build.py`: sorts them, checks that they are public and playable in other apps, and writes `docs/`.
- `posters.py`: draws the posters, because the Stremio phone app shows no titles. Fonts in `fonts/` are under the SIL Open Font Licence.
- `site-src/`: the search page and the updater addon and page.

`.github/workflows/refresh.yml` runs both scripts every Sunday. If far fewer titles come back than last time, it stops and leaves the published list as it is.
