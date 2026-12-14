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
| `lab\src\archive.js` | The live-archive fallback (three worker functions). |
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
python lab\harness.py <work-dir> --variant=ours,stable --channels=a --seconds=110 --simulate=1,25,40  # fake break at 25s for 40s
```

- It starts its own headless Firefox on a throwaway profile, one per trial, logged out. The owner's Firefox is usually running: the harness stops only its own instance (matched by profile path), is muted (`media.volume_scale` 0.0), and refuses to start while a Firefox update is waiting (starting any copy would install it under the owner's open browser).
- A second run at the same time needs its own `<work-dir>` and `LAB_PORT`.
- Variants: `none`, `stable` and `testing` (upstream's), `ours`, or a path to a script. Variants are interleaved per channel, because ad load differs by channel and by minute; one trial proves nothing.
- Each trial folder holds `samples.jsonl` (player state twice a second), `page-console.log` (vaft's `[AD DEBUG]` lines from page and worker, timestamped), `net.log`, and screenshots. Look at the screenshots before trusting a number.
- Logged-out viewers rarely get ads (1 channel in 8 on 14 Dec 2026), and vaft's default `popout` rewrite avoids most of those: pass `--ls=twitchAdSolutions_playerType=site` to exercise the blocking path.
- `--simulate` uses vaft's own `simulateAds(n)`: the main playlist counts as ad-laden and backup number `n` is accepted. It tests the switch into and out of a source, not Twitch's ads, and it cannot make every backup ad-laden.
- Twitch's own "Anuncio" label can stay on screen after a blocked break while the live stream plays, so `ad_label_s` is only an ad measure for the `none` variant.

## State (14 Dec 2026)

Fork 0.1.0: live-archive fallback, default on (`twitchAdSolutions_archiveFallback` = `first` or `off`). See `lab\DECISIONS.md` for what is measured and what is still open.
