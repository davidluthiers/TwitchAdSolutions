# AGENTS.md — TwitchAdSolutions (davidluthiers fork)

Private-use fork of `ryanbr/TwitchAdSolutions` (itself the continuation of the archived `pixeltris` repo): a client-side script that blocks Twitch stream ads, used in Firefox through uBlock Origin. Remotes: `origin` is the fork, `upstream` is ryanbr. Files and comments are in English.

`CLAUDE.md`, `DEBUG.md`, `CHANGELOG.md` and everything outside `lab\` and this file are **upstream's**. `CLAUDE.md` is the upstream maintainer's notes: a useful reference on vaft's internals, not instructions for this fork.

## Rules

- **Never edit upstream's files.** Our changes are a patch layer: `lab\build.py` applies anchored replacements to `vaft\vaft.user.js` and writes `lab\build\`. That keeps `git merge upstream/master` clean, and a patch whose anchor upstream changed stops the build by name instead of vanishing.
- Code in `lab\src\` is serialized into the Web Worker with `fn.toString()`: it may use only names that exist in the worker blob, never `window` or `document`, and every new function must be added to the blob list in `build.py` (patch "blob: functions"). A miss is a `ReferenceError` mid-break, which the viewer sees as a dead player.
- Keep `core.autocrlf` false in this clone: upstream's `tests\extract.js` needs LF.
- The addon is not signed until the script is settled (signing takes a version number each time). Until then it is loaded through uBlock's `userResourcesLocation`, a userscript manager, or the test harness's temporary addon.
- After any change: `python lab\build.py`, `node lab\test_archive.js`, `node tests\test.js`, `node tests\test-shipped.js`, then a harness round.

## Layout (ours)

| Path | What |
|---|---|
| `lab\src\archive.js` | The live-archive fallback (worker functions; the list is `ARCHIVE_FUNCTIONS` in `build.py`). |
| `lab\build.py` | Patch layer and build. Outputs `lab\build\ours.user.js` (userscript) and `lab\build\ours-ublock-origin.js` (uBlock scriptlet resource). |
| `lab\test_archive.js` | Tests for our code, run on the source and the built files. Mutation-checked: when adding a test, break the code and see it fail. |
| `lab\harness.py` | Real-Firefox test rounds (below). |
| `lab\archive_probe.py` | No-browser check of a channel's recording: exists, token, master, ads listed, lag behind live. |
| `lab\notes\` | The three studies of 14 Dec 2026: `01-architecture.md` (how vaft works, with line references), `02-evolution.md` (history, open issues, what was tried), `03-techniques.md` (what other projects do and what still works). |
| `lab\DECISIONS.md` | Decisions with their why and date, and the results of each test round. |

## Test rounds

```
python lab\harness.py <work-dir> --variant=none,stable,ours --channels=a,b --seconds=75
python lab\harness.py <work-dir> --variant=ours --auto=14 --ls=twitchAdSolutions_playerType=site      # hunt for real ads
python lab\harness.py <work-dir> --variant=ours --channels=a --seconds=105 --simulate=99@25,1@45,0@65  # fake break: no clean backup at 25s, one at 45s, over at 65s
```

- It starts its own headless Firefox on a throwaway profile, one per trial, logged out. The owner's Firefox is usually running: the harness stops only its own instance (matched by profile path), is muted (`media.volume_scale` 0.0), and refuses to start while a Firefox update is waiting (starting any copy would install it under the owner's open browser).
- A second run at the same time needs its own `<work-dir>` and `LAB_PORT`.
- Variants: `none`, `stable` and `testing` (upstream's), `ours`, or a path to a script. Variants are interleaved per channel, because ad load differs by channel and by minute; one trial proves nothing.
- Each trial folder holds `samples.jsonl` (player state twice a second), `page-console.log` (vaft's `[AD DEBUG]` lines from page and worker, timestamped), `net.log`, and screenshots. Look at the screenshots before trusting a number.
- Logged-out viewers rarely get ads (1 channel in 8 on 14 Dec 2026), and vaft's default `popout` rewrite avoids most of those: pass `--ls=twitchAdSolutions_playerType=site` to exercise the blocking path.
- `--simulate=DEPTH@SECONDS,...` calls vaft's own `simulateAds(depth)` at each time: the main playlist counts as ad-laden and backup number `depth` is the first accepted; 90 or more means every backup counts as ad-laden (our build only); 0 ends the break. It tests the moves between sources, not Twitch's ads: no backup gets a real ad, so upstream's hold and recheck of ad-laden sessions do not run.
- Pick channels that are live with a recording in progress (`python lab\archive_probe.py <channel>`: `status` RECORDING and `vod_master_status` 200); the directory changes by the hour.
- Twitch's own "Anuncio" label can stay on screen after a blocked break while the live stream plays, so `ad_label_s` is only an ad measure for the `none` variant.

## State (14 Dec 2026)

Fork 0.2.0 (15 Dec 2026): live sources first, the channel's live recording only while none is ad-free, source quality kept on it. Options, all `localStorage` keys on twitch.tv: `twitchAdSolutions_archiveFallback` (`last` default, `first`, `off`), `twitchAdSolutions_archiveQuality` (`sticky` default, `follow`), `twitchAdSolutions_signedInMobileBackups` (`false` to turn off), `twitchAdSolutions_archiveRestart` (experiment). The owner's rule: no lasting delay; the recording is a stand-in, never the normal case. See `lab\DECISIONS.md` for what is measured and what is still open.

The owner loads `lab\build\ours-ublock-origin.js` from the fork's `master` through uBlock's `userResourcesLocation`, so a push to `master` is a release to his browser (after uBlock refetches it). Build and run the tests before every push.
