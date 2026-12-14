# 03 — Techniques for avoiding Twitch stream ads, and what still works (14 Dec 2026)

Desk research, written 2026-12-14. Scope: desktop Firefox, a client-side script (page + player worker), viewer in Spain.

## 0. Method, and what this report is not

**Method used.** Read-only desk research: source code and docs read through `gh`/web, maintainers' dated measurements, issue threads. Nothing was installed or run, and no request was sent to Twitch. Ranking in section 7 is by (strength and recency of measured evidence) x (expected black-screen seconds removed) / (implementation risk).

**Alternative discarded.** Running my own probes against Twitch, or installing the extensions and watching breaks. That would give first-hand status but was out of scope (no code to be run), so every "works / dead" statement below is second-hand. I also discarded ranking by popularity (stars, store users): the most-starred projects here are the stalest.

**Evidence labels.**

- **[V]** verified by me in source code or a primary document on 2026-12-14 (the mechanism exists as described; not that it still beats Twitch).
- **[M]** a maintainer's own dated measurement, read in their repo (counts quoted as they give them; not reproduced).
- **[U]** unverified user report.
- **[B]** background knowledge from before this session, not re-verified.

**Gaps.** WebSearch returned no Reddit threads (r/Twitch, r/uBlockOrigin, r/Adblock) for Nov-Dec 2026 and the HN Algolia API had no Twitch-titled story since Oct 2026, so there is no Reddit/HN evidence here. TTV LOL PRO's Discord (where its proxy status is discussed) was not readable. No source measured anything from Spain; Purple's measurements show results change with the address (section 1.4), so treat every rate as "elsewhere".

**The single most useful source** is Purple AdBlock's `docs/` tree: dated probes with counts, written between 2026-10-03 and 2026-12-11. In its commits "the reference script" means Brave's Twitch scriptlet, which is ryanbr's `vaft-ublock-origin.js` [V: Purple README "Credits", https://github.com/arthurbolsoni/Purple-adblock#credits ].

---

## 1. How Twitch delivers ads today

### 1.1 Server-side (SSAI): ad segments stitched into the media playlist

The player polls a per-session media playlist (`*.playlist.ttvnw.net/v1/playlist/<opaque>.m3u8`, every ~2 s). During a break Twitch appends ad segments to that same playlist.

Markers (all [V] in source of several projects; counts [M]):

| Marker | Meaning | Source |
|---|---|---|
| `#EXT-X-DATERANGE` with `CLASS="twitch-stitched-ad"`, `ID="stitched-ad-<epoch>-<nanos>"` | The ad break. The one marker every tool keys on. | vaft `AdSignifiers` (`vaft/vaft.user.js` l.65); streamlink `_is_daterange_ad` (`src/streamlink/plugins/twitch.py`); TLP `responseBodyLower.includes("stitched-ad")` (`src/page/getFetch.ts`); AdGuard Extra `AdSignifier = 'stitched'` |
| `X-TV-TWITCH-AD-*` attributes on that DATERANGE: `ROLL-TYPE` (`PREROLL`/`MIDROLL`/`POSTROLL`), `POD-LENGTH`, `POD-POSITION`, `POD-FILLED-DURATION`, `QUARTILE`, `AD-SESSION-ID`, `LINE-ITEM-ID`, `CREATIVE-ID`, `CLICK-TRACKING-URL`, `RADS-TOKEN`, `URL`, `COMMERCIAL-ID`, DSA fields | Pod structure and tracking | Purple `docs/server/ads.md` [M, 2026-10]; streamlink reads `COMMERCIAL-ID`, `ROLL-TYPE`, `POD-FILLED-DURATION` [V] |
| `CLASS="twitch-ad-quartile"` (`QUARTILE="0".."4"`) | Progress inside the current ad (the five VAST events) | upstream notes `CLAUDE.md` "Ad Signifiers" [M, 2026-12-02] |
| `#EXTINF:<dur>,<title>`: `live` on live segments; `Amazon\|<id>`, `DCM\|...`, `FT\|n-n-n`, `FAS\|...` (house ad) or a bare number on ad segments | Per-segment label | Purple B-035 [M, 2026-10-07]; upstream notes [M] |
| `CLASS="twitch-stream-source"`, `X-TV-TWITCH-STREAM-SOURCE="live"` or the ad title | Third agreeing signal; the `live` one with `START-DATE` = end of the ad is the "break is over" marker | Purple B-035, B-066 [M] |
| `#EXT-X-DISCONTINUITY`, the ad's own `#EXT-X-MAP` | Splice points | Purple B-034 [M] |
| `#EXT-X-TWITCH-PREFETCH` | Low-latency hint for the next 2 segments. At a break start these lines can already point at the first ad segments, before any poll lists the break (1-2 s ad flash) | twizen README "How it works" and commit `fe1390ac` (2026-11-27) [V]; Purple F-03/F-14 [V]; streamlink treats prefetch segments after a discontinuity as ads [V] |
| `CLASS="twitch-maf-ad"` (`X-TTV-MAF-AD-*`, `PLANNED-DURATION`, `SDA-SEQUENCE-LENGTH`) | **Not** a stitched ad: a client-side ad slot over live segments (see 1.2). Present on ~30% of clean polls | upstream notes [M, 2026-12-02: on 1,310 of 4,603 clean polls]; Purple B-032 [M] |
| `CLASS="twitch-trigger"`, `twitch-session`, `twitch-assignment`, `timestamp` | Not ad markers. `twitch-trigger` is on every poll | upstream notes [M: 4,664 of 4,664 polls] |
| `EXT-X-CUE-OUT`, URL patterns `/adsquared/`, `/_404/`, `/processing` | Inherited from pixeltris; never observed | upstream notes [M: 0 of 4,664 polls; 0 of 349 fixture ad URLs] |

