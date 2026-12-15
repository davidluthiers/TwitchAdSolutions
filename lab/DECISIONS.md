# Decisions and test rounds

## 14 Dec 2026 — where upstream stands

- Since about 25 Nov 2026 Twitch decides ads per playback session, keyed on the viewer, not on the player type. Every new token (a backup stream, a reload) is a new session that can get its own ad. vaft's backup search therefore mostly finds ad-laden streams, blanks one, and the viewer sees a black picture with a loading circle for the length of the ad. Sources: `notes\02-evolution.md`, `notes\03-techniques.md`.
- Reproduced here, logged out, Firefox 162, upstream 68.5.136: on channels serving pre-rolls, 8 of 8 backup types carried the ad and the picture was black for 15 to 34 s (8 loads on `pokealexvgc`, 2 on `opoartstudy`, stock upstream or our build falling back to upstream's path).
- Logged-out loads rarely get an ad at all: 2 of the 12 live channels in the hunt below, 1 of 8 in the first scan, both with vaft's `popout` rewrite turned off.

## 14 Dec 2026 — decisions

- **Patch layer, not edits.** Upstream commits many times a day across four hand-synced copies of a 6,400-line file. Editing them would make every merge a conflict. `build.py` patches by anchor and stops when an anchor is gone.
- **Live-archive fallback, tried first on every break** (`ArchiveFallback = 'first'`). Replaced as the default on 15 Dec 2026 by live-first, below; the reasoning about the recording itself stands. The channel's in-progress recording lists no stitched ad and shares the live stream's timestamps (Purple AdBlock's measurements, 10 to 11 Dec; confirmed here on 3 channels with `archive_probe.py`). First, not last, because the backup search costs about 4 s and several tokens per break and now usually fails, while the recording costs no token during the break. Cost: the stream runs 10 to 25 s behind live during the break and the picture starts at a lower quality for about 10 s after each restart.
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

## 15 Dec 2026 — the owner's requirements, and what changed (fork 0.2.0)

The owner's terms after reading round 1: a delayed stream is not acceptable as the normal case (a short delay is tolerable only if the stream then returns to real time without a visible seam), and a long low-quality stretch is "ok but not great". Before late November his setup gave about 5 s of lower quality and then source quality, live, on every break. That was upstream's backup swap while Twitch still handed out ad-free backup sessions.

What cannot be changed: the recording is published in finished 10 s segments, so it is never closer than about 10 s to the live edge, and during a stitched ad no session of that viewer has live media. So "live and ad-free during the break" needs another session that has no ad at that moment; the recording can only stand in while there is none.

- **Live first (`ArchiveFallback = 'last'`, the default).** Upstream's backup search runs first. An ad-free backup is served at the live edge exactly as before. Only when there is none does the player go to the recording, and it leaves it for a live backup the moment one is ad-free, or for the main stream at break end. Both exits are a restart onto a live playlist, so the delay ends there (buffer ahead back to about 1 s in every run below).
- **Search budget, 1.2 s.** Upstream asks one type after another (about 0.5 s each) and the player gets no playlist meanwhile. When the first types are not ad-free and the recording is ready, that poll is cut short and the recording takes over. Measured: the recording took over 1.9 to 2.4 s into the break instead of 3.9 to 4.7 s.
- **The search runs in the background while the player is on the recording** (a shadow call of `processM3U8`, at most every 2 s, never two at once). First cut without it: every playlist request waited for a full search, and a player just restarted onto the recording froze 4.5 to 7.5 s. With it: 1.0 s or less.
- **Source quality on the recording (`ArchiveQuality = 'sticky'`).** After a restart the player starts on its lowest rung; on 10 s segments that was about 10 s of 360p. Every rung is now answered with the quality that was playing before the break (the top one of the playing codec when the break is at page open). Measured: 12.5 to 13 s of 360p with `follow`, 2 to 3 s (the exit restart only) with `sticky`, no extra stall.
- **Logged-in mobile candidates first (`SignedInMobileBackups`).** For a logged-in page, `site` on the android and ios platforms asked with the login go to the front of the search. Purple AdBlock measured those ad-free at 26 of 27 logged-in mid-rolls on 11 Dec, at source quality, and ad-laden on 6 Dec, so this may flip again. It cannot be tested logged out; it costs two token requests per search when it does not work. This puts requests carrying the owner's login into the search, which upstream did by default until 9 Dec.

### Round 2 results (logged out, Firefox 162 headless, fake breaks with `--simulate`)

| Fake break | Channels | Picture still, whole break | At 720p of about 65 s |
|---|---|---|---|
| every backup ad-laden 40 s, recording first (`first`), sticky | theburntpeanut, summit1g | 1.5 s, 2.5 s | 58 s (2 s at 360p) |
| every backup ad-laden 40 s, live first, search in the playlist path (first cut) | same | 5.0 s, 8.0 s | 62.5 s |
| every backup ad-laden 20 s, then a backup ad-free 20 s, live first with background search | same | 3.0 s, 1.5 s (three moves: onto the recording, onto the live backup, back to main) | 62 s |
| no recording (amouranth), every backup "ad-laden" 20 s | amouranth | 4.5 s, upstream's path, no errors | n/a |

A fake break cannot give a backup a real ad, so the hold and recheck that upstream runs on real ad-laden sessions are not exercised by these rounds.

### Owner's field result, fork 0.1.0 through uBlock Origin (logged in)

The build loads through `userResourcesLocation` (`loading (fork 0.1.0 …)` in the console). First real break, on `amouranth`: no recording in progress there, no ad-free live source, so the countdown banner on a black picture ("returns in about 29s").

### Open (15 Dec)

1. Still no real ad on a channel with a usable recording, and nothing logged in under test here. The owner's console lines from real breaks are the only evidence for the logged-in candidates.
2. A channel with no recording and no ad-free live source still shows a black picture for the length of the ad. Candidates not tried yet: Twitch's own picture-by-picture session, a session opened before the break, the page's own token type.
3. At the exit the player jumps from the recording to the live edge, so the seconds in between are skipped. Not measured how visible that is with sound.
