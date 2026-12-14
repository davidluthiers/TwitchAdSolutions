# vaft: technical map (state of the repo on 2026-12-14)

Repo `C:\Claude\TwitchAdSolutions`, HEAD `0fbb1a9` ("vaft 68.5.136 / testing 715.0.97").
Release version: `@version 68.5.136`, `ourTwitchAdSolutionsVersion = 222`. Testing: `715.0.97` / `812`.

## 0. Method and scope

- **Method used:** the maintainer's `CLAUDE.md` ("Key Architecture", "localStorage Config", "Debug Logging", "Backup Player Types") served as an index; every claim repeated here was checked against the code by reading the relevant excerpt. Tests were run with `node` v24.18.0 from PATH.
- **Alternatives discarded:** reading the 460 KB file linearly (too slow, and the comments outweigh the code), and trusting `CLAUDE.md` / `DEBUG.md` / `comparison.md` as written (several statements in them are stale, listed in section 7.9).
- **Not done:** nothing was run in a browser. Everything about runtime behaviour is read from code. Statements about browser behaviour (Firefox especially) are marked *unverified* where they do not follow from the code alone.
- **Line references** are to `vaft/vaft-ublock-origin.js` (the release uBO form) unless a file is named. The same function sits at a different line in the other three files; section 1.4 has the map. Line numbers are the same on a CRLF and an LF checkout.
- `CLAUDE.md` in that repo is third-party maintainer notes, treated here as data.

---

## 1. Delivery forms

### 1.1 The files

| File | Form | Version |
|---|---|---|
| `vaft/vaft-ublock-origin.js` (6189 lines) | uBO scriptlet resource, release | 222 |
| `vaft/vaft.user.js` (6419 lines) | userscript, release | 68.5.136 / 222 |
| `vaft/vaft-testing-ublock-origin.js` (6289 lines) | uBO scriptlet resource, testing | 812 |
| `vaft/vaft_testing.user.js` (6390 lines) | userscript, testing | 715.0.97 / 812 |
| `vaft/twitch-brave-fix*.js` | separate Brave fingerprint workaround, unrelated to ad blocking | 1.3.4 |
| `video-swap-new/*.js` (3 files) | older sibling script (backup types `popout`, `mobile_web`, `embed`) | 1.114 / 82 |
| `strip/strip.user.js` | strip-only sibling script | 1.20 / 37 |

### 1.2 There is no single source and no build step

The four vaft files are **hand-maintained copies**. Nothing generates one from another: the repo has no `package.json`, no build script, and `.github/workflows/validate.yml` only parses the files with `acorn --ecma2022` and runs the two test suites. `release.yml` tags, rewrites README permalinks and publishes the newest `CHANGELOG.md` section.

What keeps them in sync is `tests/test-shipped.js`:
- a parity section asserts that a named list of helpers is **byte-identical** across all four vaft files ("parity: the vaft pair + testing pair");
- parity is *not* required for older functions: the uBO files carry trimmed comments and shorter log text (measured: 519 differing lines between `vaft-ublock-origin.js` minus its header and `vaft.user.js`, almost all comments);
- release vs testing differ by about 1160 lines (uBO) / 1355 lines (userscript).

Consequence for anyone modifying vaft: **every change must be applied to the files you intend to ship, by hand, and the parity tests will fail if a "must be identical" helper differs.**

### 1.3 Differences between the forms

**uBO file vs userscript (same release):**
- Line 1 of a uBO file is `twitch-videoad.js text/javascript`. That is uBlock Origin's resource header, not JavaScript (CI strips it with `tail -n +2` before parsing). It names the resource `twitch-videoad.js`; the user's filter `twitch.tv##+js(twitch-videoad)` injects it, after `userResourcesLocation` (advanced setting) is pointed at the raw file URL.
- uBO file line 3 has a hostname guard (`/(^|\.)twitch\.tv$/`), because a scriptlet has no `@match`. `vaft.user.js` relies on `// @match *://*.twitch.tv/*`, `@run-at document-start`, `@grant none` (lines 9-11) and has no hostname line. (`vaft_testing.user.js` has both.)
- uBO format constraints, enforced by the `uboResourceParse` test: **no blank line anywhere** (uBO ends a resource at the first blank line; measured 0 blank lines in both uBO files), no column-0 line starting with `#` or `// ` that is code, no bare `//` line, no `*/` that does not close a `/*` on the same line.
- Everything else is the same logic.

**Release vs testing (measured by diffing the function lists, options and config keys):**
- Testing adds backup type `site-PS5`, options `EarlyReleaseMinLive = 2` and `SameCodecBackup = true`, config keys `twitchAdSolutions_earlyReleaseMinLive` and `twitchAdSolutions_sameCodecBackup`, and functions `isSameCodecVariant`, `noteTimelineRestart`, `describeOtherAdServerRequest`, `logOtherAdServerAnswer`.
- Testing has **no** `pruneStreamInfos`, and keeps `StreamInfos` / `StreamInfosByUrl` as `[]` instead of `Object.create(null)`.
- Both files declare the same conflict guard, so the testing script (812) outranks the release (222).

### 1.4 Function line map

| Function | uBO release | userscript release | uBO testing | userscript testing |
|---|---|---|---|---|
| `declareOptions` | 49 | 59 | 49 | 60 |
| `createStreamInfo` | 177 | 197 | 165 | 180 |
| `hookWindowWorker` | 429 | 472 | 465 | 489 |
| `getWasmWorkerJs` | 881 | 927 | 932 | 956 |
| `hookWorkerFetch` | 897 | 943 | 948 | 972 |
| `getDeclaredAdWindow` | 1118 | 1180 | 1174 | 1206 |
| `getLiveMarkerAdOver` | 1209 | 1271 | 1265 | 1297 |
| `earlyReleasePlaylist` | 1243 | 1305 | 1298 | 1330 |
| `hasAdTags` | 1359 | 1421 | 1414 | 1446 |
| `notifyAdComplete` | 1365 | 1430 | 1418 | 1450 |
| `stripAdSegments` | 1490 | 1591 | 1531 | 1569 |
| `redactPlaylistForCapture` | 1749 | 1857 | 1812 | 1855 |
| `capturePlaylistPoll` | 1815 | 1938 | 1878 | 1936 |
| `getStreamUrlForResolution` | 2102 | 2225 | 2162 | 2220 |
| `processM3U8` | 2216 | 2339 | 2276 | 2334 |
| `parseBackupCandidate` | 3614 | 3801 | 3682 | 3771 |
| `getAccessToken` | 3628 | 3815 | 3696 | 3785 |
| `gqlRequest` | 3654 | 3841 | 3722 | 3811 |
| `scheduleBackgroundResume` | 3832 | 4020 | 3892 | 3982 |
| `checkStoppedAfterStallFix` | 3874 | 4062 | 3934 | 4024 |
| `monitorPlayerBuffering` | 3915 | 4103 | 3975 | 4065 |
| `seekPastBufferGap` | 4528 | 4735 | 4584 | 4675 |
| `trackAdBreakStall` | 4552 | 4759 | 4608 | 4699 |
| `logAdBreakStall` | 4790 | 4997 | 4879 | 4970 |
| `nudgeStuckDecoder` | 4820 | 5027 | 4909 | 5000 |
| `hideTwitchAdOverlays` | 4970 | 5177 | 5059 | 5150 |
| `updateAdblockBanner` | 5080 | 5287 | 5169 | 5260 |
| `getPlayerAndState` | 5114 | 5321 | 5203 | 5294 |
| `doTwitchPlayerTask` | 5218 | 5425 | 5296 | 5387 |
| `handleWorkerFetchRequest` | 5550 | 5774 | 5612 | 5713 |
| `hookFetch` | 5587 | 5816 | 5648 | 5749 |
| `isDocumentHidden` | 5757 | 5986 | 5828 | 5929 |
| `onContentLoaded` | 5781 | 6010 | 5852 | 5953 |

### 1.5 Start-up sequence (one IIFE)

1. Hostname guard (uBO only, 3); nested-frame guard (17-26: runs only in the top frame, or in `player.twitch.tv` / `embed.twitch.tv` / `/embed/` frames); clip-editor guard (31-37).
2. `'use strict';` at line 39 is **not a directive** (statements precede it), so the whole script runs in sloppy mode.
3. Version / conflict guard (40-47): if `window.twitchAdSolutionsVersion >= ours`, log `CONFLICT` and return; else set it.
4. `declareOptions(window)` (5926): every option becomes a **window global** (`window.BackupPlayerTypes`, `window.PlayerBufferingDelay`, ...). The rest of the script reads them as bare identifiers. This is why `@grant none` is required (a sandboxed `window` would break it).
5. localStorage config is read (5927-6063) and a `Config:` line is logged (6065).
6. `hookWindowWorker()` (6066), `hookFetch()` (6067), `XMLHttpRequest.prototype.open` hook (6068-6083), `monitorPlayerBuffering()` (6085), `onContentLoaded()` now or on `DOMContentLoaded` (6087-6093).
7. Console helpers exposed on `window`: `tasCaptureFixture` (6127), `simulateAds(depth)` (6179), `allSegmentsAreAdSegments()` (6186), `reloadTwitchPlayer()` (5542), `realFetch` (5591).

---

## 2. Architecture

### 2.1 Two scopes, connected by `postMessage`

```
MAIN THREAD (page)                              WEB WORKER (Twitch's IVS player worker, re-wrapped)
------------------                              ---------------------------------------------------
hookFetch        : rewrites the page's own       hookWorkerFetch : replaces global fetch
                   PlaybackAccessToken body,       - cached ad URL      -> BLANK_MP4
                   captures GQL headers            - "...m3u8"          -> processM3U8 (media playlist)
hookWindowWorker : wraps window.Worker,            - "/channel/hls/"    -> master playlist bookkeeping
                   builds the blob               processM3U8     : detect ads, find backup, strip,
monitorPlayerBuffering : 600 ms tick,                              decide break end and reload
                   stall / wedge / gap recovery  getAccessToken/gqlRequest : ask MAIN to fetch GQL
doTwitchPlayerTask: pause/play or setSrc reload
updateAdblockBanner: the "Blocking ads" overlay

worker -> main : UpdateAdBlockBanner (every poll), ReloadPlayer{kind}, PauseResumePlayer,
                 EarlyAdRelease, EarlyReleaseReloadSkipped, FetchRequest, CapturePlaylist
main -> worker : FetchResponse, TriggeredPlayerReload, ReloadSkipped, UpdateDeviceId,
                 UpdateClientVersion, UpdateClientSession, UpdateClientIntegrityHeader,
                 UpdateAuthorizationHeader, UpdateClientId (handler exists at 532; nothing sends it),
                 ArmCapture, ResetCaptureBudget, SimulateAds, AllSegmentsAreAdSegments
```

