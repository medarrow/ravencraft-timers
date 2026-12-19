# RavenCraft raid reset timers

Countdowns and a calendar of raid resets for the RavenCraft realm, with the content phase roadmap.

- `index.html`, `phases.json`, `raven.jpg`: the site. Edit `phases.json` to change phase launch dates and contents,
  then run `python dev/schedule.py` so the publish schedule follows the new launch days.
- `.github/workflows/pages.yml`: publishes to GitHub Pages on every push to `main`, once a day,
  and every 10 minutes on the UTC day a phase launches.
  The realm API can't be read by other sites in the browser, so each run copies its current answer
  into the site as `api/resets` (`dev/build_static.py`). The page rolls reset times forward on its own,
  so countdowns stay right between copies.
- `preview-live.bat` / `preview-sample.bat`: local preview with live or saved sample data, plus a panel
  for previewing content phases 0-6 (`dev/serve.py`, `dev/overlay.js`). Needs Python 3.
- Add `?fanfare` to the page address (also on the published site) to preview the phase launch
  celebration; `?fanfare=3` shows it for phase 3. The preview doesn't change the visitor's hide setting.
- The realm can report a new phase before it really opens, so the page keeps that phase's raids
  locked until the launch time in `phases.json`.

GitHub turns off scheduled workflows after 60 days without commits to the repository;
re-enable it from the Actions tab if the data copy stops updating.