Shape of a break [M, Purple B-034, B-066, B-069; 146 breaks 2026-11-20..12-06]:

1. 1-3 polls only announce it (DATERANGE with a future `START-DATE`, prefetch lines to the first ad segments).
2. Ad segments are appended while live ones leave; with no live segment left `MEDIA-SEQUENCE` freezes and the playlist grows (up to ~85 segments).
3. After the last ad the playlist marks itself live but **keeps the finished ad block at the front for 14-38 s (median 29.9 s)** while live segments queue behind it, then drops the block in one step. vaft already exploits this ("early release", 68.5.79 / 68.5.118) [V: CHANGELOG].

Pre-roll vs mid-roll: a pre-roll session numbers from `MEDIA-SEQUENCE` 0 and can run straight into a `MIDROLL` [M, B-039]. Mid-rolls "reach every session of the channel at once" [M, B-062, 2026-11-27].

The page also opens its own `picture-by-picture` master (a second small player, 360p) every 8-14 min and 3-14 s before most stitched mid-rolls [M, Purple B-037/B-044, 2026-10-08]. vaft blanks that token request (`init.body = ''`, `vaft/vaft.user.js` ~l.5895) [V].

### 1.2 Client-side (CSAI) and display formats

- Video ad requested by the page from `edge.ads.twitch.tv/ads` (`bp=preroll|midroll`, VAST), announced by `twitch-maf-ad` over live segments; logged out, a slot 2-3 min after load and then every 4-5 min [M, Purple B-032/B-033, 2026-10-07]. Blockable by failing those requests (Purple F-04, vaft VOD path) [V].
- VOD/replay ads are client-side only [V: upstream notes "Replays (VODs)"].
- Stream display ads (banner around a shrunk player) and, since ~2026-07-13, a muted video ad above chat; Twitch removed the targetable class names within days of filters being published [U/primary thread: uAssets #5184 comments 2026-07-13..07-18, https://github.com/uBlockOrigin/uAssets/issues/5184 ].
- "Commercial break in progress" (the purple low-res placeholder) is what proxied/embedded sessions get instead of an ad when Twitch refuses to serve the real stream; TLP's wiki says its public proxy shows it once concurrent connections pass a threshold [V: https://wiki.cdn-perfprod.com/must-read/proxy-information.md , undated].
- Upstream's May 2026 note that "every channel ends every break with 0 stripped segments, so Twitch moved to CSAI" [M, CHANGELOG, `FastAutoplayFirstTry` entry] is superseded: its own later notes say a backup-served SSAI break also strips nothing [V: upstream notes "CSAI vs SSAI"].

### 1.3 Tracking beacons

The page reports ad progress through GQL events (`video_ad_impression`, `video_ad_quartile_complete` x4, `video_ad_pod_complete`). vaft can fake them (`twitchAdSolutions_disableAdSpoofing='false'`, **off by default** since v68.2.0 because an always-100%-watched pattern may itself stand out); TTV-AB ships it as "Ad Spoofing" [V: upstream notes l.74; TTV-AB README]. Nobody has measured that it shortens or lengthens breaks.

### 1.4 What changed in 2026 (timeline)

| Date | Change | Evidence |
|---|---|---|
| 2025-11-17 | Usher v2 API (`/api/v2/channel/hls/<ch>.m3u8`, `/vod/v2/`) | TLP release v2.5.1 [V]; streamlink switched 2026-02-25, commit `00168fce` [V] |
| 2025-06 onward | 1440p / enhanced broadcasting: HEVC/AV1 in fMP4 (`EXT-X-MAP`), AVC in MPEG-TS; a backup in another container breaks MSE (error #4000) | luminous-ttv #24 (2025-06-23); changeover README; Purple F-11 [V] |
| 2026-03 | A token for another `playerType` asked during a break "often" has ads too | Purple B-012 (reported from upstream changelog) [M] |
| ~2026-10-01 | Proxied (v1) streams start showing ads "tied to the home IP" | luminous-ttv #33 (2026-10-11) [U] |
| 2026-11-12..14 | **Twitch checks the client IP on media-playlist requests, not only on the usher master.** v1 playlist proxies (luminous, TTV-LOL API) are dead | luminous-ttv #36 (maintainer, 2026-11-14) [M]; TLP #443 (2026-11-14: playlist carried the tester's local `ORIGIN`) [U, reproduced by reporter]; Xtra #1092 [U] |
| 2026-11-21 | Still a clean backup among the seven web player types at every break | Purple T-836, cited in `docs/server/ads.md` [M] |
| 2026-11-24..27 | A break now reaches the tokens of **every `playerType` on platform `web`** (pre-rolls and mid-rolls) | Purple B-062 [M, 2026-11-27]; ryanbr #268 opened 2026-11-25 [U]; Helli24 #36 (maintainer, 2026-12-03, "Nov 24-25, then again from Dec 2, staged") [U] |
| 2026-12-03 | **A token asked inside a break is a new session and gets its own ad at once.** ~100 fresh tokens in one 86 s break, each with its own ad | ryanbr commit `9c9dc0a` (vaft 68.5.74) [M]; Purple B-065: 809 of 809 tokens asked inside 11 breaks listed ads from the first answer, 0.5-1.6 s after the request (2026-12-06) [M]; B-068: 0 of 442 clean logged out (2026-12-08) [M] |
| 2026-12-04..06 | `platform: android/ios` no longer spared for logged-in viewers; in the afternoon of 12-06 nothing was | Purple B-064/B-065 [M] |
| 2026-12-10..11 | Channel-wide "pre-roll runs" documented; the request shape that avoids pre-rolls varies by channel, hour and address | Purple B-073..B-077 [M] |

**Reading of the change (mine, inferred from the above):** the ad decision moved from "per player type" to "per playback session, keyed on the viewer". A session is one token + usher master; Twitch decides its ads from the account (`Authorization`), the device id headers, the client IP and the channel's own state. Token flags do not carry it: 320 of 320 and 338 of 338 tokens across 356-374 type/platform/header combinations had `show_ads:true, server_ads:true, hide_ads:false` [M, Purple finding 2026-12-10 "Token flags"]. So spoofing a field in the token request no longer selects an ad-free product; at best it changes which session bucket you land in.

Evidence that the address matters: the same channels had a pre-roll at 38 of 76 "as the page asks" loads from the prober's home and 3 of 42 from another network the same day [M, Purple B-076, 2026-12-11].

---

## 2. `playerType` / `platform` / headers: history and December 2026 status

Request: `POST https://gql.twitch.tv/gql`, operation `PlaybackAccessToken` (persisted hash `ed230aa1...be9` in vaft/streamlink/twizen; variables `login, isLive, isVod, vodID, playerType, platform`), header `Client-ID: kimne78kx3ncx6brgo4mv6wki5h1ko` (web) [V: streamlink `twitch.py`, twizen `src/net/playback.ts`, Purple `docs/server/tokens.md`]. Then usher with `sig`, `token`, `player_type`, `platform`, `supported_codecs`, `p`, `play_session_id`.

**Client-Integrity:** not needed for stream tokens in Dec 2026. twizen and streamlink mint with `Client-ID` alone (streamlink fetches an integrity token only after a token failure) [V]; Purple got ad-free page loads with `Client-Integrity`, `Client-Session-Id` and cookies all removed (26 of 26) [M, B-074, 2026-12-10]; users' vaft logs show `Integrity: no` captured from the page [U: ryanbr #268, #338]. TLP still treats the persisted `PlaybackAccessToken` as integrity-bound when proxied and swaps in the `PlaybackAccessToken_Template` full query [V: `getFetch.ts` l.260-290]. iOS and mobile-web Client-IDs are refused (HTTP 400) [M, Purple 2026-12-10].

Status table. "Backup" = a second session opened to replace the page's stream during a break. Mid-roll columns are Purple's census of 2026-12-11 (44 logged-out and 27 logged-in page breaks; "clean" = no ad at any read through the break) [M: https://github.com/arthurbolsoni/Purple-adblock/blob/main/docs/findings/2026-12-11-ad-census.md ].

| Combination | Quality | History | Dec 2026 as a mid-roll backup: logged out / logged in (with login) | Notes |
|---|---|---|---|---|
| `site` @ `web` | source | the page's own type; always had ads [B] | 8 of 43 / **0 of 27** | signed-out variant for a logged-in viewer: 6 of 27 |
| `popout` | source | vaft's forced page type since pixeltris; "fewer ads" [B] | about as `site` | as the **page** token it no longer helps: pre-roll at 35 of 70 loads vs 38 of 76 unmodified (logged out), 6 of 114 vs 12 of 110 (logged in) [M] |
| `embed` | source (same renditions and limits as `site`/`popout`, B-074) | ad-free in 2020-21, then purple-screened on third-party parents [B]; GQL "server error" when asked from twitch.tv with page headers (reported, Purple B-015; vaft comment) | 1 of 43 / 0 of 27 | **Best as the page token without `X-Device-Id`/`Device-ID`**: pre-roll at 0 of 221 loads outside channel runs (afternoon 12-11), 5 of 32 in the evening, 2 of 52 from another network [M] |
| `frontpage` | source | TLP leaves it unproxied [V]; Purple 2.6.7's backup [V] | about as `site` | as page token without device id: 10 of 72 (logged out) |
| `mobile_web` | source ladder ("Mobile" in vaft) | pixeltris-era backup [B] | about as `site` | |
| `autoplay` (+`android`) | 360p (can be 1080p signed out, vaft 68.5.136 changelog) | last-resort clean type through Nov 2026 [M, B-052, B-062] | 8 of 43 / **26 of 27** (without login: 6 of 27) | started no own pre-roll in 0 of 246 sessions on 12-10, then 2 of 2 on 12-11 04:55 [M, B-073 and finding part 10] |
| `picture-by-picture` @ `web`/`android` | 360p (640x360) | Twitch's own side player during ads | 1 of 43 / **26 of 27** | logged in: clean 16 of 16 breaks on the morning of 12-06, 0 of 11 that afternoon, clean again 12-11 [M, B-064/B-065/B-077]; one reporter's account had ads on it at 4 of 6 breaks (Purple #113, 2026-12-04) [U] |
| `site` @ `android` / `ios` | source | AdGuard Extra asks all backups as `platform:"ios", playerBackend:"mediaplayer"` [V, v1.1.41] | 8 of 43 / **26 of 27** | logged in: 0 of 2 with ads on 11-27, 12 of 12 with ads on 12-06, clean 26 of 27 on 12-11 [M] |
| `site` @ `ps4` / `ps5` | source | twizen: clean on 41 of 41 channels with pre-rolls, 2026-11-26 [M, cited in upstream notes] | dead: 0 of 11 on 12-06 [M, Purple]; vaft removed PS4 on 12-07 after ads on both logged pre-rolls [V, 68.5.117]; Purple removed it 12-09 [V, `cd7d248e`] | lasted about 10 days |
| `channel_home_live`, `dashboard` | source (1440p HEVC accepted) | TTV-AB 31.0.0 | about as `site` on 12-11 | clean at 10 of 11 mid-rolls on the morning of 12-07, ads on the afternoon of 12-06 [M, B-067] |
| TV / "10-foot" Client-ID, `Client-ID` alone | n/a | | about as `embed` (1 of 43 / 0 of 27) | [M] |
| `thunderdome` | n/a | squad-stream player proposed for streamlink in 2021 (streamlink #3881) [B] | no data in any 2026 source | |
| **live archive** (not a player type) | source, 10 s segments | yt-dlp `--live-from-start` uses it [V] | **26 of 26 / 17 of 17** | section 4.5 |

Take-aways:

1. For a **logged-in** viewer every `web` type with the login gets the account's break (0 of 27). What escaped it on 12-11 was the mobile platforms and `picture-by-picture` **with** the login (26 of 27), not signed-out requests (6 of 27). That is the opposite of 12-06 afternoon. vaft's own field test of 12-09 went the other way (signed-out `site` clean at once on two breaks, signed-in backups all carried the ad; CHANGELOG 68.5.126) [M], and changeover found signed-out tokens clean on 12-06 and "not reliable either" by 12-08 (ryanbr #338) [U]. No combination has been stable for more than a few days.
2. For a **logged-out** viewer no combination served 35 of 44 mid-rolls [M].
3. vaft 68.5.136's list is `site, site-IOS, channel_home_live, dashboard, popout, mobile_web, embed` (+`autoplay` fallback), all requested **signed out** by default; `picture-by-picture` is not a candidate [V: `vaft/vaft.user.js` l.94-124].

---

## 3. Proxy approach

**Why it works.** Twitch serves no (or few) stitched ads to sessions whose usher request comes from certain countries; the master playlist carries the session's `USER-IP`/origin data [V: TLP `getFetch.ts` comment l.765-767; TLP #443 shows `MANIFEST-CLUSTER`/`ORIGIN` session data].

**Which requests must be proxied.**

- v1 (TTV-LOL API, luminous-ttv, streamlink-ttvlol, Xtra "custom proxies"): a server in the ad-free country fetched the token and the usher master; the viewer fetched media playlists and segments directly. **Dead since ~2026-11-12** because media-playlist requests are now IP-checked [M: luminous-ttv #36; the maintainer estimates full proxying at >100 TB/month and calls the public service "probably broken forever"].
- v2 (TTV LOL PRO, real HTTP proxy) [V: `src/common/ts/isRequestTypeProxied.ts`, `src/background/handlers/onProxyRequest.ts`, wiki "How it works"]: the `PlaybackAccessToken` GQL request, the `usher.ttvnw.net` request, and video-weaver requests (`*.playlist.ttvnw.net`, `*.playlist.live-video.net`, `video-weaver.*.hls.ttvnw.net`). With "optimized proxying" (default) only **flagged** requests go through: the token, the usher master and the **first** request to each weaver URL (`proxiedCount < 1`); segments never do. Optional "passport" levels add `passport.twitch.tv`, GQL integrity and `www.twitch.tv`. "Anonymous mode" (default) strips `Authorization` and randomises `Device-ID`, `Client-Session-Id`, usher `p` and `play_session_id`. If the proxied stream still has an ad it fetches a second, unproxied session and swaps weaver URLs per quality.
- Open question: whether Twitch checks every media-playlist poll or binds the session at the first one. luminous' maintainer believes every poll; TLP's maintainer says v2 "essentially already does this" (TLP #443, 2026-11-14) and has shipped no code change since; one AMO review of 2026-11-18 says "working again, ads gone" [U]. Not resolved by any source.

**Why TLP needs Firefox's proxy API.** `browser.proxy.onRequest` decides per request with the headers visible, so the page script can flag a single request by appending a marker to its `Accept` header [V: `_flagRequest`, `onProxyRequest.ts`]. Chromium has no per-request hook; TLP toggles a PAC "full mode" under a lock [V: release notes v2.6.0].

**Countries.** No source publishes a current ad-free list. TLP's public proxy is NL forwarding to Russia; its paid tiers forward to, among others, Bangladesh, Vietnam, Philippines, Thailand, Albania, Kazakhstan, Russia, Egypt, Kyrgyzstan, Serbia, Slovenia, UAE, Pakistan, Indonesia [V: wiki "Proxy information", undated]. Negative reports: Poland lost ad-free status (TLP discussion #415, 2025-11-20), UAE and a Lithuanian proxy served ads (TLP #428, 2026-01), Romania/Croatia/Moldova had ads (TLP discussion #151, 2025-07-25), Russian IPs capped at 720p (ibid., 2025-06-24), Laos served ads (luminous-ttv #35, 2026-11-13, but that is the v1 breakage) [all U].

**Costs.** Twitch picks the CDN node near the proxy, so high resolutions buffer [V: `full-list.md` "Proxy issues"]; slower stream start; public proxies are rate-limited, go down, and get the "commercial break" placeholder under load; the proxy operator sees your IP and the Twitch hosts you contact (TLS content is not visible; TLP says logs are purged after 24 h) [V: wiki FAQ]; anonymous mode drops your sub/Turbo benefits on that stream (Xtra users with Turbo saw ads through proxies, #1092) [U]. AMO reviews through 2026 are mostly 1-star "streams do not load" [U].

**Related: Turbo-token playlist server.** `muleyo/VideoAdBlockForTwitch` (updated 2026-12-12/13) redirects the usher request to a server that fetches the playlist with a Turbo account [V: README]. It shares someone's paid account and routes your viewing through their server; listed for completeness only.

---

## 4. Segment-level approaches

| # | Approach | How | Viewer experience | Dec 2026 status |
|---|---|---|---|---|
| 4.1 | **Strip / blank** ad segments | Remove ad `#EXTINF` entries or answer their URLs with an empty MP4 (vaft `BLANK_MP4`, AdGuard Extra, Purple F-14, streamlink's writer filter) [V] | Black screen or spinner for the whole pod; holes in the MSE buffer cause A/V drift and stalls (Purple F-33/F-37; vaft `issues.md`) | Always "works"; it is the black screen this report is about. streamlink logs "Waiting for pre-roll ads to finish" and outputs nothing [V] |
| 4.2 | **Backup session swap** | Serve another session's media playlist in place of the page's, renumbered to the page's sequence (`EXT-X-TWITCH-LIVE-SEQUENCE`) [V: vaft, Purple F-23/F-27, TTV-AB] | Seamless when a clean session exists; a session numbered apart stalls the player 6-42 s (vaft 68.5.123/.130) | Depends entirely on section 2 |
| 4.3 | **Hold and recheck** | Mint no new sessions inside a break; keep the oldest session per type and re-read its playlist until its own ad ends [V: vaft 68.5.74/.116/.134, Purple F-40/F-59/F-61, TTV-AB 38-41, changeover `b75fcfa0`] | Shortens the black screen only if a held session's ad ends before yours | A session's own pre-roll ends 54-65 s after its first read whether read or not [M, B-071]; at mid-rolls held sessions ended with the page's (0 of 146 rounds helped logged out, B-070) |
| 4.4 | **Segment merge** | Replace each ad segment with a backup's live segment of the same live-sequence number [V: Purple E5/F-13] | Seamless if any backup still lists live segments | Low yield since new sessions list ads from their first answer (B-065) |
| 4.5 | **Live archive** | Serve the channel's in-progress VOD in place of the live playlist (below) | Stream continues ~10-25 s behind live; 1-4 s restart in and out | **Working**: 43 of 43 breaks on 2026-12-11 [M] |
| 4.6 | **Low-res rendition of the same session** | Alternate Player's "160p during ads"; video-swap-new's low-quality stream [B] | 160p/360p picture | Page's own 480p/360p/160p variants clean at 24 of 129 reads logged out and **0 of 75 logged in** [M, census]. AMO review 2026-12-14: Alternate Player's blocking "recently stopped working" [U] |
| 4.7 | **Twitch's own side player** | Keep the `picture-by-picture` session the page opens before a break and play it in the main player [V: Purple E10, changeover `4d426cca` (2026-12-08), adswap #72 (2026-12-12)] | 360p, no extra token | Volatile: clean for a whole forced break (changeover) [U]; can carry its own pod (upstream scan 2026-12-03, adswap #75) [M/U] |
| 4.8 | **Mute and hide** | Let the ad play, mute the tab, cover the player (TTV Ad Mute, last commit 2025-07; greasyfork 371186) [V: README] | No stall, ad counts as watched, drops keep working; you wait the full pod | Cannot break; removes nothing |
| 4.9 | **Let the ad through after N s** | adswap: if no clean stream within 10 s, play the ad and keep probing; a pre-roll with no clean source plays whole [V: adswap README] | Ad instead of spinner; no reload-triggered second pre-roll | Policy choice, not a block |
| 4.10 | **Time-shift buffer** | Stay N s behind live and spend the buffer during ads | Would need N >= pod length (pods of 90-210 s are logged) | Nobody ships it; the archive (4.5) is the practical form |

### 4.5 detail: the live archive

- Lookup: GQL `user.videos(first:1, type: ARCHIVE, sort: TIME)` with status `RECORDING`, then `PlaybackAccessToken` with `isVod`, then usher `/vod/<id>.m3u8` (or `/vod/v2/`) [V: Purple F-62 in `docs/feat.md`; commit `b28ba007`, 2026-12-11].
- The media playlist (`index-dvr.m3u8` on cloudfront) is an `EVENT` playlist from `MEDIA-SEQUENCE` 0 with every 10 s segment since the broadcast began, same codecs and container as live (121 of 121 channels), **no stitched ad on 121 of 121**, newest segment a median 4 s behind live (-2.3 to 10 s), and identical media timestamps to the live segments (22 of 22) [M, Purple B-072, 2026-12-10, https://github.com/arthurbolsoni/Purple-adblock/blob/main/docs/findings/2026-12-10-archive-fallback.md ].
- Coverage: 155 of 217 live channels had a recording; 123 masters answered 200, 10 answered 403 (restricted VODs) [M]. In the census the archive existed for 26 of 44 logged-out and 17 of 27 logged-in breaks, and was clean in all 43 [M].
- In the browser (Firefox 161, Brave 158): 13 of 13 breaks served, picture still at most 2 s in a row, 0-4 s from first ad poll to playing the archive, vs 31-94 s frozen with blanking on the control loads [M].
- Purple serves only the two newest segments, renumbered after the player's last sequence number, strips `EXT-X-PLAYLIST-TYPE`/`ENDLIST`, re-reads at most every 3 s, and restarts the player (pause/play) on entering and leaving [V: F-62]. On the archive the buffer is ~20 s and latency ~25 s.
- Shipped on by default in Purple 2.10.0 (2026-12-12, `94d15189`) and independently in TTV-AB 42.0.0 (2026-12-14, `be95251f`; AVC only, aligned by `EXT-X-TWITCH-ELAPSED-SECS`, marked "unproven in the field") [V].
- Risk: this is a three-day-old technique now in two public extensions; Twitch can close it by delaying or ad-stitching the archive.

---

## 5. Legitimate ways to see fewer ads (context)

- **Turbo** removes pre- and mid-rolls site-wide; a **channel sub** removes them on that channel (unless the streamer opts subs in) [B; secondary sources via search, not checked against Twitch's help pages]. streamlink added `--twitch-auth-token` on 2026-11-09 for exactly this [V, `a523ff56`].
- **Pre-roll suppression by the streamer**: reported rule is 30 s of mid-roll buys 10 min without pre-rolls, 3 min/hour covers the hour [secondary, e.g. streamscheme/tubefilter; not verified at source]. This is the likely cause (my inference) of Purple's channel-wide "runs" where every load gets a pre-roll for 24-113 min regardless of request shape (19 of 60 channels on 2026-12-11) [M, B-075].
- **Being logged in** on an account that gets ads: pre-roll at 12 of 84 unmodified loads vs 38 of 76 logged out, same channels, same day (partners and affiliates, outside runs) [M, B-076].
- **Channel status**: channels that are neither partner nor affiliate had a pre-roll at 2 of 251 loads and no mid-roll in 15.5 h watched [M, B-075/B-077].
- **Not reloading**: a reload during or right after a break opens a new session and often a new pre-roll (17 of 32 reloads logged out) [M, B-068/B-045].

---

## 6. Detection and countermeasures

- **No account ban or explicit penalty report** was found in any tracker read (ryanbr, Purple, TTV-AB, TLP, Xtra, uAssets, AdguardFilters). Absence of reports, not proof.
- **Volume does not buy more ads** in the one test that looked: 150 tokens in 3 min every 20 min from two browsers left the pre-roll share unchanged (71% before, 77% during on a pre-roll channel; 0 of 1,125 on three clean channels) [M, Purple B-073, 2026-12-10].
- **Twitch does react to techniques**, quickly: `site`@`ps4` (10 days), `android` platform (9 days), signed-out tokens (2 days by changeover's account), playlist proxies after years. Whether by reading the repos or by closing inconsistencies is unknown; users assert the former [U, ryanbr #370].
- **Fingerprintable shapes** the maintainers themselves flag (hypotheses, unmeasured): a signed-in page asking signed-out streams (ryanbr in #338); a random device id that exists only during breaks (TTV-AB `05b2888b`); `platform: ps4` with a web User-Agent (upstream notes); always-complete ad beacons (upstream notes l.74).
- **Anti-adblock pop-ups** were tested on some viewers in 2025 [secondary: AdGuard blog, 2025-01-22, updated 2026-07-29]. TLP's wiki states Twitch can detect proxy use and answers overloaded proxies with the "commercial break" placeholder [V].
- **"Skipping restarts the ad"**: users report that leaving a blanked break early makes Twitch start the ad period again [U, ryanbr #370, 2026-12-07]. Consistent with the measured rule that a new session gets its own ad.
- Chrome Web Store removal of Alternate Player is claimed by one user [U, ryanbr #370, 2026-12-07]; on AMO it is public, version 2026.6.21, ~41.9k daily users [V, AMO API].

---

## 7. What a page + worker script in Firefox could adopt now (ranked)

vaft 68.5.136 already has: hold-and-recheck, no reload while every backup has ads, early release at the live marker, numbering checks, signed-out backups by default. The ideas below are what it does not have.

**1. Live-archive fallback when every backup has ads.**
Evidence: 43 of 43 breaks clean (2026-12-11), 13 of 13 served in real browsers with <=2 s stills, vs 31-94 s black with blanking (2026-12-10) [M]; shipped by two projects [V]. Removes the black screen on roughly 60% of channels (those recording a public VOD); all client-side, three requests, no proxy. Costs: ~25 s behind live during the break, one restart in and out, 10 s segments, must match container (TS vs fMP4). Do the lookup at the usher request so it is ready at the first ad poll. Highest value, and the only item that works for logged-out viewers at mid-rolls.

**2. Ask the page's own token as `embed` without `X-Device-Id`/`Device-ID` (keep `Authorization`), instead of forcing `popout`.**
Evidence: pre-roll at 0 of 221 (logged out) and 0 of 114 (logged in) loads outside channel runs vs 35 of 70 / 6 of 114 for `popout`; with the built extension 0 of 99 loads vs 22 of 96 [M, 2026-12-11, Purple `94d15189`]. One-line change to `ForceAccessTokenPlayerType` plus dropping two headers on that request only. Caveats: evening sample 5 of 32; does nothing inside channel-wide runs (item 1 covers those); one day of data; it conflicts with upstream's own smaller test, where the `popout` rewrite gave 0 ads in 30 logged-out fresh visits against 5 of 30 without vaft (2026-12-03, three channels; repo `CLAUDE.md`, `twitchAdSolutions_playerType` entry) [M], so A/B it rather than assume; `embed` from the twitch.tv origin was reported to return a GQL error with full page headers, so keep `popout` as fallback on error.

**3. For a logged-in viewer, race signed-in mobile/PbP candidates against the signed-out ones.**
Add `picture-by-picture` (web), `site`@`android`, `site`@`ios`, `autoplay`@`android` **with** `Authorization` next to the current signed-out list, first clean wins, and log which wins. Evidence: 26 of 27 mid-rolls on 2026-12-11 vs 6 of 27 for signed-out `site` [M]; but 0 of 11 on the afternoon of 12-06 and vaft's own 12-09 result favoured signed-out [M]. The parser for platform suffixes already exists (`parseBackupCandidate`). Because the winning bucket flips within days, the value is in trying both and pinning per break, not in picking one.

**4. Session hygiene beyond holding.**
(a) Open backup sessions at page load and again when the page requests its `picture-by-picture` master (3-14 s before most mid-rolls, B-044) instead of at the first ad poll; (b) keep them read at least every 10 min (unread 20 min or more, most began a fresh pre-roll; none up to 10 min, B-071); (c) at most one new token per type per 30 s inside a break (Purple F-61; a forced break cost 360-451 tokens before that); (d) persist the clean or oldest session per type in `sessionStorage` for 10 min so a reload does not start every backup's ad over (62 of 62 logged in and 269 of 320 logged out stayed clean across a reload, B-068; Purple F-60). Mostly helps pre-rolls and reload-triggered breaks; at mid-rolls old sessions were no better than new ones logged out.

**5. Use Twitch's own side-player session instead of blanking its token request.**
Let the page's `picture-by-picture` request through (answer the page with an empty master as Purple does), keep its session as a 360p candidate, and treat the request as a "break in ~10 s" signal for item 4a. Evidence: clean through a whole forced break (changeover, 2026-12-08) [U]; 26 of 27 logged in on 12-11 [M]; but can carry its own pod [M, upstream 12-03].

**6. Never leave the viewer on black with nothing coming: a deliberate last resort.**
When no source is clean after ~10 s and there is no archive, stop searching and either (a) show a countdown from `X-TV-TWITCH-AD-POD-FILLED-DURATION` over the blanked player, or (b) let the ad segments play muted and covered (TTV Ad Mute / adswap policy). (b) keeps the buffer continuous, so no post-break stall, A/V drift or reload, and the session finishes its ad once instead of being re-served. Evidence is design-level plus the measured "new session = new ad" rule; no A/B numbers.

**7. Outside the script (most reliable, different trade-off).** Turbo; or TTV LOL PRO on Firefox with a self-hosted HTTP proxy in a country that is ad-free today, in non-optimized mode if ads leak (every weaver request proxied). Needs the extension proxy API; a userscript cannot do it.

**Not worth more effort now:** new platform spoofs (`ps4`/`ps5`, `channel_home_live`, `dashboard`) decayed within days; segment merge (nothing live left to merge); ad-beacon spoofing (unmeasured, may fingerprint); v1 playlist proxies (dead); low-res rendition of the page's own session (0 of 75 logged in).

---

## 8. Project status sheet (as read 2026-12-14)

| Project | Last push | Method | Status |
|---|---|---|---|
| ryanbr/TwitchAdSolutions (vaft) | 2026-12-11 | backup swap, hold/recheck, blank | black screen when all backups have ads (#339, #370, #402 open) [U] |
| arthurbolsoni/Purple-adblock | 2026-12-12 (2.10.0) | vaft-derived + embed page token + merge + **archive** | most complete; best documented [V] |
| GosuDRM/TTV-AB | 2026-12-14 (42.0.0) | backup swap, hold, "recording" fallback, ad spoofing | archive fallback new and field-unproven by its own note [V] |
| jackboykin/changeover | 2026-12-11 (0.1.10) | signed-out embed/popout/android, side player, blank | maintainer: signed-out no longer reliable (2026-12-08) [U] |
| wojciechjablonski96/twitch-adswap | 2026-12-13 (1.6.0) | backup swap, PbP mirror, lets ad play after 10 s | active [V] |
| chardido/twizen-adblock | 2026-11-27 | `site`@`ps4` with Client-ID alone | its recipe is dead (section 2) [M] |
| xBandaku, Helli24, GiginoTV, Wibias forks | 2026-12 | vaft variants (GiginoTV adds optional self-hosted manifest proxy) | same wall [U] |
| AdGuard Extra 1.1.41 | userscript CDN | pixeltris-era vaft: `embed`, `site`, `autoplay`, `picture-by-picture`, all as `platform:"ios"`; page token `popout`; blank | black screen reports since ~late Nov (AdguardFilters #231213, 2026-12-07..13) [U] |
| younesaassila/ttv-lol-pro | 2026-11-29 (2.6.3, no functional change) | HTTP proxy for token + usher + first weaver request | not confirmed either way after the Nov IP change |
| AlyoshaVasilieva/luminous-ttv, TTV-LOL API, 2bc4/streamlink-ttvlol (2026-07) | | v1 playlist proxy | dead since ~2026-11-12 [M] |
| crackededed/Xtra (Android) | 2026-12-01 | proxies, "video swap" 360p, own GQL token | ads since 2026-11 (#1092 open, #1110) [U] |
| streamlink | 2026-12-12 | filters ad segments (always on; `--twitch-disable-ads` now a hidden no-op flag), token `embed`/`site` | output pauses for the pod; no ad shown [V] |
| yt-dlp | 2026-12-13 | no live ad handling (`site`/`web`); `--live-from-start` = the archive | n/a [V] |
| muleyo/VideoAdBlockForTwitch | 2026-12-13 | usher redirected to a Turbo-account server | third-party server, shared account [V] |
| Alternate Player for Twitch.tv | AMO 2026-06-29 | own player, strips, 160p during ads; no HEVC/1440p | "stopped working" review 2026-12-14 [U] |
| drj101687/ttv-ad-mute | 2025-07-12 | mute tab + cover | not checked live |
| zGato/ScrewTwitchAds (2025-03), Nerixyz/ttv-tools (2022), ttv_adEraser (2020), pixeltris (archived) | | | stale. `cleberg/twitch-adblock` does not exist (404) |

## 9. Sources

- vaft upstream: https://github.com/ryanbr/TwitchAdSolutions (CHANGELOG.md, CLAUDE.md "Ad Signifiers"/"Backup Player Types", `vaft/vaft.user.js` at `0fbb1a9`); commits `9c9dc0a` (2026-12-03), `27a8df09` (2026-12-09), `d9b92e88` (2026-12-07); issues #268, #338, #339, #370, #402.
- Purple AdBlock: https://github.com/arthurbolsoni/Purple-adblock — `docs/server/{ads,tokens,behaviors,playlists}.md`, `docs/feat.md`, `docs/findings/2026-12-11-ad-census.md`, `2026-12-10-free-streams.md`, `2026-12-10-archive-fallback.md`, `2026-12-06-android-backups-with-ads.md`, `2026-12-06-backups-all-ads-afternoon.md`; commits `94d15189`, `33375ff5`, `b28ba007`, `402aeec2`, `cd7d248e`, `38550a1d`, `4ab0b62b`.
- TTV-AB: https://github.com/GosuDRM/TTV-AB — commits `be95251f`, `7cc3643c`, `05b2888b`, `ca90b887`; README.
- TTV LOL PRO: https://github.com/younesaassila/ttv-lol-pro (branch `v2`: `src/page/getFetch.ts`, `src/common/ts/isRequestTypeProxied.ts`, `src/background/handlers/onProxyRequest.ts`, `src/store/getDefaultState.ts`); issues #443, #441, #429, #428; discussions #151, #415; releases v2.5.1..v2.6.3; wiki https://wiki.cdn-perfprod.com/must-read/how-it-works.md , `/proxy-information.md`, `/faq.md`.
- luminous-ttv: https://github.com/AlyoshaVasilieva/luminous-ttv/issues/36 , /35 , /33.
- Xtra: https://github.com/crackededed/Xtra/issues/1092 , /1110.
- changeover: https://github.com/jackboykin/changeover (commits `b71972f`, `e9ac258c`, `4d426cca`, `c9802c23`, `b75fcfa0`).
- twizen-adblock: https://github.com/chardido/twizen-adblock (`src/net/playback.ts`, README, `fe1390ac`).
- twitch-adswap: https://github.com/wojciechjablonski96/twitch-adswap (README; `d98ad65b`, `6dbaab81`, `8b6d10af`, `a2bfea35`).
- VideoAdBlockForTwitch: https://github.com/muleyo/VideoAdBlockForTwitch (README).
- AdGuard Extra userscript v1.1.41: https://userscripts.adtidy.org/release/adguard-extra/1.0/adguard-extra.user.js ; https://github.com/AdguardTeam/AdguardFilters/issues/231213.
- streamlink: https://github.com/streamlink/streamlink/blob/master/src/streamlink/plugins/twitch.py ; commits `00168fce`, `4274168c`, `a523ff56`.
- yt-dlp: https://github.com/yt-dlp/yt-dlp/blob/master/yt_dlp/extractor/twitch.py.
- uBlock: https://github.com/uBlockOrigin/uAssets/issues/5184.
- Fork threads: https://github.com/Helli24/TwitchAdSolutions/issues/36 , https://github.com/xBandaku/TwitchAdSolutions/issues/90.
- AMO API: `addons/addon/twitch_5/`, `ratings/rating/?addon=twitch_5`, `ratings/rating/?addon=ttv-lol-pro`.
- Secondary (context only): https://adguard.com/en/blog/twitch-ad-blockers-youtube.html ; tubefilter 2026-06-28 and 2026-02-12 pieces on ad length and pause ads (seen as search results, not read in full).