### 2.2 The Worker hook and blob serialization (429-880)

- `window.Worker` is replaced by `class Worker extends cleanWorker` behind an accessor property (866-879). `getCleanWorker` (375) removes prototypes whose source contains `twitch` or `isVariantA` (other Twitch scripts' Worker wrappers); TwitchNoSub wrappers are re-inserted (`workerStringReinsert`, 368-372).
- The constructor (440) treats a worker as Twitch's when `new URL(twitchBlobUrl).origin.endsWith('.twitch.tv')` (445). Anything else is passed through with `Non-Twitch worker skipped: <url>` (449).
- It downloads the original worker source with a **synchronous XHR** on the blob URL (`getWasmWorkerJs`, 881-895, cached per URL). On failure: `Failed to fetch worker JS — falling back to unmodified worker` (457) and no ad blocking.
- It builds a new blob (464-608) whose text is: `const pendingFetchRequests = new Map();`, then **32 functions inserted with `${fn.toString()}`** (465-501), then `declareOptions(self)`, the prune interval, 20 injected values (507-526), the worker's own `message` listener (527-603), `hookWorkerFetch()`, and finally `eval(workerString)` (607), which runs Twitch's original worker code inside the hooked scope.
- Injected values (507-526): `ReloadPlayerAfterAd`, `ReloadCooldownSeconds`, `DisableReloadCap`, `EarlyReloadPollThreshold`, `PinBackupPlayerType`, `PreferLowQualityBackup`, `FastAutoplayFirstTry`, `BackupSwapFirst`, `DisableAdSpoofing`, `LiveMarkerBreakEnd`, `EarlyAdRelease`, `EarlyReleaseSkipReload`, `BackupTokensSignedOut`, `CapturePlaylists`, `ForceAccessTokenPlayerType` (via `JSON.stringify`), `GQLDeviceID`, `AuthorizationHeader`, `ClientIntegrityHeader`, `ClientVersion`, `ClientSession`. **Any other option keeps its `declareOptions` default inside the worker**, whatever the main scope did to it. To change a worker-side option, edit `declareOptions` or add an injection line.
- **The serialization rule** (the single most important constraint when editing): a function in the blob list cannot reference anything that is not itself in the blob (another listed function, a `declareOptions` value, or an injected value). A missing entry is a `ReferenceError` at run time inside the worker, which no parser sees. `tests/test-shipped.js` guards this three ways (transitive closure of the blob list, the blob evaluating as a unit, no serialized function reading a top-level `const`/`let`), plus "no `window.` / `document.` inside the blob literal".
- `alreadyHooked` (463): if the fetched worker source already contains `hookWorkerFetch`, the original URL is reused without re-injection (611).
- `URL.revokeObjectURL` is wrapped so Twitch cannot revoke the injected blob URL (431-438).
- Three `message` listeners exist; only the two registered on the Worker instance in the main thread (623 and 789) receive worker messages. The one inside the blob (527) is the main-to-worker inbox.
- Worker `error` events (IVS WASM `RuntimeError`) are not treated as fatal: record, watch 5 s for playlist polls or playhead movement, hard-reload only if both are quiet; at most 3 in 60 s (812-865).

### 2.3 The fetch hook in the worker (`hookWorkerFetch`, 897-1109)

`fetch` is reassigned (911). It only acts when `typeof url === 'string'` (912); a `Request` or `URL` argument goes straight to `realFetch` (1107).

1. **Cached ad segment** (913): `AdSegmentCache.has(url)` returns `new Response(BLANK_MP4)`. This is how stripping works: the playlist keeps its ad lines, and the segment downloads are answered with a tiny blank MP4.
2. **Media playlist** (917): `url.trimEnd().endsWith('m3u8')`. On status 200 the body goes through `processM3U8(url, rawText, realFetch)` and then `removeClientSideAdSlotMarkers` (drops `CLASS="twitch-maf-ad"` DATERANGE lines, 1891); the result is returned as a new `Response` (939). Processing runs on a `clone()`; if it throws, the untouched response is served and `Playlist processing failed, served it unmodified so playback continues` is logged (first, then every 30th) (903-910, 945-948).
3. **Master playlist** (951): `url.includes('/channel/hls/') && !url.includes('picture-by-picture')`.
   - `V2API` is set from `/api/v2/` (952); the channel name comes from the path (954).
   - With `ForceAccessTokenPlayerType` set, `parent_domains` is deleted from the usher URL (955-958).
   - If a `StreamInfo` for the channel exists, its first variant URL is probed (8 s timeout, 966-985). **If the probe answers 200 the old `StreamInfo` is kept and the old master is what the player receives** (1093), with only `SERVER-TIME` refreshed. A new master is adopted only when the old one is dead.
   - A new `StreamInfo` (`createStreamInfo`, 177; 79 fields) records each variant with `RESOLUTION` in `Urls[url]` / `ResolutionList` and registers the variant URL in `StreamInfosByUrl` (994-1021). Logs `New stream session — channel: <c>, API: v1|v2` (993).
   - **Codec swap master** (1031-1085): when the master has an HEVC or AV1 variant *and* an AVC one, a `ModifiedM3U8` is built in which every HEVC/AV1 `STREAM-INF` is rewritten to the closest AVC variant (URL made unique with trailing spaces, which the hook's `trimEnd()` undoes). It is served only while `IsUsingModifiedM3U8` is true (set on the first ad poll of an enhanced-codec stream, see 2.6).

### 2.4 The fetch hook in the page (`hookFetch`, 5587-5718) and the XHR hook

- Matches Twitch GQL by exact origin `https://gql.twitch.tv` and path `/gql` (5630), after a cheap regex pre-filter.
- **Captures** `X-Device-Id` (or `Device-ID`), `Client-Version`, `Client-Session-Id`, `Client-Integrity`, `Authorization` from the page's own requests and forwards each to the worker (5644-5661). Logs `GQL headers captured — DeviceId: yes, Auth: yes, Integrity: yes|no` once, **only when both a device id and an Authorization header were seen** (5661-5664), so a logged-out session never prints it.
- **Rewrites the page's own `PlaybackAccessToken` request**: `variables.playerType` is replaced with `ForceAccessTokenPlayerType` (default `popout`) when the body is a string (5677-5699). Logs `Replaced 'site' player type with 'popout' player type` (5696). A request whose body mentions `picture-by-picture` gets an empty body (5666-5668), which kills the mini player's token request.
- Counts client-side ad requests to `edge.ads.twitch.tv` (`countCsaiRequest`, 269) and, on replay pages only, fails requests to `edge.ads.twitch.tv` and `amazon-adsystem.com` (`shouldBlockVodAdRequest`, 342).
- The XHR `open` hook (6068-6083) does the same counting and VOD blocking.
- `handleWorkerFetchRequest` (5550) performs GQL requests on the worker's behalf with a 5 s abort timeout.

### 2.5 Ad detection

- **One test decides everything:** `hasAdTags(text)` = any of `AdSignifiers` is a substring (1359-1361). `AdSignifiers = ['stitched-ad', 'EXT-X-CUE-OUT', 'twitch-stitched']` (55). In practice it is the `CLASS="twitch-stitched-ad"` DATERANGE; `EXT-X-CUE-OUT` has never been observed (per the maintainer's captures, asserted by a fixture test).
- `KnownNonAdSignifiers` (60) only filters the "potential ad markers" diagnostic. `AdSegmentURLPatterns` (61: `/adsquared/`, `/_404/`, `/processing`) are a secondary per-segment test inside the strip path and have never matched a captured ad URL.
- **Which segment is an ad:** an `#EXTINF` line that does **not** contain `,live` (1548-1549). Twitch titles live segments `live` and ad segments `<Name>|<id>` (`DCM|...`, `Amazon|...`, `FAS|...`).
- **SSAI vs CSAI:** SSAI ads are segments stitched into the media playlist; they are what vaft blocks. CSAI ads are fetched by the page from `edge.ads.twitch.tv` and never appear in the m3u8; vaft only counts and logs them (`CSAI ad request (...) ... with NO break detected — vaft never saw this ad`, 293-296), except on replay pages where the request is failed.
- Preroll vs midroll: `IsMidroll = text.includes('"MIDROLL"') || text.includes('"midroll"')` (2309).
- A log-only canary (`reportUnmarkedAdSegments`, 1312) reports segments labelled like ads on a playlist with no known marker, for the case where Twitch renames the marker.
- Timing helpers read Twitch's own DATERANGEs: `getDeclaredAdWindow` (1118; `START-DATE`, `DURATION`, `X-TV-TWITCH-AD-POD-FILLED-DURATION`, and the `twitch-stream-source` DATERANGE with `STREAM-SOURCE="live"`), `getPlaylistEdgeMs` (1337; last `#EXT-X-PROGRAM-DATE-TIME`).

### 2.6 `processM3U8` (2216-3587): what happens on every media-playlist poll

`StreamInfosByUrl[url]` is looked up first (2217). **No entry means the playlist is returned untouched with no log** (2218-2220): replays, and any variant URL that does not exactly match a line of the master that was parsed.

**Per poll, with ad tags present (2297-3272):**

1. Break start edge (2310-2377): reset the per-break state, read pod length and declared window, log `Ad detected — ...` (2370), post `UpdateAdBlockBanner`.
2. Refresh declared ends, pod progress, live-marker tracking (2393-2444).
3. Optional ad-completion beacons (`notifyAdComplete`) only if `DisableAdSpoofing` is false (2445-2451; off by default).
4. Preroll only: fetch the first ad segment once and discard it (2452-2465).
5. No resolution info for this URL: log `Ads will leak due to missing resolution info for <url>` and strip in place (2466-2470).
6. Enhanced codec (HEVC/AV1) and a `ModifiedM3U8` exists: set `IsUsingModifiedM3U8`, post `ReloadPlayer` (soft, no `kind`) so the player reloads onto the AVC master (2482-2488).
7. Legacy "sticky CSAI" path (2498-2591): only reachable with `BackupSwapFirst = false`. Strips the main playlist in place and skips the backup search when every segment is live.
8. **Backup search** (2592-3052), see 2.7.
9. **Numbering check** (3066-3107): the chosen backup is rejected, and main is held with its ad blanked for 20 s windows (`MainHeldForAdsAt`, 2764), when the backup's `MEDIA-SEQUENCE` is more than 10 behind main's, or its newest segment is dated more than 20 s before main's, or its last segment number is more than 10 ahead. Log: `Holding the main stream through the ad: ...` (3091).
10. **Commit** (3132-3208): the served text becomes the backup playlist (`textStr = backupM3u8`, 3143). On a change of type: pin it for the next break if it was clean (3160-3166) and log `Blocking[ midroll] ads (<type>) — backup found in <N>ms ...` (3169). No backup: `No ad-free backup stream found — ads may leak. Tried: ...` (3212).
11. **Strip** (3215-3223): `applyEarlyAdRelease` on the backup text if applicable, then `stripAdSegments(textStr, stripEnhanced, streamInfo)` on whatever is being served. On a clean backup it changes nothing; on an ad-laden playlist it caches the ad segment URLs (so they are answered with `BLANK_MP4`) and removes prefetch hints.
12. **Early reload** (3226-3272): after `EarlyReloadPollThreshold` consecutive all-stripped polls (3, or 1 when fewer than 3 recovery segments are cached), post `ReloadPlayer{kind:'early'}`; budget `max(1, PodLength)` (`max(2, PodLength)` when thin); suppressed within 3 s of another reload and whenever every backup was ad-laden or main is held (3249-3263).

**The swap is in place.** The player never learns it is on a backup: it keeps polling its own variant URL, the worker fetches main (the player's request) *and* the backup variant (its own request) on each poll, and answers with the backup's text. Returning to main is simply ceasing to substitute, which is why a reload (or the early-release mechanism) is needed to hide the discontinuity.

**Per poll, without ad tags while a break is open (3273-3575), i.e. the break end:**

- `LiveMarkerBreakEnd` (2254-2268) already turns an ad-tagged poll into a clean one once Twitch's `twitch-stream-source` "live" marker follows the last ad and at least 2 live segments trail the held ad block (4 when `EarlyAdRelease` is off). Log on the first such poll: `Playlist marked live after the last ad, ... (LiveMarkerBreakEnd)` (2265).
- `EarlyAdRelease` (3276-3285, `applyEarlyAdRelease` 1291, `earlyReleasePlaylist` 1243): the held ad block is cut out of the main playlist, `MEDIA-SEQUENCE` and `TWITCH-ELAPSED-SECS` are advanced to match, the dropped ad URLs are cached. Log: `Early release (EarlyAdRelease): dropped N held segment(s) from the main playlist, ...` (1299). The main thread checks the result 3 s later (653-676).
- A poll counts as clean unless ad-labelled segments linger without a marker (3297-3304).
- **The break ends** when `CleanPlaylistCount >= 3`, or the playlist has no live segment, or 12 s have passed since the first clean poll (3312-3322).
- Summary lines: `Finished blocking ads — stripped N ad segments, duration: Xs, tail: ..., served from <type> | no backup committed | ended on main with its ad blanked, K backup type(s) had ads, M fresh token(s)` (3403), then optionally `Held sessions: ...` (3408) and `Ad break stats: N all-stripped poll(s)...` (3418).
- Teardown resets the per-break fields (3443-3475).
- **Return to main, decision tree** (3477-3573):
  - *Nothing was stripped* (`NumStrippedAdSegments === 0`): logs `Ad break with [no ]ad segments in the playlist (stripped 0...) — clearing backup, ...` (3490). Then: backup committed and main was early-released -> post `EarlyReleaseReloadSkipped` (3506-3508); backup committed otherwise -> `End-of-break reload: ...` and `ReloadPlayer{kind:'early'}` (3509-3520); only the codec-swap master in use -> soft `ReloadPlayer` (3521-3527); else no player action.
  - *Segments were stripped:* `shouldReload = IsUsingModifiedM3U8 || (ReloadPlayerAfterAd && !cycleRescuedCleanly && !reloadSkippedAfterRelease)` (3552) -> `ReloadPlayer{kind:'early'}`; or `EarlyReleaseReloadSkipped`; or `PauseResumePlayer` (3570).
- `EarlyReleaseCarryOver` keeps trimming the held block after the break until Twitch drops it (2293-2296, 3457).

### 2.7 The backup search (2592-3052) and the token request

**Candidate list** (2608): `BackupPlayerTypes` plus `autoplay` when `PreferLowQualityBackup`. Release order (77-98):

`site`, `site-IOS`, `channel_home_live`, `dashboard`, `popout`, `mobile_web`, `embed`, then `autoplay` (360p).

(Testing inserts `site-PS5` after `site-IOS`.)

**Reordering, applied in this order:**
1. `PrerollOnlyBackupPlayerTypes` removed on midrolls (2612; the list is empty today).
2. `PinnedBackupPlayerType` (last clean winner) to the front (2619-2625).
3. Fast-autoplay: `autoplay` to the front if the previous break ended on it, except every 5th break (2673-2701).
4. Contamination-aware: types already seen with ads this break go to the back (2708-2723).
5. Within `PlayerReloadMinimalRequestsTime` (1500 ms) of a reload: last committed type to the front and the first answer is taken, ad-laden or not (2603-2606, 2725-2732, 2923-2930).
6. Held-session winner to the front (2735-2742).
7. **Hold:** if every type was ad-laden (`AllBackupsAdLadenAt`), only the held type is tried for 10 s (`lastResortHoldMs`, 2639, 2659-2662, 2750-2751); the hold is extended when a recorded session's ad is about to end (2645-2658). After the hold the held type goes last (2752-2760).
8. Main held (numbering check): no types are tried for 20 s (2764-2765).

**Per type** (2767-2964), up to two passes (cached master, then a fresh one):
- A type that failed less than 5 s ago is skipped (2770-2777).
- Fresh pass: `getAccessToken(channel, type)` -> GQL; on success build `https://usher.ttvnw.net/api/[v2/]channel/hls/<channel>.m3u8` + **the main stream's own usher query string** (`streamInfo.UsherParams`, 2807) with `sig` and `token` replaced (2808-2809), and `player_type` overridden only for platform-suffixed candidates (2814-2817); fetch with an 8 s timeout (2818).
- Choose the variant with `getStreamUrlForResolution` (2102): same codec family first (exact resolution + frame rate, exact resolution, `VIDEO` group name, closest area), then unknown codec, then a different family (logged as a risk).
- Fetch the variant playlist, 8 s timeout (2852); `absolutizePlaylistUris` (2854).
- `backupHasAds = hasAdTags(text) && !(live marker says the ad is over)` (2859). A clean backup more than 20 s behind main is skipped (2864-2874).
- First usable type wins (2879-2890). An ad-laden one is logged once per type per break: `Backup stream (<type>) also has ads <t>s into the break (<its ad length> ...)` (2920), and its session is remembered for the held-session recheck (2894-2903).
- Last type and still ad-laden: `All backup player types ad-laden — taking <type> as last-resort fallback, holding it for 10s instead of searching every poll` (2940), `AllBackupsAdLadenAt` set (2942).
- A master that did not lead to a commit is dropped from `BackupEncodingsM3U8Cache` (2959).
- After the loop: held-session recheck (2972-3034: refetch up to 4 remembered ad-laden sessions on the URLs already held, 3 s timeout, no new token; a session is served after two clean looks, log `Held session (<type>) ad over on two rechecks ... — serving it, no new token`, 3119); then the `FallbackPlayerType` (`site`) result if nothing was committed and it is not known-contaminated (3035-3052).

**The token request** (`getAccessToken` 3628, `gqlRequest` 3654, relayed by `handleWorkerFetchRequest` 5550):
- `POST https://gql.twitch.tv/gql`, `operationName: 'PlaybackAccessToken'`, persisted query hash `ed230aa1e33e07eebb8928504583da78a5173989fadfb1ac94be06a04f3cdbe9` (3647), variables `{ isLive: true, login, isVod: false, vodID: "", playerType, platform }`.
- **Platform spoofing** (`parseBackupCandidate`, 3614-3627): `autoplay` -> platform `android`; a suffix `-PS4`, `-PS5`, `-android`, `-ios`, `-web` sets that platform and strips the suffix from the player type (`site-IOS` = `site` on `ios`); everything else is `web`.
- **Headers, signed-out mode (default, `BackupTokensSignedOut = true`, 3678-3696):** `Client-ID` (hard-coded `kimne78kx3ncx6brgo4mv6wki5h1ko`, 76), `X-Device-Id` (a random 32-character id generated once per worker, separate from the page's), `Client-Version` if captured. No `Authorization`, no `Client-Integrity`, no `Client-Session-Id`. The request is cross-origin with default credentials, so no cookies.
- **Headers, signed-in mode (`twitchAdSolutions_backupTokensSignedOut=false`, 3664-3671):** `Client-ID`, the page's `X-Device-Id`, `Authorization`, and `Client-Integrity` / `Client-Version` / `Client-Session-Id` when captured.
- Timeouts: 5 s on the main thread (5554). The worker-side promise has no timeout of its own (3697-3715).
- Failures are logged per type (`Access token HTTP <status> for <type> (integrity: present|missing)` 2830, `Access token failed for <type>: <message>` 2839, `GQL response missing streamPlaybackAccessToken for <type>...` 2798, `Usher HTTP <status> for <type>` 2825) and lock the type out for 5 s.

### 2.8 When no clean stream exists: stripping (`stripAdSegments`, 1490-1716)

- Every `#EXTINF` not containing `,live` (or all of them when `stripAllSegments`, `AllSegmentsAreAdSegments` or inside `EXT-X-CUE-OUT`) has its URL put in `AdSegmentCache` (1549-1556). The lines stay in the playlist. The fetch hook answers those URLs with `BLANK_MP4`. **This is the black / frozen picture.**
- `#EXT-X-TWITCH-PREFETCH` and `#EXT-X-PRELOAD-HINT` lines are removed for the whole poll (1604-1611); matching `#EXT-X-PART` lines are removed (1562-1573); ad tracking URLs are rewritten to `https://twitch.tv` (1543).
- Live segments seen on ad polls are cached as `RecoverySegments` (last 6, 1618-1625).
- **All segments stripped** (1631-1675): counters `ConsecutiveAllStrippedPolls` / `TotalAllStrippedPolls` go up; the response becomes, in order of preference, (a) the last clean native playlist if under 1.5 s old (`All segments stripped — reusing last clean native playlist (Nms old)`, 1646), (b) the playlist with up to 6 recovery segments appended and `MEDIA-SEQUENCE` rewritten, if they are under 30 s old (`All segments stripped — restoring N recovery segments`, 1663), (c) the blanked playlist as is. Neither replay is used while main is held.
- `IsStrippingAdSegments` is true when a segment was stripped **or when the served text merely carries an ad signifier** (1601-1603, 1676). So the banner's `(stripping)` means "the served playlist has ad markers", not necessarily "blank segments are being played".
- `AdSegmentCache`: 120 s TTL, pruned at most once per 60 s, capped at 1000 entries (1687-1707).
- The overlay (`updateAdblockBanner`, 5080-5112): a `div.tas-adblock-overlay` appended to `.video-player`, text `Blocking[ midroll] ads[ (stripping)][ (<backup type>)]`, shown while `hasAds && playerBufferState.isLive`. It also sets `isActivelyStrippingAds` on the main thread (5097), which switches the buffer monitor between its "normal" and "stripping" recovery branches.

### 2.9 Reloads (`doTwitchPlayerTask`, 5218-5541)

- Finds the player by walking the React fibre tree (`getPlayerAndState`, 5114-5199; see 7.1).
- **Paused player:** with `userPauseIntent` nothing happens at all, reloads included (`Respecting user pause intent — skipping auto-resume`, 5237-5243). Otherwise it only calls `play()` if vaft itself paused within 10 s, and returns (5246-5252).
- Pause/play: `player.pause(); player.play()` (5259-5264).
- Picture-in-picture active (`document.pictureInPictureElement`): a reload is downgraded to pause/play (5265-5271).
- **Healthy skip** (5274-5305, unless `forceReload`): if the `<video>` has `readyState >= 3`, is playing, and `seekable.end - currentTime <= 7` s, the reload is skipped: `Skipping reload — player healthy (readyState=4, playing, latency=2.1s)` (5300) and `ReloadSkipped` is sent to the worker. Unknown latency or more than 7 s behind live: the reload proceeds.
- Reload: `playerState.setSrc({ isNewMediaPlayerInstance: hardReload, refreshAccessToken: refreshToken })` (5464), where both are true for `kind === 'early'` (5339-5346; on Apple touch devices the first is forced false). Log: `Reloading Twitch player (hard)` / `(soft)` (5354). Then `TriggeredPlayerReload` to the worker (5465).
- Around a hard reload: the element is pre-muted and unmuted again on `canplay` / `playing` / `loadeddata` or after 4 s, with a 5.5 s backstop (5363-5447); `video-quality`, `video-muted`, `volume`, `lowLatencyModeEnabled`, `persistenceEnabled` are saved and restored after 3 s (5307-5330, 5471-5487); 3 s after the reload a paused element is resumed (5515-5519) and drift is handled (seek to live if more than 5 s behind after a hard reload, else 1.1x catch-up if more than 2 s, 5525-5535).
- `ReloadCooldownSeconds` and the auto-escalation (3531-3535) are **computed but only used in a log line**; see 7.8.

### 2.10 Buffering and freeze recovery (main thread)

`monitorPlayerBuffering` (3915-4389) ticks every `PlayerBufferingDelay` = 600 ms, or 1800 ms when the page is hidden, not in PiP and not in an ad break (4377-4378). Each tick does a fresh player lookup (3923-3961) and calls `hideTwitchAdOverlays()` (4371).

| # | Mechanism | Where | Condition | Action |
|---|---|---|---|---|
| 1 | Stall fix | 3968-4075 | live, not paused, not in a break, not stripping, 15 s after a reload, 10 s after a backup switch, 8 s after the last fix; position and `currentTime` frozen with buffer < 0.5 s for 3 ticks **and** 4000 ms | seek past a buffered gap if any, then pause/play; the 3rd consecutive attempt becomes a soft reload, once per recovery window |
| 2 | Stopped after stall fix | 3874-3894 | 6 s after a pause/play fix the element is still paused or the player is `Idle` | one hard reload, at most once per 5 min |
| 3 | Position jump | 4096-4112 | position jumped > 5 s outside a break, page visible | 1.1x drift correction |
| 4 | Post-break wedge | 4133-4232 | for 40 evaluations after a break: playhead advancing but <= 1 decoded frame per tick, 6 times | pause/play nudge; second time (or within 60 s of a skipped reload) a forced hard reload |
| 5 | In-ad gap seek | 4240-4276 | in a break, not stripping, playhead frozen 3 ticks (1 if a gap sits at the playhead), `readyState < 3`, more than one buffered range | seek to the next range |
| 6 | In-ad decoder nudge | 4278-4287 | same, frozen inside buffered data, not while all backups are ad-laden | seek 2 s ahead, at most 2 per break |
| 7 | Loading circle while stripping | 4294-4341 | stripping, `readyState < 3` and (paused or `networkState === 2`) for 3 s, 15 s cooldown | hard reload, unless all backups are ad-laden or offline |
| 8 | Worker-side early reload | 3242-3272 | see 2.6 step 12 | `ReloadPlayer{kind:'early'}` |
| 9 | Early-release outcome | 653-676 | 3 s after an early release the playhead advanced < 0.5 s | gap seek or decoder nudge |
| 10 | Skipped-reload check | 677-760 | 4 s after a skipped end-of-break reload | reload after all if not resumed, frames not decoding, or > 7 s behind live; a seek is tried first |
| 11 | IVS worker error | 812-865 | worker `error` event, then 5 s with no poll and no playhead movement | hard reload, max 3 in 60 s |

`trackAdBreakStall` (4552) measures how long the playhead was frozen during a break and `logAdBreakStall` (4790) prints it at the break's end: `Ad break playback: playhead stalled Xs of Ys[, Zs of it mid-reload][, page hidden Ws of it] (paused time not counted; sampled every 1-3s)` (4809). The "1-3s" in that text is stale; the tick is 0.6-1.8 s.

### 2.11 Pause, resume and visibility

- **Pause intent** (3932-3957): a `pause` event on the player's `<video>` sets `userPauseIntent`, unless vaft paused within the last 2 s (`weJustPaused`), the IVS player reports `Buffering` (`isPlayerBufferingPause`, 4670), or the page is hidden (then `scheduleBackgroundResume`). A `play` event clears it. Intent blocks `doTwitchPlayerTask`, the wedge check, the stripping loading-circle reload and the post-reload resume.
- **Hidden-tab pause** (`scheduleBackgroundResume`, 3832-3862): `play()` immediately and at 150, 600, 1800, 4000 ms; after 2 chains within 60 s the pause is treated as deliberate.
- **Tab focus** (`onContentLoaded`, 5797-5830): the hidden edge records whether the video was playing; on return, if it was playing and is now paused, `play()` with retries at 400 and 1500 ms (`Tab focused with the video paused — resuming`).
- **Visibility is always read through `isDocumentHidden()`** (5757-5778), which calls the native `Document.prototype.hidden` getter because FrankerFaceZ overrides `document.hidden` on the instance. vaft no longer spoofs visibility itself (5785-5788).
- While hidden: the tick slows 3x; the wedge check and the position-jump detector skip and invalidate their baselines; the break stall tracker accumulates `adHiddenMs`; becoming visible schedules an extra tick after 100 ms (4357-4365).
- **A paused player stops polling**, so an open break stays open in the worker until polling resumes. `pruneStreamInfos` (151, every 5 min, 30 min age) never drops the most recently seen stream for that reason.
- **localStorage hook** (5831-5924): `setItem` / `getItem` are wrapped to cache the five player keys per tab. If the wrap does not take (`localStorage.getItem === realGetItem`), `localStorageHookFailed` is set (5916-5920) and reloads write mute and volume to real storage instead (5323-5326). The code comment says Firefox does not allow the wrap.
- `hideTwitchAdOverlays` (4970): hides `[data-test-selector="sda-wrapper"]` and separate ad `<video>` elements (Amazon CDN host or advertisement aria-label), marking them `data-tas-ad-hidden`.

### 2.12 Replays

Replays never reach the m3u8 machinery (no `StreamInfo`, and the monitor gates on `content.type === 'live'`). The only replay feature is failing client-side ad requests on `/videos/<id>` and `/<channel>/v/<id>` (342-355).

---

## 3. Every tunable

### 3.1 localStorage keys (read once at load, 5927-6063; change them and reload the page)

| Key | Sets | Default | Read at | Reaches worker |
|---|---|---|---|---|
| `twitchAdSolutions_reloadPlayerAfterAd` | `ReloadPlayerAfterAd` (`'true'` exact, else false) | `true` | 5928 | yes |
| `twitchAdSolutions_reloadCooldownSeconds` | `ReloadCooldownSeconds` (int >= 0) | `30` | 5932 | yes, but log-only (7.8) |
| `twitchAdSolutions_disableReloadCap` | `DisableReloadCap` | `false` | 5936 | yes (used on main, 4042) |
| `twitchAdSolutions_driftCorrectionRate` | `DriftCorrectionRate` (float >= 0; <= 1 disables) | `1.1` | 5940 | main only |
| `twitchAdSolutions_earlyReloadPollThreshold` | `EarlyReloadPollThreshold` (int >= 0; 0 disables) | `3` | 5944 | yes |
| `twitchAdSolutions_playerType` | `ForceAccessTokenPlayerType` (any string; empty string disables the rewrite and the `parent_domains` strip) | `popout` | 5948 | yes |
| `twitchAdSolutions_pinBackupPlayerType` | `PinBackupPlayerType` | `true` (README says `false`: stale) | 5952 | yes |
| `twitchAdSolutions_preferLowQualityBackup` | `'false'` disables the `autoplay` fallback and the escape hatch | `true` | 5956 | yes |
| `twitchAdSolutions_capturePlaylists` | `'true'` enables fixture capture | off | 5964 | yes |
| `twitchAdSolutions_fastAutoplayFirstTry` | `'false'` disables | `true` | 5976 | yes |
| `twitchAdSolutions_backupSwapFirst` | `'false'` selects the legacy strip-first path | `true` | 5981 | yes |
| `twitchAdSolutions_disableAdSpoofing` | `'false'` turns the ad-beacon spoofing **on** | spoofing off | 5986 | yes |
| `twitchAdSolutions_liveMarkerBreakEnd` | `'false'` disables | `true` | 5991 | yes |
| `twitchAdSolutions_earlyAdRelease` | `'false'` disables | `true` | 6001 | yes |
| `twitchAdSolutions_earlyReleaseSkipReload` | `'false'` disables | `true` | 6010 | yes |
| `twitchAdSolutions_disableVodAdBlock` | `'true'` disables replay ad-request blocking | feature on | 6019 | main only |
| `twitchAdSolutions_disableInAdGapSeek` | `'true'` disables gap seek and decoder nudge paths | feature on | 6024 | main only |
| `twitchAdSolutions_disableOfflineGuard` | `'true'` disables | guard on | 6029 | main only |
| `twitchAdSolutions_recoverFromSilentMute` | `'false'` disables | `true` | 6034 | main only |
| `twitchAdSolutions_disablePostBreakWedge` | `'true'` disables | feature on | 6039 | main only |
| `twitchAdSolutions_disableBackgroundResume` | `'true'` disables | feature on | 6044 | main only |
| `twitchAdSolutions_backupTokensSignedOut` | `'false'` sends backup token requests with the login | `true` | 6049 | yes |
| `twitchAdSolutions_hideAdOverlay` | `'true'` hides `.tas-adblock-overlay` with a style rule | shown | 6058 | n/a |
| `twitchAdSolutions_iosSoftReload` | `'false'` allows hard reloads on Apple touch devices | soft | 5215 | main only |
| `twitchAdSolutions_earlyReleaseMinLive` | testing only: `'1'` or `'2'` | `2` | testing file | yes |
| `twitchAdSolutions_sameCodecBackup` | testing only: `'false'` disables | `true` | testing file | yes |

### 3.2 `declareOptions` values with no localStorage key (49-150)

| Option | Default | Line | Note |
|---|---|---|---|
| `AdSignifiers` | `['stitched-ad', 'EXT-X-CUE-OUT', 'twitch-stitched']` | 55 | the detection |
| `KnownNonAdSignifiers` | 6 DATERANGE classes | 60 | diagnostic filter only |
| `AdSegmentURLPatterns` | `['/adsquared/', '/_404/', '/processing']` | 61 | never matched in captures |
| `CaptureMaxPolls` / `CaptureCleanContext` | `120` / `3` | 63 / 66 | fixture capture |
| `ClientID` | `kimne78kx3ncx6brgo4mv6wki5h1ko` | 76 | hard-coded; never updated |
| `BackupPlayerTypes` | `site, site-IOS, channel_home_live, dashboard, popout, mobile_web, embed` | 77-98 | order matters |
| `FallbackPlayerType` | `site` | 100 | |
| `PrerollOnlyBackupPlayerTypes` | `[]` | 113 | |
| `SkipPlayerReloadOnHevc` | `false` | 118 | not injected: worker default only |
| `AlwaysReloadPlayerOnAd` | `false` | 119 | not injected |
| `PlayerReloadMinimalRequestsTime` | `1500` ms | 126 | |
| `PlayerBufferingFix` | `true` | 136 | turns the monitor on |
| `PlayerBufferingDelay` | `600` ms | 137 | tick |
| `PlayerBufferingMinStallMs` | `4000` ms | 138 | |
| `PlayerBufferingSameStateCount` | `3` | 139 | |
| `PlayerBufferingDangerZone` | `0.5` s | 140 | |
| `PlayerBufferingDoPlayerReload` | `false` | 141 | |
| `PlayerBufferingMinRepeatDelay` | `8000` ms | 142 | |
| `PlayerBufferingPrerollCheckEnabled` / `Offset` | `false` / `5` | 143-144 | |
| `IsAdStrippingEnabled` | `true` | 146 | not injected |
| `StreamInfoMaxAgeMs` | 30 min | 149 | |
| `SimulatedAdsDepth` / `AllSegmentsAreAdSegments` | `0` / `false` | 135 / 148 | test hooks, set by message |

### 3.3 Inline constants

| Constant | Value | Line |
|---|---|---|
| Persisted query hash, `PlaybackAccessToken` | `ed230aa1...3cdbe9` | 3647 |
| GQL relay timeout (main) | 5000 ms | 5554 |
| Usher master / backup variant / cached-encodings probe timeout | 8000 ms | 2818 / 2852 / 976 |
| Held-session recheck timeout, max candidates | 3000 ms, 4 | 2985, 2982 |
| Failed-type lockout | 5000 ms | 2775 |
| Token-failure streak log | 3 | 2801 |
| Last-resort hold | 10000 ms | 2639 |
| Hold extension window for a recorded session | within +/-10 s, at least 6 s before main's ad end | 2651-2653 |
| Main-held window | 20000 ms | 2764 |
| Backup "behind" limit | 20000 ms | 2870, 3079 |
| Numbering tolerance | 10 segments | 3069, 3087 |
| Post-ad re-entry guard | 8000 ms | 2480, 1643 |
| Early reload held after another reload | 3000 ms (own early reload exempt within 5000 ms) | 2531-2532, 3255-3256 |
| Thin recovery cache | < 3 segments -> threshold 1, budget `max(2, PodLength)` | 3242-3244 |
| Sticky escape hatch | 4 all-stripped polls | 2498 |
| Fast-autoplay re-probe interval | 5 breaks | 2674 |
| Fast-autoplay trigger | 4 types ad-laden | 3198 |
| Clean polls to end a break | 3 | 3322 |
| Ad-end staleness / slow-path max wait | 12000 ms / 12000 ms | 2301 / 3312 |
| Live marker trailing live segments | 2 (4 without `EarlyAdRelease`) | 2255 |
| Early release minimum live | 2; carry-over 1 | 1294, 2294 |
| Recovery segments kept / max age | 6 / 30000 ms | 1619 / 1658 |
| Clean-snapshot max age | 1500 ms | 1645 |
| `AdSegmentCache` TTL / prune period / cap / evict | 120 s / 60 s / 1000 / 200 | 1690 / 1687 / 1696 |
| Prune interval | 5 min | 505 |
| Cycle rescue "clean" limit | <= 2 all-stripped polls | 3542 |
| Reload cooldown escalation (log only) | x3 after 3 reloads in 5 min | 3532-3534 |
| Healthy-skip latency limit | 7 s (3600 s sanity cap) | 5297, 5288 |
| Monitor grace after reload / backup switch | 15000 / 10000 ms | 3968 |
| Stall fix escalation | 3rd attempt | 4041 |
| Stopped-player check delay / cooldown | 6000 ms / 300000 ms | 3893 / 3879 |
| Offline guard quiet period | 6000 ms | 3905 |
| Position jump | > 5 s; drift restart cooldown 30 s | 4108 |
| Wedge evaluations / evidence / healthy | 40 / 6 / 3 | 4137 / 4198 / 4193 |
| In-ad gap seek ticks; nudge cap | 3 (1 with a gap at the playhead); 2 | 4263, 4278 |
| Loading-circle reload: stall / cooldown | 3000 ms / 15000 ms | 4327 / 4307 |
| IVS error watch / cap | 5000 ms / 3 in 60 s | 863 / 829 |
| Early-release outcome check / skipped-reload check / follow-up | 3000 / 4000 / +3000 ms | 676 / 760 / 757 |
| Hard-reload unmute restore / backstop | 4000 / 5500 ms | 5422 / 5444 |
| Post-reload fix-up delay | 3000 ms | 5537 |
| Post-reload drift: seek / catch-up | > 5 s / > 2 s | 5528 / 5531 |
| Drift correction poll / safety timeout / done when | 500 ms / 30 s / <= 1 s from buffer end | 3748 / 3754 / 3739 |
| Background resume retries / chains / window | 150, 600, 1800, 4000 ms / 2 / 60 s | 3822 / 3823 / 3827 |
| Tab-focus resume retries | 400, 1500 ms | 5820 |
| CSAI capture arm rate limit | 5000 ms | 283 |
| Hidden-tab tick multiplier | 3 | 4378 |

---

## 4. Debug and logging

### 4.1 How to turn logs on

**There is no switch. Logging is always on.** Every diagnostic is a plain `console.log` with the prefix `[AD DEBUG] ` (224 call sites in the uBO release file). `DEBUG.md` only explains how to open the console and filter it. 12 lines lack the prefix (list in 4.5).

Two things a console-grepping harness must get right:

1. **Most ad-break lines are printed from inside the Web Worker.** A harness that only subscribes to the page's console will miss them. Check that it sees `[AD DEBUG] hookWorkerFetch (vaft)` (898), which is the first worker-side line. `tools/capture-har.js` solves this for Chrome by enabling `Runtime` on every auto-attached CDP target (321, 343) and writes `<out>.console.log`.
2. The separator in most lines is an **em dash (U+2014)**, not a hyphen. Match on the text before it or use the literal character.

Below, **W** = printed in the worker, **M** = printed in the page.

### 4.2 Start-up (to assert the script is active)

| Thread | Exact text | Line |
|---|---|---|
| M | `[AD DEBUG] TwitchAdSolutions vaft v222 loading` | 41 |
| M | `[AD DEBUG] Browser: Firefox 1xx[, <manager> <version>]` | 42 |
| M | `[AD DEBUG] Config: ReloadPlayerAfterAd = true, ForceAccessTokenPlayerType = popout, PinBackupPlayerType = true` | 6065 |
| M | `[AD DEBUG] Window fetch hook installed` | 5588 |
| M | `[AD DEBUG] Worker intercepted — injecting ad-block hooks` | 613 |
| W | `[AD DEBUG] hookWorkerFetch (vaft)` | 898 |
| W | `[AD DEBUG] New stream session — channel: <channel>, API: v2` | 993 |
| M | `[AD DEBUG] Replaced '<old>' player type with 'popout' player type` | 5696 |
| M | `[AD DEBUG] GQL headers captured — DeviceId: yes, Auth: yes, Integrity: no` (logged-in only) | 5663 |

Failure signs: `CONFLICT: vaft v... skipped` (44), `vaft skipped — nested frame` (23), `Non-Twitch worker skipped: <url>` (449), `Failed to fetch worker JS — falling back to unmodified worker` (457), `Worker eval failed — Twitch player logic not loaded` (607, `console.error`), `No resolutions parsed from encodings m3u8` (1023), `Player not found for 10s+` / `Player state not found for 10s+` (5181 / 5190).

### 4.3 The four questions

**(a) An ad break started**

- W `[AD DEBUG] Ad detected — type: midroll, channel: <channel>, pod: 2 ad(s), 50s filled (1 of 2 marked so far, 20.2s), signifiers: stitched-ad, twitch-stitched` (2370). Printed once per break.
  Suggested regex: `\[AD DEBUG\] Ad detected . type: (midroll|preroll), channel: (\S+), pod: (\d+)`
- W `[AD DEBUG] Pod ad 2 of 3 marked 30.4s into the break` (2412), as later ads are disclosed.
- DOM: `.video-player .tas-adblock-overlay` has `display: block`.
- Related, not a break: M `[AD DEBUG] CSAI ad request (fetch) — type: midroll on <channel> with NO break detected — vaft never saw this ad | ...` (293) means a client-side ad vaft cannot block.

**(b) Which backup player type succeeded, or all failed**

- Success, W: `[AD DEBUG] Blocking midroll ads (site) — backup found in 412ms (cold cache: 1 token fetch), signed-out token, variant 1920x1080 60fps avc1.64002A` (3169). For a preroll the text is `Blocking ads (site)`. `(warm cache)` replaces the cold-cache bracket when no token was fetched. Printed **when the active type changes**, not every poll.
  Suggested regex: `\[AD DEBUG\] Blocking (midroll )?ads \(([^)]+)\) . backup found in (\d+)ms`
- A type rejected, W: `[AD DEBUG] Backup stream (popout) also has ads 3.1s into the break (30s pod, ends 2.0s after the main stream's ad)` (2920), once per type per break. Also `Backup stream (<type>) has no ad but runs 24.0s behind main — trying the next type` (2873).
- A type errored, W: `Access token HTTP <status> for <type>...` (2830), `Access token failed for <type>: <message>` (2839; the message is `GQL fetch timeout (5s)` on a timeout), `GQL response missing streamPlaybackAccessToken for <type>. ...` (2798), `Usher HTTP <status> for <type>` (2825), `Backup stream fetch failed for <type> (status N)` (2953), `Backup stream error for <type>: <message>` (2956), `<label> timed out after 8s — abandoning this source` (1737), `Token fetch failed N times consecutively across player types — ...` (2803).
- All failed, W, any of:
  - `[AD DEBUG] All backup player types ad-laden — taking <type> as last-resort fallback, holding it for 10s instead of searching every poll (...)` (2940)
  - `[AD DEBUG] No ad-free backup stream found — ads may leak. Tried: site, site-IOS, ...` (3212)
  - `[AD DEBUG] Skipping fallback to site — marked contaminated this break (...)` (3044)
  - `[AD DEBUG] Serving the <type> backup with its ads (<reason>)` (1991; reasons: `last type tried, no fallback fetched`, `minimal requests after a reload`, `cached type`, `fallback type site`)
  - `[AD DEBUG] Holding the main stream through the ad: the <type> backup is a separate session numbered from segment ...` (3091)
  - `[AD DEBUG] Autoplay backup committed — 360p fallback after N full-quality type(s) ad-laden (PreferLowQualityBackup)[; it has its own ad too, blanked (a black picture) ...]` (3193)
- Later recovery, W: `Backup (<type>) clean 12.3s into the break on a fresh session ...` (1999), `Held session (<type>) ad over on two rechecks ... — serving it, no new token` (3119), `Cycle switched to different clean type (<new>, was <old>) during freeze — recovered without reload` (3124).
- The end-of-break line repeats the outcome: `...; served from <type>, N backup type(s) had ads, M fresh token(s)` or `...; no backup committed, ...` or `...; ended on main with its ad blanked (...)` (3398-3403).

**(c) Stripping in effect (the black or frozen picture)**

- DOM: the overlay text contains `(stripping)` (5098). See the caveat in 2.8: it is also set when the served playlist merely carries ad markers.
- W `[AD DEBUG] All segments stripped — restoring N recovery segments` (1663) or `[AD DEBUG] All segments stripped — reusing last clean native playlist (Nms old)` (1646): **nothing live is left in the served playlist.** This is the strongest "black screen now" signal, and it repeats per poll.
- W `[AD DEBUG] Recovery segments are Ns old — not replaying them ...` (1659).
- W `[AD DEBUG] Early reload triggered — N consecutive all-stripped polls ... [1/2]` (3270); `Early reload skipped — every backup type had ads, so a new session would too; holding the backup instead` (3252); `Early reload result: clean — freeze ended | partial — some live segments returned | still ads — continuing recovery loop` (3229-3235).
- M `[AD DEBUG] Loading circle detected during ad break (3.2s stall, readyState=2) — early reload` (4328); `Loading circle during ad break — not reloading: every backup type had ads, so a new session would too` (4325).
- M `[AD DEBUG] Playhead froze ...` / `Playhead moving again after ...` / `Picture 1080p → 360p ...` (in `trackAdBreakStall`, 4552-4607).
- After the fact, W: `Finished blocking ads — stripped N ad segments` with N > 0 (3403), and `Ad break stats: N all-stripped poll(s), the first Xs before break end[, early reload at poll K]` (3418).
- Per-poll stripping without an all-stripped poll has **no log line of its own**; use the overlay text or the final count.

**(d) The ad break ended**

- W `[AD DEBUG] Finished blocking ads — stripped 0 ad segments, duration: 34.2s, tail: ..., served from site, 1 backup type(s) had ads, 2 fresh token(s)` (3403).
  Suggested regex: `\[AD DEBUG\] Finished blocking ads . stripped (\d+) ad segments, duration: ([\d.?]+)s`
- M `[AD DEBUG] Ad break playback: playhead stalled 1.8s of 34.6s[, ...]` (4809): the viewer-facing stall measurement, one per break.
- Leading up to it, W: `Playlist marked live after the last ad, N live segments behind the held ad block — counting its leftover ad markers as clean (LiveMarkerBreakEnd)` (2265); `Early release (EarlyAdRelease): dropped N held segment(s) from the main playlist, ...` (1299); `Slow-path ad-end escalation — ...` (3324); `Ad marker gone but N ad segment(s) still in the playlist — not counted as clean` (3301).
- What happens next, W: `Ad break with [no ]ad segments in the playlist (stripped 0[; served from backup][; any ad was client-side]) — clearing backup, reload follows (backup was committed) | reload skipped (EarlyReleaseSkipReload) | without player action` (3490); `End-of-break reload: <type> — flushing MediaSource to prevent A/V desync accumulation` (3516); `End-of-break reload skipped (EarlyReleaseSkipReload) — ... checking playback in 4s` (3507, 3564); `Cycle rescue handled the break cleanly — skipping end-of-break reload` (3545).
- And on the page, M: `Reloading Twitch player (hard)` (5354); `Skipping reload — player healthy (readyState=4, playing, latency=1.9s)` (5300); `Early release outcome (main): playhead advanced 3.0s in 3s, ...` (664); `Skipped-reload check: playback resumed without it — ...` / `... — reloading after all` (696-738).
- DOM: the overlay goes back to `display: none`.

### 4.4 Test hooks usable from the page console

| Call | Effect | Line |
|---|---|---|
| `simulateAds(n)` | sets `SimulatedAdsDepth` in the worker. `n >= 1` makes every poll count as ad-tagged (2244), so a break opens (`Ad detected — type: preroll`) and the backup search runs with no real ad; candidates before index `n-1` are not accepted (2879). `simulateAds(0)` ends it after 3 clean polls. `LiveMarkerBreakEnd` is bypassed while simulating (2254). Logs `SimulatedAdsDepth: n` (no prefix). | 6179, 596 |
| `allSegmentsAreAdSegments()` | toggles the flag that makes `stripAdSegments` treat **every** segment as an ad (1549). Combined with `simulateAds(1)` it forces the all-stripped / recovery / early-reload path. Logs `AllSegmentsAreAdSegments: true`. | 6186, 599 |
| `reloadTwitchPlayer()` | soft reload through `doTwitchPlayerTask(false, true)` | 5542 |
| `tasCaptureFixture()` | returns the captured polls as a fixture object (needs `twitchAdSolutions_capturePlaylists = 'true'`) | 6127 |
| `window.__tasCapture` | the raw captured polls, already redacted in the worker | 767 |
| `window.twitchAdSolutionsVersion` | `222` when the release script is active | 47 |

### 4.5 Lines without the `[AD DEBUG]` prefix

`SimulatedAdsDepth: ` (598), `AllSegmentsAreAdSegments: ` (601), `Attempt to set twitch worker denied` (876), `ModifiedM3U8 swap ...` (1071), `Ads will leak due to missing resolution info for <url>` (2468), `Attempt to fix buffering position:... bufferedPosition:... bufferDuration:... frozen:...` (4044, the stall fix firing), `error when monitoring player for buffering: ` (4122, `console.error`), `Could not find react root` (5221), `Could not find player` (5227), `Could not find player state` (5231), `localStorageHooks failed ` (5922), `Ad depth parameter required ...` (6181).

---

## 5. Test suite and tools

### 5.1 Requirements

- Node only, no dependencies, no `package.json`. `tools/capture-har.js` and `tools/capture-pod.js` use the global `WebSocket`, so they need Node 22 or later (the file says Node 24). The CI pins nothing beyond `FORCE_JAVASCRIPT_ACTIONS_TO_NODE24`. This machine has Node v24.18.0.
- CI also runs `acorn --ecma2022` over every script (`npm install -g acorn` in the workflow; not installed or run here).
- Commands, from the repo root: `node tests/test.js`, `node tests/test-shipped.js`, `node tests/benchmark.js`.

### 5.2 What each file covers

- **`tests/test.js`** (587 lines): the old suite. It tests **its own copies** of `hasAdTags`, `getMatchedAdSignifiers`, `parseAttributes`, `getServerTimeFromM3u8`, `replaceServerTimeInM3u8`, `getStreamUrlForResolution`, `stripAdSegments`, `isValidWorker`, the `AdSegmentCache` TTL. A drift guard in `test-shipped.js` compares its copied constants with the shipped ones.
- **`tests/test-shipped.js`** (10,612 lines, 81 sections): loads function text out of the real scripts through `tests/extract.js` and evaluates it. Covers: behaviour of the shipped helpers (strip path on a real worker scope, early release, live marker, declared window, variant selection, backup ordering after a reload, held-session recheck, hold-main numbering check, capture and redaction, CSAI host matching, VOD blocking, buffer monitor scheduling, gap seek, IVS error handling, reload quality handling, banner behaviour); **structural guards** (blob closure, blob evaluates as a unit, no main-scope globals in the blob, safe quoting of injected values, `createStreamInfo` field count and "declared up front", teardown not reading a counter after its reset, uBO resource parsing, iOS 13.4 syntax floor, no `new RegExp` from a template literal, parity of the four vaft files and the three video-swap-new files); sweeps over **every fixture**; the tools (`fixture-from-polls.js`, `capture-har.js` helpers).
  - **`processM3U8` as a whole has no harness.** Tests slice blocks out of it and run them; the end-to-end backup search and break teardown are not exercised.
- **`tests/extract.js`** (75 lines): `extractFunction(script, name)` slices from `    function NAME(` to the first `\n    }\n`; `load()` evaluates sources with a prelude; `workerScope()` builds a real worker scope from the shipped `declareOptions`, `hasAdTags`, `createStreamInfo`, `stripAdSegments`, `parseAttributes`.
- **`tests/benchmark.js`** (390 lines): times the shipped hot path against a frozen copy of the archived upstream, on synthetic playlists and on real fixture polls. Informational, asserts nothing.
- **`tests/fixtures/`** (14 JSON files): real captured, redacted playlists. Shape: `description, capturedAt, channel, polls, pollsWithAds, trigger, signifiers, variantUrl, maxPollGapMs, [builtBy], [master], mediaPolls[], expect{rawHasAds, leakedAdSegments}`.

| Fixture | Polls | Ad-laden | Master | What it is |
|---|---|---|---|---|
| `preroll-stitched-ad-2026-11-08` | 6 | 6 | yes | preroll, older shape (no `polls` field) |
| `midroll-stitched-ad-2026-12-01` | 9 | 6 | yes | 5-ad pod, truncated |
| `midroll-ludwig` / `-pikabooirl` / `-shroud` / `-summit1g` (2026-12-01) | 7-8 | 4-5 | yes | short truncated midrolls |
| `midroll-longmarker-2026-12-01` | 32 | 31 | yes | complete 15 s ad |
| `midroll-fulltail-2026-12-02` | 34 | 19 | no | break with a clean tail |
| `midroll-complete30-2026-12-02` | 41 | 33 | no | first complete 30 s ad |
| `midroll-2adpod-2026-12-03` | 42 | 35 | no | whole 2-ad pod |
| `midroll-rotation-2026-12-03` | 47 | 39 | no | complete ad with a mid-break URL rotation |
| `midroll-warn-2026-12-03` | 70 | 55 | yes | whole 2-ad pod, logged out |
| `midroll-pageopen-2026-12-03` | 32 | 25 | no | page opened during a midroll, two sessions |
| `midroll-pageopen2-2026-12-03` | 59 | 54 | no | same, every backup ad-laden |

### 5.3 The tools

- **`tools/capture-har.js`** (615 lines): drives a Chrome you start yourself with `--remote-debugging-port=9222` over CDP and saves only `m3u8` responses to a HAR. Usage: `node tools/capture-har.js <channel> [--time=40m] [out.har] [--port 9222] [--all-breaks] [--reload-every=3m] [--inject=FILE]... [--local-storage=KEY=VALUE]... [--watch-video]`. With `--inject` it adds the script through `Page.addScriptToEvaluateOnNewDocument` and saves the console (page and worker) to `<out>.console.log`; `--local-storage` presets keys before the script runs (the documented use is `twitchAdSolutions_playerType=site`, to stop the `popout` rewrite from preventing ads in a logged-out scan); `--watch-video` logs frozen picture, stalled playhead and pauses to `<out>.video.log`. Chrome only: it speaks CDP, so it cannot drive Firefox. Throwaway profile, so logged out.
- **`tools/capture-pod.js`** (87 lines): `node tools/capture-pod.js <channel> [port=9250] [max-minutes=25] [out.har]`. Polls one variant URL every 2 s from inside the page, to capture a whole pod on one URL. Needs the same kind of Chrome.
- **`tools/fixture-from-polls.js`** (376 lines): builds a fixture from raw `.m3u8` files or a HAR using the shipped redaction and strip functions from `vaft/vaft.user.js`. `--har file`, `--master file`, `--break` (keep only the break window of one variant), `--variant <part of URL>`. Writes JSON to stdout.

### 5.4 Results on this machine (Node v24.18.0, Windows 11)

| Command | Result in the repo as checked out | Result on an LF copy |
|---|---|---|
| `node tests/test.js` | **85 passed, 0 failed** (0.05 s) | 85 passed, 0 failed |
| `node tests/test-shipped.js` | **crashes at the first section**: `Error: vaft/vaft.user.js: unterminated videoCodecFamily` at `tests/extract.js:32`, exit code 1, no summary | **1816 passed, 0 failed** (about 14 s) |
| `node tests/benchmark.js` | **crashes**: `unterminated declareOptions` | runs to `=== Done ===` (about 8 s) |

**Cause:** the working tree was checked out with `core.autocrlf=true` (set globally on this machine), so every file has CRLF line endings (`git ls-files --eol` shows `i/lf w/crlf`), and `extract.js` looks for the literal `'\n    }\n'`. The repo has no `.gitattributes`. It is an environment problem, not a code regression: a copy of the tree with CR stripped (made in the session scratchpad; the repo itself was not modified) passes everything.

**Fix options, none applied:** add a `.gitattributes` with `* text=auto eol=lf` and re-checkout; or `git config core.autocrlf false` in this clone and re-checkout; or make `extract.js` tolerate `\r\n`. `tools/fixture-from-polls.js` uses `extract.js` and fails the same way.

Benchmark figures from the LF copy: on a real 13.7 KiB ad-laden playlist the shipped strip cycle runs at about 18,500 ops/s (1.96x slower than archived upstream); on a real clean playlist 479,000 ops/s. Neither matters at two polls a second.

---

## 6. Things worth knowing before changing anything

1. Edit `declareOptions` (or the injection list) to change a worker-side value; a main-scope assignment after load does not reach the worker.
2. Any function called from the worker path must be in the blob list at 465-501, in every file.
3. Keep helper functions in the 4-space top-level shape `    function name(` ... `    }`: `extract.js` depends on it.
4. uBO files: no blank lines, no bare `//` lines, no template-literal line starting with `#`.
5. Declare new `StreamInfo` fields in `createStreamInfo` and update the asserted field count (79).
6. In the break teardown (3420-3475), capture anything the reload decision needs before the resets.
7. Every site that sets `backupM3u8` must set `backupCommitReason` (a test checks it).
8. `streamInfo.CleanPlaylistCount = 0;` appears twice (2308 per-poll, 3462 teardown); anchor patches on something else.
9. After any change run both suites on an LF checkout, and `acorn --ecma2022` if available.

---

## 7. Weak points

### 7.1 Behaviour that rests on guessed Twitch internals

| What | Where | What breaks if Twitch changes it |
|---|---|---|
| Ad marker is the substring `stitched-ad` | 55, 1359 | A renamed DATERANGE class means **no detection at all and ads play**; only the log-only canary (1312) notices |
| Live segments are titled `,live` | 1548, 1213, 1228, 2425, 2566 | If the title changes, every segment of an ad-tagged poll is treated as an ad: all-stripped, black screen, early reloads for the whole break |
| Media playlist URL ends with `m3u8`; master URL contains `/channel/hls/` | 917, 951 | A query string on variant URLs, or a new usher path, and nothing is processed; **no log** |
| Variant URLs requested by the player are byte-equal to master lines | 2217-2220 | Any difference (redirect, normalisation, relative URLs) returns the playlist untouched, ads included; **no log** |
| Worker `fetch` is called with a string URL | 912 | A `Request` or `URL` argument bypasses every hook silently (the page-side hook was normalised for this, the worker-side one was not) |
| The worker is created from a `blob:` URL of a `*.twitch.tv` origin, passed as a string | 445, 502 | Another origin: `Non-Twitch worker skipped`, no blocking. A `URL` object: `twitchBlobUrl.replaceAll` throws inside the constructor and the player gets no worker |
| The worker source can be read with a synchronous XHR and re-run with `eval` | 881-895, 607 | A CSP without `unsafe-eval` for workers, or a module worker, breaks the player or the hook (*CSP state unverified*) |
| Persisted query hash for `PlaybackAccessToken` | 3647 | Rotation: every backup token fails (`GQL response missing streamPlaybackAccessToken`), stripping only |
| Client-ID `kimne78kx3ncx6brgo4mv6wki5h1ko` | 76 | Same. The `UpdateClientId` handler (532) is never fed, so it cannot self-heal |
| GQL accepts anonymous, integrity-less token requests; `platform: ios / android` from a web client | 3678-3696, 3614 | Enforcement turns every backup into 401/403; nothing else to fall back to |
| Player types `channel_home_live`, `dashboard`, `site-IOS` are served and ad-light | 77-98 | They cost a round trip each (up to 21 s each on timeouts) once they stop working |
| The usher query string of the main session is reused for backups | 2807 | Backups carry the main session's parameters (presumably `play_session_id` and friends; *parameter names unverified*), which links "signed-out" backups to the signed-in session and may be why backups share the main stream's ad |
| React internals: `#root.__reactContainer*`, a node with `setPlayerActive` + `props.mediaPlayerInstance`, a node with `setSrc` + `setInitialPlaybackSettings`, `player.core.state.{path,position,bufferedPosition,quality,muted,volume}`, `state.props.content.type` | 5114-5199, 3966-3992 | Renames disable **all** reloads, pause/play and the stall monitor. The break logic in the worker keeps posting `ReloadPlayer`, the page answers `Could not find player` (no prefix), and the player stays on a spliced buffer |
| `setSrc({ isNewMediaPlayerInstance, refreshAccessToken })` | 5464 | The only reload mechanism |
| DATERANGE attributes `START-DATE`, `DURATION`, `POD-FILLED-DURATION`, `POD-POSITION`, `STREAM-SOURCE="live"` | 1118-1195 | `LiveMarkerBreakEnd` and `EarlyAdRelease` stop firing; breaks end ~30 s later than needed, on the held ad block |
| `MEDIA-SEQUENCE` arithmetic in `earlyReleasePlaylist` and the numbering check | 1243-1290, 3066-3107 | A wrong sequence number makes the player wait for segments it has, or skip |

### 7.2 Paths that lead to a long black screen or loading circle

1. **Every backup type is ad-laden** (page opened during a midroll, logged-in viewers, prerolls). vaft commits an ad-laden backup "as last resort" and blanks it (2937-2949), holds it 10 s at a time, suppresses early reloads (3249-3253) and the loading-circle reload (4320-4326), and waits for a held session or main to come clean. The viewer sees a black or frozen picture with `Blocking ads (stripping)` **for the length of the pod (30 s to 3 minutes)**. This is the designed worst case, not a bug, and it is the main target for improvement.
2. **Main held through the ad** (3088-3106): a clean backup exists but is numbered or dated too far from main. Main's ad is blanked in 20 s windows.
3. **The backup search runs inside the playlist request.** `processM3U8` awaits each candidate in sequence (2767-2964). Worst case per candidate: 5 s GQL + 8 s usher + 8 s variant. With 8 candidates and nothing answering, one poll can be held for over two minutes, during which the player gets no playlist at all. The lockout is only 5 s (2775) and there is no overall deadline. The maintainer's notes record a field case of about 4 s per search, repeated on every poll.
4. **`gqlRequest` has no timeout in the worker** (3697-3715). It relies on the page answering. If the answer never comes (page handler gone, exception before `postMessage`), the poll never resolves: the fail-open path (903-910) only handles rejections, not a promise that never settles.
5. `fetchWithTimeout` (1725-1741) clears its timer when the headers arrive; a body that stalls afterwards is unbounded.
6. **End-of-break hard reload.** Whenever a backup was committed and main was not early-released, or segments were stripped, the worker asks for a hard reload (3509-3520, 3552-3562). The page skips it only if `video.seekable` gives a latency of 7 s or less (5274-5305). Where `seekable` is empty or unusable the reload always happens: a new player instance, a new token request, a second or two of black.
7. **Enhanced-codec streams (HEVC/AV1 variants present):** a soft reload at the first ad poll to switch to the AVC master (2482-2488), all segments stripped meanwhile (`stripEnhanced`, 3215), and another reload at the end (3521-3527 or 3552).
8. **Autoplay (360p) fallback** then a return to source: a different H.264 profile and frame rate spliced into one SourceBuffer; the maintainer's notes describe an 18 s decoder freeze from it. The decoder nudge (4820) is the mitigation.
9. **User pause during a break:** `doTwitchPlayerTask` returns immediately (5237-5243), so the end-of-break reload is dropped and never retried; on resume the buffer holds the backup-to-main splice.
10. All-stripped with a stale or empty recovery cache serves a playlist with nothing playable (1631-1675), by design, until the early reload or the break end.

### 7.3 Complexity hotspots

- `processM3U8` is one 1,370-line async function holding detection, eight reorder rules, the search loop, the hold, the recheck, the numbering check, the commit, the strip, the early reload, the break end and the reload decision. It mutates about 60 of the 79 `StreamInfo` fields and **has no end-to-end test**.
- `monitorPlayerBuffering` (475 lines) and `doTwitchPlayerTask` (320 lines) share a 40-field mutable `playerBufferState` plus ad-hoc properties added at run time (`wedge*`, `adStallStartAt`, `hasHadData`, `videoElement`, `lastDriftStartedAt`).
- Eleven recovery mechanisms (table in 2.10) can each seek, pause/play or reload, coordinated only by timestamps (`lastReloadAt`, `lastFixTime`, `lastBackupSwitchAt`, `reloadSkippedAt`). Interactions are the likeliest source of regressions.
- The worker's inline `message` listener and the main-thread listener (623-788) hold substantial logic inside the constructor's template literal and closures, which `extract.js` cannot reach.
- **Four hand-synced copies** of 6,200 lines, with parity enforced only for a named list of helpers.
- About a third of the file is narrative comments recording history. Useful for archaeology, but the code is hard to scan and several comments are out of date (for example 1235 calls `EarlyAdRelease` opt-in; 4809 says "sampled every 1-3s").
- `getPlayerAndState` runs up to four full depth-first walks of Twitch's React fibre tree on **every 600 ms tick** (5146-5165, called from 3925), with no caching of the nodes it finds. Main-thread cost on a large page, and recursion depth equal to the tree depth.
- `declareOptions(window)` puts about 70 generically named globals on the page (`window.ClientID`, `window.StreamInfos`, `window.AdSegmentCache`, ...), readable and writable by any other script, and a collision risk.

### 7.4 Things that look fragile on Firefox specifically

Read from the code; **none was tested in Firefox here.**

1. **localStorage hook.** The code itself says the `setItem` / `getItem` wrap does not take in Firefox (5916-5920) and falls back to writing mute and volume into real storage on each reload (5323-5326). The per-tab isolation of `video-quality`, `lowLatencyModeEnabled` and `persistenceEnabled` is therefore absent, and the 3 s restore writes saved values back to shared storage (5471-5487). *Unverified side effect:* by the Storage named-setter rule, the two assignments at 5871 and 5880 may create real storage items named `setItem` and `getItem` on Firefox.
2. **Picture-in-picture is invisible.** Every PiP guard reads `document.pictureInPictureElement` (5265, 4153, 4377), which Firefox does not implement. In Firefox PiP a reload is not downgraded to pause/play (a hard reload replaces the `<video>` and closes the PiP window), and a hidden tab in PiP is treated as plain hidden (slower tick, wedge check skipped).
3. **The healthy-reload skip depends on `video.seekable`** (5279-5294, 702-708). Browsers differ in what an MSE live stream reports there; an empty or sentinel range means "latency unknown — proceeding with reload" on every break end. Worth measuring first in Firefox, because it decides whether a clean break ends with or without a black flash.
4. **Frame-count checks** (`getVideoPlaybackQuality().totalVideoFrames`: wedge check 4172, skipped-reload check 684, 714). With `privacy.resistFingerprinting` Firefox reports synthetic values, which could make the checks misfire or never fire (*unverified*).
5. **Worker console.** The key lines come from the worker; a Firefox harness must confirm it receives worker console output (assert on `hookWorkerFetch (vaft)`).
6. **Injection route.** The script must run in the page's own context before Twitch creates its worker. With uBO that is a scriptlet; with a userscript manager on Firefox, Twitch's CSP can affect page-context injection (*unverified; check the start-up lines appear*). The README notes Greasemonkey does not work.
7. **The repo's only automated capture tooling is Chrome-only** (CDP). There is no Firefox equivalent of `capture-har.js --inject`.
8. FrankerFaceZ's `document.hidden` override is not installed on Firefox (per the maintainer's note), so `isDocumentHidden()` is harmless there, but FFZ's audio compressor element swap (4427) applies on any browser.

### 7.5 Silent failure modes (no log, ads play)

- Unknown variant URL (2218).
- A non-string `fetch` argument in the worker (912).
- A renamed ad marker (only the canary).
- `Ads will leak due to missing resolution info` exists but has no `[AD DEBUG]` prefix (2468).
- A variant without `RESOLUTION` is registered in `StreamInfosByUrl` but not in `Urls` (1004-1020), which leads to that same unprefixed line and strip-only handling.

### 7.6 Session and state observations

- The master is pinned: as long as the first variant URL of the cached master answers 200, a re-requested master (after a hard reload with a refreshed token) is **discarded** and the old one is served (966-985, 1093). So `refreshAccessToken: true` opens a new session at Twitch that the player then never uses. This follows from the code; whether it helps or hurts ad treatment is not established.
- `V2API` is one global per worker, not per stream (952).
- `HasTriggeredPlayerReload` is one global flag consumed by whichever stream polls next (2222-2225).
- `BackupEncodingsM3U8Cache` is declared as an array and used as a map keyed by player type (207, 2782).

### 7.7 The conflict guard

`window.twitchAdSolutionsVersion >= ours` skips the newer-or-equal case only (43-46). A higher-numbered script loading **after** a lower one installs a second set of hooks, relying on `getCleanWorker` to drop the first Worker wrapper; the first script's fetch hook, XHR hook and monitor loop keep running. Release (222) plus testing (812) installed together is the realistic case.

### 7.8 `twitchAdSolutions_reloadCooldownSeconds` does nothing but change a log line

`ReloadCooldownSeconds` is read only at 3534-3535 to compute `tooSoonSinceLastReload`, which is used only to decide whether to print `Skipping reload — last reload was Ns ago (cooldown: ...)` (3567-3569). `shouldReload` (3552) does not consult it, and no main-thread path reads it. The README, `CLAUDE.md` ("Reload cooldown — 30s default, auto-escalates to 90s") and `comparison.md` describe it as an active limiter. The in-code comment at 3548-3551 says the end-of-break reload bypasses the cooldown on purpose and that the cooldown "still gates buffer-monitor and other cascade-risk paths", but no such use exists in the release file.

### 7.9 Stale documentation found while verifying

- `README.md`: `twitchAdSolutions_pinBackupPlayerType` default given as `false`; the code default is `true` (125). Backup order given as `site → popout → mobile_web → embed`; the list has seven entries (77-98).
- `DEBUG.md`: sample lines show `signifiers: stitched, stitched-ad, X-TV-TWITCH-AD` and unprefixed `Blocking midroll ads (embed) — backup found in 137ms`; the strings `FetchRequest timed out` and `GQL response format changed` do not exist in the code.
- `comparison.md`: "Multiple ad signifiers: Yes (4)", "Visibility/hidden override: Yes", "hasFocus override: Yes", "Failed backup type retry (15s)"; the code has 3 signifiers, no visibility spoofing (5785-5788) and a 5 s lockout (2775).
- `CLAUDE.md`: buffer monitor "polls player state every 1-3s" (it is 0.6 / 1.8 s); "Reload cooldown" as above; test-suite runtime "about 0.3s" (about 14 s on this machine).
