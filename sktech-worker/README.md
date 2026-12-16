# sktech-worker

Fetched via Cloudflare MCP (`cloudflare-colfrazier1973`) and updated/deployed.

## Versions

- Original deployed: v89 `d271e069-b409-4bb2-b129-3af675378fc1` (2026-10-31)
  - Saved as `index.v89-original.js`
  - Base was `https://kk001-a17.pages.dev/` (now HTTP 404 upstream, live `/health` was `degraded`, `/events`+`/providers` 500)
- Patched + deployed: v106 `e1597798-2cd9-4ab7-b1f1-7720a8b81ee5`
  - Saved as `index.v106.js`
  - Deployment `7faba3d9-77ca-49fd-a05b-aac62e22be3c` at 100%
  - Preview: https://e1597798-sktech-worker.colfrazier1973.workers.dev/
  - Live: https://sktech-worker.colfrazier1973.workers.dev/
- UI enhanced + deployed: v107 `b9f9a268-2192-43c1-bcb2-c781377822d1`
  - Saved as `index.js` (current deployed code)
  - Deployment `7543b94e-e181-45d3-948a-b7cd96278770` at 100%
  - Preview: https://b9f9a268-sktech-worker.colfrazier1973.workers.dev/

## SKTech info applied

- Base URL: `https://newinssm.store/` (code `API_BASE`, and `API_BASE` plain-text binding — the binding overrides the hardcoded value at runtime, so both were changed)
- User-Agent: `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36` (already present)
- Endpoints: `/events.txt`, `/categories.txt` (already used via `fetchDecrypted`)
- V25 secrets/IV: added (`sktechV25Decrypt`, adapted to this worker's helpers with a bytes-returning AES helper)
- V23 key/IV: kept as in v89 (`V23_KEY`/`V23_IV`, already present)
- Legacy/fallback: kept (hex constants decode to the supplied legacy key/IV, already present)
- Decrypt order in `sktechDecrypt`: Legacy -> V25 -> V23, accepting only results starting with `{`, `[` or `#`, falling back to the legacy result. Verified locally that current `newinssm.store` payloads decrypt via Legacy; V25/V23 are fallbacks for other payload variants.
- ASSETS binding dropped on v106: Cloudflare rejects an assets binding without uploaded assets (`Cannot use an assets binding without assets`), and v89 had no asset modules. The code already falls back to the generated dashboard when `env.ASSETS` is absent.

## Verified (preview and live)

- `/health` -> `healthy`, `81 events loaded`
- `/events` -> 81
- `/providers` -> 104
- `/channels/pro/...txt` sample -> streams OK
- `/events?format=m3u`, `/events/with-streams`, `/kids`, `/raw`, `/` -> 200
- Local Node test of patched `index.js` also passed the same routes before upload.

## UI/UX enhancement (v107)

- Removed the separate “Live Matches & Starting Soon” showcase section, its nav link, and the LIVE NOW stat card (replaced with Categories). Live/soon badges on individual event cards remain.
- Added two synced search bars: one in the sticky header (`#searchInput`) and one prominent search in the hero. Pressing `/` focuses search, `Esc` clears it, and Enter scrolls to the schedule.
- Replaced the date/category pill rows with DaisyUI dropdown `<select>` filters (Date, Category, Stream type), each showing counts and defaulting to All.
- Added **Show All** reset buttons (filter panel, results row, hero tip, and empty-state) that clear search and reset every dropdown to All/all-stream-types.
- Fixed date filtering: `Past` previously showed everything and `Upcoming` included past events; both now compare event day numbers against today correctly.
- Added a results empty-state (“No events match…”) with a Show All button, `X of Y events` count, smooth scrolling/scroll-margin, card hover lift, and a mobile DaisyUI navigation dropdown.
- Fixed a pre-existing dashboard client-script syntax error in the Kids modal (broken nested quotes in an `onclick` string). Because a syntax error blocks the whole script block, search/filter/player handlers were not being defined in the browser. The Kids play buttons now use DOM `addEventListener`.
- Added **Online Player** buttons (stream rows + table) that open streams in BrowserPlay (`https://browserplay-tgapp.pages.dev/?url=<PIPE>`), preserving ClearKey as `?|drmScheme=clearkey&drmLicense=<kid>:<key>` and other pipe suffix params.
- Verified the user-supplied BrowserPlay example at code/manifest level: the MPD returns 200, its `default_KID` matches the supplied ClearKey KID, and BrowserPlay’s bundle parses `drmScheme` from the pipe plus the top-level `&drmLicense=` parameter into ClearKey keys. The in-app browser was not attached in this session (`browser.not_attached`), so visual playback was not screenshot-verified here.
- Verified v107 preview + live: `/` has search + dropdowns + no `live-section`, dashboard client script passes `node --check`, local DOM-stub filter tests pass, `/health` healthy, `/events` 81, `/providers` 104.

## dk05 upstream (v115, 2026-12-16)

- Fetched live worker (was degraded: `HTTP 404 for https://newinssm.store/events.txt`); local `index.js` matched deployed v114.
- Upstream changed `https://newinssm.store/` -> `https://dk05.pages.dev/` (both return 200 for `/events.txt`+`/categories.txt` on dk05; newinssm 404).
- Changed `API_BASE` in code AND the `API_BASE` plain-text binding (binding overrides code at runtime) to `https://dk05.pages.dev/`. Saved as `index.v115.js` / `index.js`.
- User-Agent, V25 secrets/IV, V23 key/IV, legacy fallback already matched the supplied values in code — unchanged.
- Verified locally (Node, worker fetch handler): `/health` healthy with `44 events loaded`, `/events` 200, `/providers` 200.
- Deployed via Cloudflare MCP (`cloudflare-colfrazier1973`): content update (tag `4ede57aa644849f2aa178671d8b6e7ea`, deployment `0e3e43b2797a47c5b807b575f1e87970`) + binding updated to dk05. Live: https://sktech-worker.colfrazier1973.workers.dev/
