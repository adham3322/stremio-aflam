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
- `collect.py`: reads those channels through the YouTube Data API.
- `build.py`: sorts them, leaves out what is private, blocked in Egypt or not playable in other apps, and writes `docs/`.
- `posters.py`: draws the posters, because the Stremio phone app shows no titles. Fonts in `fonts/` are under the SIL Open Font Licence.
- `site-src/`: the search page and the updater addon and page.

`.github/workflows/refresh.yml` runs both scripts every Sunday. If far fewer titles come back than last time, it stops and leaves the published list as it is.

## The YouTube key

The refresh needs a free YouTube Data API key. Without one it does nothing.

1. In the [Google Cloud console](https://console.cloud.google.com/), make a project and enable **YouTube Data API v3**.
2. Under **Credentials**, create an API key and restrict it to YouTube Data API v3.
3. In this repository, open **Settings > Secrets and variables > Actions**, choose **New repository secret**, name it `YOUTUBE_API_KEY` and paste the key. Never put the key in a file here: this repository is public.
4. Open **Actions > Refresh the film list > Run workflow** for a first run.

One refresh uses about 6,300 of the 10,000 free units a day, so run it once a day at most. Keep it running at least monthly, because YouTube does not allow API data to be kept longer than 30 days without a refresh.

This project uses YouTube API Services. By using it you agree to the [YouTube Terms of Service](https://www.youtube.com/t/terms). See also the [Google Privacy Policy](https://policies.google.com/privacy).
