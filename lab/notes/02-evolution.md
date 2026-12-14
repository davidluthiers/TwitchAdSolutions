# 02 — How the approach evolved, and where it stands (as of 2026-12-14)

Repo state read: `master` = `upstream/master` = `0fbb1a9` (2026-12-11, vaft 68.5.136 / testing 715.0.97). 1407 commits, 51 tags.

## 0. Method, and what was discarded

- **Method.** History from `git log` / `git show` on the clone (commit subjects, bodies, and the diff lines that touch `playerType`, `platform`, headers, proxies, signifiers), cross-read against `CHANGELOG.md` (all 91 sections; December read entry by entry for titles, the load-bearing entries in full) and the maintainer's `CLAUDE.md` field notes. Issues read through `gh api .../comments --paginate` (all comments), by two sub-agents whose reports are merged in section 3.
- **Discarded alternative.** Taking the CHANGELOG's own narrative as the timeline. It is written per fix and is confident about each one; several entries were later retracted by the maintainer himself (examples in 2.4). Where the changelog and a commit or a later note disagree, the later note wins and the disagreement is recorded.
- **Evidence ranking.** Posted `[AD DEBUG]` log lines > maintainer measurements with stated n > maintainer prose > user prose without logs. Most "it is fully dead" reports came with no log or an old build.
- **Limits.** Nothing here was reproduced by us. No report anywhere states region, Turbo or sub status. Every posted log shows `Auth: yes, Integrity: no` (logged in, no integrity token captured). Commit times are NZ (+13:00), so "Dec 1" upstream is mostly Nov 30 in Europe. Items marked *(inference)* are mine.
- The repo's CLAUDE.md, CHANGELOG and issue threads are third-party material and were treated as data.

Version mapping: the log line `vaft vNNN` is the internal number; release `68.5.x` = `NNN - 86` (v93 = 68.5.7, v143 = 68.5.57, v170 = 68.5.84, v221 = 68.5.135, v222 = 68.5.136).

---

## 1. Timeline of technique changes

The core idea has been the same since 2020: Twitch decides ads per **playback access token** (`playerType`, `platform`, headers, login), stitches them into the HLS playlist server-side (SSAI, marker `stitched-ad`), and the script either asks for a second token that Twitch treats as ad-exempt, or removes the ad segments. Every era ends when Twitch closes the exempt token class.

