# Decisions and test rounds

## 14 Dec 2026 — where upstream stands

- Since about 25 Nov 2026 Twitch decides ads per playback session, keyed on the viewer, not on the player type. Every new token (a backup stream, a reload) is a new session that can get its own ad. vaft's backup search therefore mostly finds ad-laden streams, blanks one, and the viewer sees a black picture with a loading circle for the length of the ad. Sources: `notes\02-evolution.md`, `notes\03-techniques.md`.
- Reproduced here, logged out, Firefox 162, upstream 68.5.136: on channels serving pre-rolls, 8 of 8 backup types carried the ad and the picture was black for 15 to 34 s (8 loads on `pokealexvgc`, 2 on `opoartstudy`, stock upstream or our build falling back to upstream's path).
- Logged-out loads rarely get an ad at all: 2 of the 12 live channels in the hunt below, 1 of 8 in the first scan, both with vaft's `popout` rewrite turned off.

## 14 Dec 2026 — decisions

- **Patch layer, not edits.** Upstream commits many times a day across four hand-synced copies of a 6,400-line file. Editing them would make every merge a conflict. `build.py` patches by anchor and stops when an anchor is gone.
- **Live-archive fallback, tried first on every break** (`ArchiveFallback = 'first'`). The channel's in-progress recording lists no stitched ad and shares the live stream's timestamps (Purple AdBlock's measurements, 10 to 11 Dec; confirmed here on 3 channels with `archive_probe.py`). First, not last, because the backup search costs about 4 s and several tokens per break and now usually fails, while the recording costs no token during the break. Cost: the stream runs 10 to 25 s behind live during the break and the picture starts at a lower quality for about 10 s after each restart.
- **The player is restarted (pause and play) on entering and on leaving the recording.** Measured, one channel, simulated 40 s break: picture still 1.0 s with both restarts, 12.5 s with none, 13.5 s with the exit restart only.
- **HEVC/AV1 streams keep upstream's path** for now: the recording's codec match on those is untested.
- **Subscriber-only recordings are not read.** Twitch answers `vod_manifest_restricted` for them. Building their playlist address by hand would work around a paid restriction, which is a different thing from skipping ads, so this fork does not do it. Those channels fall back to upstream's backup search.
- **Countdown when there is no ad-free source.** The banner says the stream returns in about N seconds, from the ad end Twitch declares in the playlist plus 4 s for the break-end polls. On one real 20 s pre-roll it read "about 11s" at 11 s and the picture returned at 23.8 s.
- **The addon is not signed yet** (owner's decision): delivery is uBlock's `userResourcesLocation`, a userscript manager, or the harness's temporary addon.

## 14 Dec 2026 — round 1 results (logged out, Firefox 162 headless)

| What | Result |
|---|---|
| Recording available (hunt, the directory's top 14 as served in Spain; 2 were not live when opened) | of 12 live: 5 ready, 4 no recording in progress, 3 subscriber-only (403) |
| Simulated 40 s break served from the recording (`elxokas` fMP4, `baitybait` TS) | picture still 1.0 s and 1.5 s in total; 360p or 160p for about 10 s after the entry restart, then 720p; back on live within 1 s of the exit restart |
| Same simulated break, upstream with a clean backup | picture still 1.0 to 1.5 s (the case upstream handles well; simulation cannot make every backup ad-laden) |
| Real pre-rolls caught with our build | 2 channels, both subscriber-only recordings: black 22 s and 34 s, as upstream |
| Real ad on a channel with a usable recording | **none caught yet** |

## Open

1. The recording path has not met a real ad. It needs either many more logged-out loads or the owner's logged-in browsing (mid-rolls).
2. Logged-in behaviour is untested here; upstream's reports say logged-in viewers get more mid-rolls and their backups are ad-laden more often.
3. Twitch's own "Anuncio" label stays on screen after a blanked break while the live stream plays (seen with upstream on `pokealexvgc`). Not handled yet.
4. Page token as `embed` instead of `popout` (Purple's 11 Dec numbers favour it; upstream's 3 Dec numbers favour `popout`). One load each here on two channels: `popout` 1 ad of 2, `embed` 2 of 2. Too few to decide.
5. A recording that exists but lags or stops: guarded (must reach the live window, must keep growing), tested only with stubs.
6. The uBlock scriptlet build (`ours-ublock-origin.js`) parses, keeps uBlock's resource rules, and its body served one simulated break through the harness (picture still 2.0 s). It has not been loaded through uBlock Origin itself.