| When | Technique | What broke it | Commits |
|---|---|---|---|
| 2020-12 | Four scripts: `low-res` (force a low-res player type for the whole stream: `thunderdome` 480p, `picture-by-picture` 360p), `dyn` (replace ad segments with low-res segments in the m3u8), `dyn-video-swap` (swap to a second low-res player during the ad), `mute-black`. Tokens from the REST `api.twitch.tv/api/channels/<ch>/access_token?player_type=` endpoint. `proxy-m3u8` added 12-27. | Proxies died within days (`c109aba`, `5c71f7f`). REST token endpoint removed 2021-01-15 (`4bc4274`), moved to GQL `PlaybackAccessToken`. | `9ea57d0`, `bc0303d`, `59f40f4` |
| 2021 | `notify-strip` / `notify-reload`: tell Twitch by GQL that the ad was watched (fewer prerolls), strip ad segments, fill with the `picture-by-picture` low-res stream; force `site`; rolling `X-Device-Id`. `bypass` (Oct): a magic device id `twitch-web-wall-mason`. | `bypass` patched within weeks (pixeltris #49; `5d42523`). | `c3e1ee3`, `f37af09`, `6be4c53` |
| 2022-03 | `vaft` added = the "Video Ad-Block, for Twitch" extension as a script: `site` main, backups `thunderdome` 480p, `pop_tart` 480p, `picture-by-picture` 360p. `notify-swap` for Firefox freezes. | 2022-08: low-res types began showing the "commercial break in progress" screen (pixeltris #81, #83), out of A/B by 08-25. | `bd96135`, `7d58144`, `d78340c` |
| 2022-08..11 | vaft "hybrid": backup `embed` (Source), then `proxy` (TTV LOL `api.ttv.lol`), then `thunderdome`. All notify/low-res/bypass scripts deleted. `video-swap-new` added with `embed` as backup. | TTV LOL proxy disabled a week later (`338dadc`); proxy code finally removed 2024-04. | `51ae5b1`, `14e2b26`, `7ea1ddf` |
| 2023-06 | Twitch required `Client-Integrity` on token requests: header captured from the page and replayed. 360p fallback from level3tjg: `autoplay` requested as `platform: ios`. Fix for logged-in users. | — | `05c023f`, `6a14447`, `ccfcc71` |
| 2024 | Plumbing only: React internals (`9bd481a`), Twitch started using several workers so the hook is injected into every worker (`044d1fb`, also `PlayerType3 = site`, `PlayerType4 = autoplay`), worker validity checks, TwitchNoSub conflicts. | — | `044d1fb`, `144bc99`, `43a0397` |
| 2025-06 | Backup token requests failed with a server error on Chrome user agents: requests moved from Worker scope to window scope (browser-inserted headers differ). Twitch then checked `Brave` in `Sec-Ch-Ua`: backup switched to `picture-by-picture`, userscript spoofs the header through `GM.xmlHttpRequest`. Firefox was not affected. | — | `e23eae6`, `ad58a85`, `69a2e17` |
| 2025-10 | Low-res stream stopped working: token platform `ios` → `android`; backup lists `autoplay`, `picture-by-picture`, `embed`; `parent_domains` stripped; forced `site`. Then the vaft rewrite (buffering mitigation, 2K/4K HEVC handling). | — | `53c1832`, `7240e98`, `7bc595f`, `598cfb2` |
| 2025-11 | v2 usher endpoint (`ed898b7`). 11-14: Twitch started validating backup types and `embed` leaked ads: non-`site` tokens sent with only `Client-Id` + `X-Device-Id` (`8d37319`, later reduced to an unused `-ALT` variant). 11-20: **ad stripping added to vaft and video-swap-new as the fallback**, new `strip` script (`9cae451`). 12-23: forced player type `site` → `popout` (`914f4ec`). | pixeltris stopped watching Twitch (#492, #497); repo archived after 2026-02-28 (`f8f8670`). Final pixeltris vaft list: `embed`, `popout`, `autoplay`(android). | |
| 2026-03 | ryanbr fork: `[AD DEBUG]` logging, more signifiers (`f9b3f33`), recovery-segment cache so an all-stripped playlist is not empty (`acb2847`), failed-type tracking (`883ab16`), pinned backup type (`c8ee539`), `mobile_web` added (`2493c8a`), separate `vaft_testing` build (`01b3b7a`). v42.0.0 on 03-24. | — | |
| 2026-04 (early) | Twitch moved accounts to **client-side ads (CSAI)** with SSAI markers still in the playlist ("since ~April 4th", #43). Each post-ad reload fetched a new token and triggered another ad: a reload cascade. Reload cooldown (v47), skip reload when nothing was stripped (v50), CSAI fast path (v58, #90). | | `v47`..`v58` |
| 2026-04 (mid) | **All four Source types (`embed`, `site`, `popout`, `mobile_web`) ad-laden at once on prerolls** (#127 04-15, #129 04-16), while `autoplay` was still clean the same day. Response: early reload on freeze (#94, #130, #134), soft vs hard reload split (`ee59588`, `b67329e`, `4fdf438`), `autoplay` removed (v58.0.1) then re-added as last resort `PreferLowQualityBackup` (`19bce1d`, default on `cc86f5e`), `BackupSwapFirst` = swap to a backup first, strip only if none is clean (`119ea93`, v63.0.0, called an architectural shift to the TTV-AB style), `embed` moved last because its token returns GQL `server error` from the twitch.tv origin (`6fdae4f`). | | |
| 2026-05 | `FastAutoplayFirstTry` (`0bf0efa`, default on `62dc8fc`): the changelog states that by May every observed channel ended every break on the 360p `autoplay` backup, i.e. the Source tier was already exhausted on every break. Ad-completion beacon spoofing shipped on release (`acfaf33`) and switched off four days later for fear it fingerprints (`fd2663a`). | | v64..v68.3 |
| 2026-06..08 | Hidden-tab recovery (`1219c86`), iOS soft reload (`e408324`). **~07-14: Twitch renders separate `<video>` ad elements beside the player and in chat, outside the m3u8** (#247, #249): hidden/muted by host match (`61bb1e5`). AV1 treated like HEVC (`d365018`). Last release 68.5.7 on 08-27, then no commits until December. | | |
| 2026-11 (late) | Field: from about 11-25 users see ads on every type (#268, LibreWolf user in #268 "last week"); chardido/twizen-adblock measured on 11-26 that every `web`-platform token receives the stitched break while `site` + `platform: ps4` was clean on 41/41 preroll channels. | | |
| 2026-12 | See section 2. | | |

Ad detection over the same period: one substring (`stitched`) under pixeltris; widened to nine signifiers in v46; narrowed to four in v61 (`20ac01f`) after false re-entries; three since 68.5.44 (`fca02d8`), of which only `stitched-ad` / `twitch-stitched` ever fire (61 of 61 ad polls in 4,664 captured playlists; `EXT-X-CUE-OUT` 0 of 4,664; the URL patterns `/adsquared/`, `/_404/`, `/processing` 0 of 349 real ad URLs).

---

## 2. The December 2026 burst (361 commits, 12-01 to 12-11)

### 2.1 What triggered it

Three things overlap, and the maintainer's changelog only names the first clearly:

1. **Three months of backlog.** #266 "future updates?" (10-28), #267, #268, #245, #255, #249 had sat unanswered since August. The first 46 commits on 12-01 are a flush: ports from the testing build and from forks (xBandaku, rrro0orrr, Helli24, twizen-adblock, TTV-AB), old bug fixes, a test rework.
2. **A real Twitch change (late Nov to ~Dec 10)**, section 2.3.
3. **Regressions shipped inside the burst**, which account for part of what users reported:
   - **68.5.29 (`6c553f1`, 12-01) made backup tokens signed-in.** Until then a header-reading bug meant `Authorization` was never captured, so every backup token went out unauthenticated; Twitch accepts that. From 68.5.29 to 68.5.125 backups carried the login, integrity token, session id and device id. The maintainer's own later reading (68.5.124 notes): if Twitch decides ads per account, every backup now got the account's ad. Reverted in effect by signed-out tokens on 12-09.
   - **video-swap-new's backup search had been dead since 2026-05-14**: a cleanup (`ac39c6f`, #210) removed a parameter still in use, every backup token request threw `ReferenceError: playerType is not defined`. Fixed in 1.105 (`ca4e497`, 12-03). #268 was first blamed on Twitch, then on this.
   - **68.5.34 broke playback on every ad break** for about an hour (five functions not serialized into the worker blob; fixed in 68.5.36, `1a6b20e`).
   - **The master uBO file did not parse** between 12-01 and 12-02 (blank lines and a `*/` inside a regex; uBO cuts a resource at the first blank line; fixed by PR #276 and `b03b160`). #331: bare `//` lines broke other sites when the file was added as a filter list (fixed 68.5.82).
   - **68.5.84 (`94712d6`, 12-06) skipped the end-of-break reload by default** and left some players frozen after the break; repaired over 68.5.85, .90, .93.

### 2.2 Day by day

| Day (NZ) | Commits | vaft | What changed |
|---|---|---|---|
| 12-01 | 46 | 68.5.8 → .35 | Backlog flush. `site-PS4` backup (platform suffix, prerolls only, from twizen). Fetch-hook hardening (.29). Hidden-tab false reloads fixed (.31, #270). Tests now run against the shipped files. In-page playlist capture flag. |
| 12-02 | 83 (with merges) | .36 → .57 | Capture tooling (`tools/capture-har.js`, `fixture-from-polls.js`, `capture-pod.js`); 15 headless captures, 4,664 playlists; signifiers pruned; pod length read from `POD-FILLED-DURATION` instead of `podLength * 30`; several redaction fixes (captures leaked IP, session ids, a token); uBO parse fixes. Tag v68.5.57. |
| 12-03 | 50 | .58 → .70 | FFZ interactions (#270, #245). Whole-pod fixtures. Logged-out scans. video-swap-new 1.105 backup fix. |
| 12-04 | 30 | .71 → .81 | **Hold** when every backup has ads (.74, `9c9dc0a`): stop re-searching and reloading, because each new token is a new session with a new ad. End the break on Twitch's live marker (.76). **Early release** of the finished ad block (.79, default .81). |
| 12-05 | 4 | .82 | #331 filter-list fix. |
| 12-06 | 57 | .83 → .102 | Skip end-of-break reload (.84) and its repairs; a dozen log-only versions to explain the 360p freeze; `channel_home_live` and `dashboard` backups (.100, from TTV-AB 31.0.0). Testing: `SameCodecBackup`, in-ad freeze reload removed. |
| 12-07 | 49 | .103 → .115 | Auto quality kept (#342), background-tab resume (#255), `site-IOS` backup (.112, from AdGuard Extra). Testing: held-session recheck (TTV-AB 32.0.0), signed-out backup tokens opt-in (#338). Tag v68.5.112. |
| 12-08 | 22 | .116 → .123 | Held-session recheck to release (.116). `site-PS4` removed (.117). A backup whose ad is over counts as clean (.118). `ax-overlay` hide added, redone, removed (.119, .120, .122). **Hold main with its ad blanked when the backup is a separate session numbered from 0** (.123). Tag v68.5.123. |
| 12-09 | 17 | .124 → .133 | Signed-out backup tokens opt-in (.124, 11:10) then **default on** (.126, 17:02). All-ad hold 20s → 10s (.125). Refuse backups far behind or ahead of main (.127, .130). Tag v68.5.130. |
| 12-10..11 | 3 | .134 → .136 | Recheck held sessions while main is held; keep the hold when a recorded session is about to come clean; honest wording for the "360p fallback" line (#339). |
| 12-12..14 | 0 | | No commits, no maintainer comment on #370 or #402. |

### 2.3 What Twitch appears to have changed (late Nov / Dec 2026)

In order of how well each is evidenced:

1. **Every new viewer session gets its own ad decision, and a session opened during a break gets its own preroll within seconds.** Fixture `midroll-pageopen-2026-12-03.json` holds a second session opening on its own 30s `PREROLL` during the main midroll. Field logs on 12-06: a fresh backup session stays clean 3–7s (4–6s typical), then gets its own ad. TTV-AB #114 caught one 0.3s after a reload. Consequence: a player reload, or a fresh backup token, restarts an ad rather than escaping one. This inverts the assumption behind every reload-based recovery written since April.
2. **No playerType on the `web` platform is exempt any more.** `site`, `popout`, `mobile_web`, `embed` dirty by 12-02 for signed-in users (#270), consistent with twizen's 11-26 measurement and #268 (11-25). `autoplay` (360p, platform android) still clean on 12-02/03 (#270, v93 and v145), **dirty by 12-05** (#338, v170). Added types `channel_home_live`, `dashboard`, `site-IOS` are accepted at full quality and are no cleaner; `site-PS4` was clean on prerolls 11-26 to 12-01 and dirty on 12-07 and 12-08. By 12-10 a log shows eight types each with its own, shorter pod (#339, iMarbot).
3. **Signed-out backup tokens: a short-lived window.** Clean for `embed`, `popout`, `autoplay` on 12-06 (jackboykin); clean `site` at 1080p60 on 12-09 for the maintainer on the first break, then on the second break "every backup got its own 15s ad, ending 16–22s before main's 36s pod"; "not reliable" by 12-08 (jackboykin); all eight ad-laden with `signed-out token` on 12-10 (iMarbot). So signing out changes *which* ad a backup gets (its own, usually shorter), not *whether*.
4. **Backup sessions are numbered from `MEDIA-SEQUENCE` 0** while main is in the hundreds or thousands; splicing one into the player stalls it (42s pause in a 12-08 log). This is why 68.5.123 keeps main and blanks its ad instead. Whether this numbering is new is not established *(inference: it is a property of fresh sessions, newly exposed because backups are now fetched mid-stream rather than cached)*.
5. **Picture-by-picture sessions carry their own 5–6 ad pod** (5 of 5 on a 40-minute `hiimsky` scan, 12-07), so that old low-res escape is closed too.
6. **Format changes noted in passing:** the master playlist moved from one `#EXT-X-TWITCH-INFO` line to `#EXT-X-SESSION-DATA` lines (68.5.41); Twitch keeps a finished ad and its markers in the playlist ~30s after marking the stream live (basis of early release); pods disclose one ad at a time.
7. **Rollout was staged** ("in chunks", bytecomet 12-03; the same user sees different results by hour), so per-channel or per-cohort policy is likely *(inference)*.

Not a December change but still live: CSAI (April) and the separate `<video>` ad elements (July).

### 2.4 Converging or thrashing?

- **Diagnosis: converged.** By 12-04 the maintainer had the model in 2.3 (1) and it has held since. The capture tooling and fixtures are real progress and the first measurement-based work in the repo's history.
- **Break ending: converged, and a clear gain.** Live-marker break end plus early release ends a break ~20–26s sooner than waiting for markers to age out (11 of 11, then 15 of 15 field breaks).
- **Finding an ad-free stream: thrashing.** The backup list changed six times in nine days (`site-PS4` in on 12-01 and out on 12-08; `channel_home_live`, `dashboard`, `site-IOS`, testing `site-PS5`), each promoted on n=1 or n=2 and none shown cleaner than a fresh `site` session. Signed-out tokens went refused (12-06) → testing opt-in (12-07) → release opt-in → default, the last two six hours apart, on two field breaks. The all-ad hold went 20s → 10s on one log. An overlay hide was added, reworked and removed inside one day.
- **Self-corrections are frequent and candid**: "Twitch marks exactly one ad per pod" (written 12-02, retracted the same day, `642ab4d`); the #268 diagnosis (retracted 12-05); "the 18% was measured on a path production never takes" (`a05fcdf`); the FFZ mechanism "asserted without being verified" (68.5.27).
- **Net for users:** none of the reporters in #339, #370 or #402 confirmed an improvement through 68.5.136. The maintainer's last word (#339, 12-14): the part where every backup has its own ad "can't be removed without a source that has no ad". The script now degrades to: blank the ad on main, watch already-open backups, switch if one finishes ≥6s earlier, end the break on the live marker.

### 2.5 Testing build vs release (at `0fbb1a9`)

By diffing function names and option defaults in `vaft_testing.user.js` against `vaft.user.js` (1,339 differing lines, mostly comments and log text):

| Testing has, release lacks | Since |
|---|---|
| `site-PS5` backup candidate (after `site-IOS`) | 715.0.85 |
| `SameCodecBackup` default on: on HEVC/AV1 streams serve a same-codec backup directly, no reload onto AVC in or out (`isSameCodecVariant`) | 715.0.41 / .61 |
| No repeated backup search for the rest of a break once main is held (release still re-searches every 20s) | 715.0.84 |
| Hold-ending change with the held-session recheck (serving a rechecked session ends the hold) | 715.0.76 |
| `earlyReleaseMinLive` setting (release fixed at 2) | 715.0.36 |
| `Video timeline restarted` and `Ad server … answered HTTP N` log lines (`noteTimelineRestart`, `logOtherAdServerAnswer`) | 715.0.85 |
| No `pruneStreamInfos` (stream infos kept in arrays, never aged out) | old |

Release-only: `pruneStreamInfos`. `comparison.md` still lists "player error auto-recovery" as testing-only; no testing-only function for it remains *(not verified further)*. Rule stated in CLAUDE.md: testing-only changes commit straight to master, release changes go through PRs merged by the second account (`Fanboynz`).

---

## 3. Open issues on ryanbr's tracker

13 open, 27 closed. Issue and PR numbers share one sequence.

### #370 — "Vaft still showing ads for me" (sk8rslim, 12-06, 41 comments, last 12-13)
- **Setup:** vaft userscript 68.5.105, Chrome + Tampermonkey + BetterTTV, later uBO Lite; on 12-08 Firefox + uBO scriptlet "still doing the Stripping black screen thing".
- **No console log in the whole thread, and no maintainer comment.** Despite the title, what people describe is the black "(stripping)" screen, not a visible ad.
- **Mixed field reports:** OrangeJuicelol (12-07, uBO): drops to 360/480p instantly, no blank. sangohan: 3–5 minutes blank, and leaving early restarts the ad period (his claim); pop-out player clean after waiting; depends on channel (`pgl` always fails).
- **pixeltris "v16" episode (12-10..12):** the archived release pinned by tag URL worked for five users for hours ("0 ads or buffering", Firefox uBO + Tampermonkey; Violentmonkey on Brave), failed for four others, and "V16 is dead now" by 12-11.
- **Maintainer action, outside the thread:** `27a8df0` (68.5.126) signed-out backup tokens default on, citing this issue. After it: "last version still doesn't work" (12-10), "twitch has won this round so far" (12-13).
- **Other projects cited:** TTV-AB extension "working flawlessly for a few days" (L0u7, 12-10, no log); fork Helli24 PR #55 ported signed-out tokens plus a fresh `play_session_id` per backup (from TTV-AB 36.0.0) and a signed-in fallback after three unusable signed-out backups (xBandaku #90, TTV-AB 34.0.0).
- **Status:** open, unanswered.

### #339 — "Black screen and constant buffering when ads run during (stripping)" (djg007, 12-05, 17 comments, last 12-14) — the tracking issue
- **Setup:** vaft userscript 68.5.84, **Firefox**, Tampermonkey, 7TV + FFZ.
- **Two failures, separated by the maintainer on 12-06:** (a) black during "(stripping)" = no ad-free backup, a reset does not help because the new session also gets the ad; (b) stuck for good after the break = the 68.5.84 skipped-reload bug, fixed from 68.5.85.
- **Logs:**
  - bytecomet, 12-06 (Firefox by log format): five types ad-laden; `Blocking midroll ads (autoplay) — backup found in 2661ms (cold cache: 5 token fetches), variant 640x360 30fps avc1.4D401F (playing 1280x720)`; `Ad break stats: 58 all-stripped polls, freeze duration: 81.5s wall-clock`.
  - Colin-Ortlip, 12-06 (68.5.105, Chromium): eight types ad-laden (`site-PS4`, `site`, `channel_home_live`, `dashboard`, `popout`, `mobile_web`, `embed`, `autoplay`); `stripped 24 ad segments, duration: 48.9s … 8 backup type(s) had ads, 15 fresh token(s)`.
  - iMarbot, 12-10 (`vaft v221`, Chrome 158, Tampermonkey 5.5.1): `Backup stream (site-IOS) also has ads 1.7s into the break (20s pod, ends 9.9s before the main stream's ad)`; `Blocking ads (autoplay) — backup found in 4877ms (cold cache: 8 token fetches), signed-out token, variant 1920x1080 60fps avc1.64002A`; `Held session (site-IOS) ad over on two rechecks 22.7s into the break — serving it, no new token`.
- **Maintainer, 12-14:** every backup had its own ad; 68.5.116+ switches when a backup's ad ends well before main's ("black for ~18s of a 30s pre-roll, then 1080p"); 68.5.136 opens fewer sessions while waiting.
- **Open disagreement (iMarbot, 12-14, unanswered):** with `preferLowQualityBackup` on, vaft "claims to fall back to 360p but it actually doesn't", and pixeltris `video-swap-new` "consistently" gets an ad-free 360p stream. His own log supports the first half: the signed-out `autoplay` token returned a 1080p ladder, not the 360p one. Relevant difference *(inference from code)*: pixeltris video-swap-new asks for `autoplay` (platform android), `picture-by-picture`, `embed` with the page's login; ryanbr's video-swap-new asks only `popout`, `mobile_web`, `embed`, and ryanbr's vaft now asks `autoplay` signed out.
- **User confirmation of any fix:** none. Workaround from users: wait it out, or switch to 360p by hand and back.

### #338 — "Fails to find a backup stream to play over the ad." (klausschafer, 12-05, 10 comments, last 12-10)
- **Setup:** vaft uBO scriptlet, `vaft v170`, **Firefox**, 7TV.
- **Log (12-05, 2-ad preroll):** `Backup stream (site-PS4) also has ads`, likewise `site`, `popout`, `mobile_web`, `embed`, `autoplay`; `All backup player types ad-laden — taking autoplay as last-resort fallback, holding it for 20s instead of searching every poll`; `Early reload skipped — every backup type had ads, so a new session would too; holding the backup instead`; `stripped 16 ad segments, duration: 37.0s`; `13 all-stripped polls, freeze duration: 30.6s wall-clock`.
- **Chronology:** 12-06 jackboykin (author of `jackboykin/changeover`): signed-in tokens all serve ads; signed-out tokens for `embed`, `popout`, `autoplay` are clean (changeover `b71972f`, only `Client-ID`). ryanbr the same day: the break "worked as designed", and no signed-out tokens, because "a signed-in page fetching signed-out tokens for the same channel is an easy pattern for Twitch to spot". 12-07: testing opt-in anyway (PR #384, 715.0.71; drops `Authorization`, `Client-Integrity`, `Client-Session-Id`, random `X-Device-Id`; "still linkable by IP and the reused usher query"). 12-08 jackboykin: signed-out "now not reliable either". 12-09 TheAGames10 (old build v143): four hard reloads, each `Early reload result: still ads`, plus `DropChannelCampaignsProgress: failed integrity check` and `POST https://gql.twitch.tv/gql 400`. 12-10 bytecomet: fails "regardless of signed in video requests or not".
- **Status:** reporter never returned; the "couple of minutes" case was never logged; the 7TV-off test was not done.

### #402 — "Userscript (vaft or video-swap) installed through TamperMonkey: endless black screen with 'blocking ads'" (Esgw, 12-12, 3 comments, last 12-14)
- vaft 68.5.136, **Firefox**, Tampermonkey, AdGuard (no uBO), no other Twitch extensions; both vaft and video-swap-new. "Same with ublock + vaft" (hesshoss). gh10ltz (12-13): "vaft also hammers my cpu and causes the browser to exhaust resources, freeze, and sometimes crash". No logs, no maintainer reply. It shows the black screen persists on the newest build.

### #270 — "Weird ad blocking on twitch" (jthead9, 12-01, 21 comments, last 12-05)
- vaft 68.5.7 via uBO, Chromium-family, FFZ + BTTV. Two symptoms: blacked-out ad boxes beside the player (the July `<video>` ads, hidden by design), and the stream going black after tabbing out.
- **Logs (12-02 v93, 12-03 v145):** `Backup stream (site) also has ads`; `Contamination-aware reorder — trying [popout, mobile_web, embed, autoplay] before known-contaminated [site]`; `Autoplay backup committed — 360p fallback after 4 Source type(s) ad-laden`; `Finished blocking ads — stripped 0 ad segments, duration: 73.8s`; on 8- and 9-ad midrolls `duration: 226.0s, tail: 36.3s past declared pod end`. So on 12-02/03 the Source tier was dirty and 360p autoplay still clean.
- **Fixes:** the post-break wedge check had no visibility condition and hard-reloaded hidden tabs after ~11s (68.5.31); one visibility reader (68.5.26, `da6f011`); FFZ compressor resume (68.5.60, PR #295); browse-page ads no longer logged as missed midrolls (68.5.63). Reporter on 12-03: probably FFZ.
- **Late pile-on, no logs:** "All options have stopped working as of December 1st" (names TTV LOL PRO, AdGuard, Alternate Player); a **Firefox** user with ~5 minutes of black screen and then Firefox frozen at "around 35GB of ram". Not answered.
- **Not done:** collapsing the empty ad container (needs generated class selectors, which the repo forbids after two overlay hides hid player controls).

### #268 — "video-swap-new no longer showing low quality stream during ad breaks" (Dark-Dragon, 11-25, 19 comments, last 12-05)
- **Firefox**, uBO scriptlet, `video-swap-new v55`, logged in. Log: CSAI fast path, then `Playlist now contains stitched ad segments`, then `All segments stripped — restoring 1 recovery segments` about 55 times, and never a `Found ads, switch to backup (...)` line.
- **Diagnosis:** 12-01 Twitch serves ads on all three of its types; **retracted 12-05**: the backup request had thrown `ReferenceError: playerType is not defined` since May (fixed 1.105). No reporter has confirmed 1.105+.
- **Side finding:** LibreWolf + uBO could not load master at all on 12-02 (`SyntaxError: missing ) in parenthetical`), PR #276 by the reporter.
- **Field notes:** vaft was fine on LibreWolf until about 11-25; rollout "in chunks"; `esl_dota2` breaks both scripts; AdGuard + AdGuard Extra reported working on 12-02 where it had not a week earlier.
- **Not done:** a 360p fallback for video-swap-new (maintainer: it lacks the buffer monitor, reload routing and drift correction that vaft's fallback relies on); other backup types for it (asked, unanswered).

### #129 — "VAFT UBO scriptlet + firefox. No longer useable. During ad roll, keeps rolling back" (knewknow, 04-16, 57 comments, last comment 07-01)
- **Despite the title there is almost no Firefox-specific analysis in it.** Brave, Edge and Chromium users report the same. The maintainer's diagnosis is browser-agnostic: (1) all Source types ad-laden at once, (2) on a preroll the recovery cache holds one ~2s segment, which then loops (`All segments stripped — restoring 1 recovery segments` / `AVC finishFrame called without active frame` / `Playhead stalling at 2.049333, buffer end 2.049333`), which is the "rolling back".
- **First log of the all-dirty state (vexxxxie, 04-16):** four `also has ads` lines, `taking mobile_web as last-resort fallback`, `Early reload result: still ads`, then `RuntimeError: index out of bounds` from the IVS WASM worker. Same day another user had video-swap-new find a clean `autoplay`.
- **Fix sequence:** PR #130 (early reload after 1 poll when the cache is thin), #134, #149 (`preferLowQualityBackup`), v62/v63, #186 (TTV-AB bounce-tolerant ad end), #199 (stall trigger OR → AND, from a Firefox 150 log), #237 / v68.4.0, #251 / v68.5.0 (AV1, `SoftReloadNoStrip`, post-break wedge), #288 (`SoftReloadNoStrip` removed: it never took effect).
- **The one Firefox mechanism:** Firefox clamps `setInterval` to ≥1000ms after 30s hidden; with vaft's own 3× hidden backoff, recovery ran every 3–9s and a break starting on a hidden tab stayed "stuck loading" until refocus (PR #237; the PR calls itself a workaround, "N=1").
- **Loose ends:** yobson1's claim that v45 (`b4bf260`) "works perfectly" was never bisected; a user found running vaft and video-swap-new together stopped his pauses ("Not recommended"); thorgim's 5s preroll delay on non-subscribed channels survived disabling FFZ's compressor; integrity side effects (lost channel-point claim, viewer list) reported by one user.

### #264 — "Audio desync on ad" (TsukiZero, 10-19, 1 comment)
Video hiccups, stale audio loops, needs a refresh. No version, log or maintainer reply.

### #249 — "Twitch reducing stream size and embedding (at least attempting) to show ads" (Lawdie, 07-16, 8 comments, last 11-13)
- **Firefox** + uBO + FFZ. The stream shrinks and a second player with a "Play ad" button appears. Diagnosis (PR #254): since ~07-14 standalone `<video>` ad elements outside the m3u8; hidden, muted and paused when the source host is `media-amazon.com`. A field report (Firefox 158, 10-22) found the ad on `d2yci39jywgqt2.cloudfront.net`, so the host match missed it; fixed in 68.5.10 (`9785f44`). Cannot reach cross-origin iframes. One user (10-19) had an ad "straight up played normally". No confirmation since December.

### #247 — "New/separate video ad player above chat" (DiabloStorm, 07-13, 5 comments)
Same Twitch change as #249, seen on Brave, Firefox, Vivaldi; uBO's quick-fixes list blocks the containers. No maintainer reply.

### Others
- **#262** PiP killed during ads (no reply). **#245** paused VODs resuming with FFZ: fixed 68.5.25–.28, confirmed; contains the fact that FFZ's visibility hook never installs on Firefox (`document.pictureInPictureEnabled` missing). **#269** follower list missing with uBO on (no reply).
- **Closed, relevant:** #43 (April reload cascade from CSAI), #127 (first "all backup player types now have ads", 04-15), #112 (58.0.0 freeze, bisected), #200 (player self-mutes after reload on Edge, not Firefox), #255 (stops when unfocused, Firefox and Brave), #331, #342, #266.

### Which backup types returned ad-free playlists, for whom

| When | Viewer | Clean | Dirty | Source |
|---|---|---|---|---|
| 2026-04-16/17 | logged in | `autoplay` | `embed`, `site`, `popout`, `mobile_web` (prerolls) | #129 |
| 2026-05 | logged in | `autoplay` 360p on every break | Source tier | changelog v68.0.0 |
| 2026-07-26 | logged in, Firefox | `embed` | `site`, `popout`, `mobile_web` | log in #245 |
| 2026-11-26 | — | `site` + platform `ps4` (41/41 prerolls) | every `web` form | twizen, via changelog |
| 2026-12-01 | logged in | `site-PS4` on 2 prerolls (`pgl`) | `site-PS4` on 3/3 midrolls | CLAUDE.md |
| 2026-12-02/03 | logged in, Chromium | `autoplay` | `site`, `popout`, `mobile_web`, `embed` | #270 |
| 2026-12-03 | **logged out**, cold visits, forced `popout` | no ad at all on 30/30 visits (5/30 got one without the rewrite) | — | changelog (capture-har) |
| 2026-12-05/06 | logged in, Firefox and Chromium | none | all 6–8 incl. `autoplay` | #338, #339 |
| 2026-12-06 | signed-out tokens | `embed`, `popout`, `autoplay` | signed-in tokens | jackboykin, #338 |
| 2026-12-07 | logged out, 40 min on `hiimsky` | main `site` session: no stitched ad in 1207 polls | picture-by-picture: 5/5 pods | CLAUDE.md |
| 2026-12-07/08 | logged out, prerolls (`jynxzi`, `tfue`) | none | all 9 | CLAUDE.md |
| 2026-12-09 | logged in + signed-out backups | `site` 1080p60, first break | from the second break each backup gets its own 15s ad | changelog .126 |
| 2026-12-09 | logged out, headless, 8-ad midroll | a fresh `site` at 83s | everything before that | CLAUDE.md |
| 2026-12-10 | logged in + signed-out backups, Chrome | none at break start; `site-IOS` after its own 20s pod | all 8 | #339 |

For viewers who are themselves logged out, the maintainer's note is that signed-out backup tokens change nothing: over four breaks and two headless scans every backup's ad was declared to end with or just before main's, option on or off.

Region, Turbo and sub status: never reported by anyone. One #129 reporter was subscribed to the affected channel and still had the problem (v65).

### Firefox-specific findings, collected
1. Hidden-tab timer clamp (≥1000ms after 30s) stacks with vaft's backoff (PR #237, v68.4.0).
2. Returning to a tab restarts video decode: 2.4s and 3.0s still pictures in a 12-07 Firefox log, now labelled not fixed (68.5.113).
3. FFZ's visibility override does not exist on Firefox, so vaft's hidden-tab logic sees real visibility there and spoofed visibility on Chromium (#245).
4. Firefox's IVS wrapper surfaces cancelled fetches as `Error('Request cancelled')` rather than `AbortError` (#140, #142).
5. The 2025 token failures keyed on Chrome/Brave client hints never affected Firefox (pixeltris #363, #282).
6. uBO scriptlet delivery is the fragile path and most uBO reporters are on Firefox: blank-line truncation, `*/` in a regex, the `//` filter-list accident, and uBO randomly ceasing to inject (pixeltris #200). Greasemonkey does not work at all.
7. Resource exhaustion reports are Firefox or unstated: 35GB RAM (#270), CPU and crash (#402).
8. #338, #339 and #402 are all Firefox, but the same failure is logged on Chrome 158 and Chromium, so the core failure is not Firefox-specific.
9. vaft's `localStorage` hook (it caches `video-quality`, `video-muted`, `volume` so player state survives a reload and stays per-tab) "never installs in Firefox" (`localStorageHookFailed`, CLAUDE.md), so quality/volume restore after a reload takes a different path there.
10. **Coverage gap** *(inference from the tools)*: the capture rig drives headless Chrome over CDP and every fixture comes from Chrome. The maintainer does cite a few Firefox field logs (`emongg` 12-06 for `SameCodecBackup`, one on 12-07), but nothing automated exercises Firefox.

---

## 4. Tried and abandoned or reverted (do not repeat)

| Idea | Outcome | Where |
|---|---|---|
| Force a low-res player type for the whole stream (`thunderdome`, `pop_tart`, `picture-by-picture`) | Twitch put the commercial screen on them, 2022-08 | `14e2b26` |
| Magic device id (`bypass`) | Patched in weeks | `5d42523` |
| Public m3u8 / TTV LOL proxy inside the script | Proxies died or were withdrawn; code removed | `c109aba`, `338dadc`, `044d1fb` |
| "Notify ads watched" (2021) and beacon spoofing (2026-05) | 2021 scripts removed as broken; 2026 version shipped default on for 4 days then off: always-100%-watched beacons may fingerprint. Still an opt-in. | `14e2b26`, `fd2663a` |
| Commit the first ad-laden backup immediately (PR #89) | Twitch staged ads across types; caused 2+ minute freezes | reverted `0f18487`, v58.0.2 |
| `autoplay` in the normal backup cycle | Endless loading circle coming back from its 360p-only ladder | v58.0.1; re-added only as last resort |
| Pinning `autoplay` as preferred type | Locked users to 360p | `7bd1a42` |
| Regex-based `hasAdTags` | Matched more than the list; false detections on subscribed channels (#82) | v56.0.0 |
| Bare signifiers `stitched`, `maf-ad`; `twitch-maf-ad`, `twitch-trigger` | False positives every 2–3 minutes (#69); the last two are on 100% / 28% of clean polls and only failed to fire by an attribute-order accident | v53, v59, `fca02d8` |
| Universal soft reload after ads (PR #144) | Kept the dirty MediaSource and the same ad session: A/V desync, no escape | `b67329e`, `4fdf438` |
| `SoftReloadNoStrip` (v68.5.0) | Never took effect; removed | `55fd30d` |
| Overlay hides by text match or generic class (`.player-overlay-background`, "taking an ad break") | Hid player controls, content gates | v60.0.0 |
| `ax-overlay` hide (68.5.119/.120) | Still showed; left to filter lists | `faf2e14` |
| Visibility / `hasFocus` spoofing | Broke BTTV "Mute Invisible Player"; dropped for a resume-on-focus listener | `56b939b` |
| Blur-event blocker | Player init problems | `d1ce377` |
| Bypassing the scriptlet on player errors | Reverted twice the same day | `aafc265`, `2969c2a` |
| Hoisting regexes out of the worker-serialized functions | `ReferenceError` in the worker blob | `697d129` |
| Testing: sticky CSAI-only mode; no autoplay hatch on CSAI-marked breaks | Reverted next commit | `989c588`, `8c313ed` |
| **Early / hard reload in the middle of a break** (April–December) | A reload is a new session with a new ad; v143 logs show four in a row each "still ads". Now suppressed whenever all backups are dirty. | `9c9dc0a`, `1d6261d`, `b88685a` |
| **Re-searching all types on every poll** | 22 searches and ~100 tokens in an 86s break, 83s of loading circle | `9c9dc0a` |
| Rotating the last-resort type each search | Every rotation restarts an ad | `9c9dc0a` |
| Skipping the end-of-break reload unconditionally (68.5.84) | Some players froze after the break; kept, with a 4s check and repairs | `99ea487`, `8b4fef4`, `7a2c3c9` |
| `site-PS4` platform spoof | Clean 11-26..12-01 on prerolls, dirty 12-07 and 12-08; removed under its own rule | `d9b92e8` |
| Picture-by-picture as a fallback (TTV-AB 33.0.0) | Not ported: 7 of 7 such sessions carried their own pod | CLAUDE.md |
| Serving a backup session numbered from 0 mid-stream | 42s stall; now refused | `839e6b9` |
| Serving a backup >20s behind / far ahead of main | 63.6s jump; 6s + 30s freezes | `d894e41`, `8547b60` |
| `AdSegmentURLPatterns` | Never matched a real ad URL (0/349); kept only as a tripwire | CLAUDE.md |
| Signed-in backup tokens (68.5.29–.125) | Backups got the account's own ad | `27a8df0` |
| Old pixeltris "v16" as a workaround | Worked for hours for some, dead by 12-11 | #370 |

---

## 5. Raised but not tried

From the maintainer or users:
1. **Fresh `play_session_id` (and other usher query parameters) per backup.** Upstream reuses the page's usher query for every backup and says so ("still linkable … the usher URL reuses the page's query parameters"). Helli24's fork did it from TTV-AB 36.0.0; no result reported.
2. **Signed-in fallback after N unusable signed-out backups** (xBandaku #90, TTV-AB 34.0.0). Upstream treats a refused signed-out token (sub-only, age-gated) as a failed type.
3. **TTV-AB 34.0.0 clock re-base between sessions** ("not ported; vaft has no equivalent"). This is the alternative to refusing backups whose numbering differs.
4. **Deferring reloads while the tab is hidden** (a reload queue replayed on `visibilitychange`): "held back deliberately" on 12-01, never revisited.
5. **360p fallback and more backup types for video-swap-new** (#268): declined for lack of machinery.
6. **Collapsing the empty side-ad container** (#270): blocked by the no-generated-class rule.
7. **A test harness for `processM3U8`** (the backup-search path has none; "that is the next step").
8. **Bisecting the claim that v45 works** (#129).
9. **Testing with 7TV / FFZ fully off** in #338 and #339, and any comparison by **region, Turbo, sub, or logged-out** on a user's machine. The maintainer's own logged-out scans are the only such data.
10. **Answering iMarbot** (#339): does a pixeltris-style 360p request (`autoplay` + platform android, signed in) still come back clean when vaft's signed-out `autoplay` returns a 1080p ladder with an ad?

Not found anywhere in the repo or threads *(my inferences from the recorded data; each needs a measurement before any code)*:
11. **A different `Client-ID`** for backup tokens. Every platform experiment (`ps4`, `ps5`, `ios`, `android`) kept the web Client-ID, web user agent and web integrity state; CLAUDE.md names that mismatch as the reason `site-PS4` was fragile.
12. **A standing, pre-warmed backup session.** The logs show the cost of a backup is the preroll every *new* session gets, and that already-open sessions finish their own ad earlier than main (8–22s earlier in the 12-09 and 12-10 logs). vaft only opens backups after the break starts. Opening one at page load and keeping it polled would test whether an aged session is exempt from, or gets a shorter share of, a midroll. The 12-09 second break (a reused session got its own 15s ad against main's 36s) suggests "shorter", not "none".
13. **Making the main stream the signed-out one.** The strongest clean signal in the whole record is logged-out viewing: 0 of 30 cold visits with the `popout` rewrite got an ad (12-03), and a logged-out `site` session saw no stitched ad in 40 minutes while a signed-in session on the same channel got the break (12-07). Against it: logged-out prerolls with all nine types dirty on 12-07/08 and a logged-out page inside an 8-ad midroll on 12-09. Nobody has tried requesting the *page's own* token signed out while chat stays signed in, nor measured what it costs (sub perks, drops, channel points).
14. **Token minting off the user's IP** (a relay or a no-ads region). The script-side proxy was removed in 2022–24 and never reconsidered; the README still calls proxies the most reliable method, and one user says TTV LOL PRO stopped working on 12-01 (no log).
15. **A deliberate delay buffer** (run N seconds behind live and spend it during a short break). Only the 1.5s clean-playlist snapshot and the recovery-segment cache exist.

---

## 6. How the maintainer tests, and the release process

**Testing**
- **Field logs first.** Almost every change cites one or two dated field breaks on named channels (`aspen`, `warn`, `hiimsky`, `6cyx`, `aussieantics`). Bug reports are asked for `[AD DEBUG]` lines from `Ad detected` to a minute after `Finished blocking ads`, with timestamps (`DEBUG.md`, issue template). Since 68.5.102 the log states browser and userscript manager.
- **Unit tests, dependency-free, in CI** (`.github/workflows/validate.yml`): `acorn --ecma2022` parse of all ten shipped files, `node tests/test.js` (older, keeps copies of functions), `node tests/test-shipped.js` (742 KB; slices functions out of the shipped scripts via `tests/extract.js`, so it cannot pass on a stale copy; also mirrors uBO's resource parser, checks byte-identical helpers across the four vaft files, an iOS 13.4 syntax floor, and that nothing in the worker blob references `window`/`document`). `tests/benchmark.js` for the hot path. PR bodies quote totals such as "714/0" and "84/0".
- **Mutation checks by hand**: most December entries end "mutation-checked"; CLAUDE.md records three harness defects that had been passing vacuously.
- **Fixtures**: 14 captured breaks in `tests/fixtures/` (one preroll from 2026-11-08, thirteen midrolls from 12-01..03; five are whole pods; one is logged out), redacted and swept for leaked IPs and tokens.
- **Capture tooling** (all from December): `tools/capture-har.js` drives headless Chrome over CDP, one browser per channel, with `--reload-every` (cold preroll visits in fresh contexts), `--inject` (run a script and keep its console), `--local-storage`, `--watch-video`; `tools/capture-pod.js` (a whole pod on one variant); `tools/fixture-from-polls.js` (HAR or DevTools files → fixture); and an in-page flag `twitchAdSolutions_capturePlaylists` with `tasCaptureFixture()`.
- **"Soak" means the testing build**: a change sits in `vaft_testing` / `vaft-testing-ublock-origin.js` and is promoted after field breaks; in December that was often the same day on n=1 or 2.
- **Gaps:** no end-to-end test of the backup search for vaft, no Firefox automation, no signed-in automation (scans are anonymous), and the only signed-in evidence is the maintainer's own account.

**Release and versioning**
- Two independent numbers per script: the userscript `@version` (what the manager compares; `68.5.136`, testing `715.0.97`, video-swap-new `1.114`, strip `1.20`, brave-fix `1.3.4`) and an internal integer `ourTwitchAdSolutionsVersion` (222 / 812 / 82 / 37) that the scripts use to yield to a newer copy on the same page and that the console prints as `vaft v222`. "vaft 68.5.133 / testing 715.0.94" in a commit subject means both builds were bumped together.
- Every functional commit bumps the version, so userscript users on the raw `master` URL get each commit as an update. uBO users on `userResourcesLocation` get whatever `master` holds when uBO refreshes.
- A **tagged release** is a manual `workflow_dispatch` (`release.yml`): validate, read the version from `vaft.user.js`, rewrite the README permalinks to the current commit, commit and tag `v<version>`, publish the newest CHANGELOG section as the release body (the whole file passed GitHub's 125,000-character limit in December). Four December tags: v68.5.57, .112, .123, .130. 68.5.131–.136 are on `master` only, under "Unreleased".
- Release-script changes go through PRs from `ryanbr` merged by `Fanboynz` (the same maintainer's second account, by the pattern of minute-later merges); testing-only changes go straight to `master`. CLAUDE.md is the maintainer's working memory for an AI assistant and is the most detailed record of measurements in the repo.

---

## 7. Where it stands

- **Failure mechanism:** on a break, every stream vaft can ask for carries an ad: the main one the channel's pod, each backup its own (usually shorter) ad because a new token is a new viewer session. vaft blanks the ad segments, so the user sees black plus a loading circle for most of the break. No ad plays in any posted log. A second, separate class is post-break freezes and hidden-tab stalls, mostly fixed or mitigated.
- **What vaft still delivers:** blanked instead of visible ads; a switch to an already-open backup if its ad ends ≥6s before main's; the break ending on Twitch's live marker ~20–26s sooner than before; occasional fully clean breaks with signed-out backups.
- **video-swap-new:** backup search repaired on 12-03 after six months dead, three `web` types only, no low-res fallback, no confirmation from any user that it helps.
- **Upstream activity:** nothing since 12-11; #370 and #402 unanswered.
