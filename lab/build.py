"""Build this fork's script from upstream's vaft plus our patch layer.

Usage: python lab/build.py [--base=vaft/vaft.user.js]

Upstream's files are never edited, so `git merge upstream/master` stays clean.
Each patch names an anchor that must occur exactly once in upstream's file; when
upstream changes that spot the build stops and names the patch, instead of
producing a script that silently lost a change.

Outputs (lab/build/):
  ours.user.js             userscript (Violentmonkey / Tampermonkey), and what the test addon injects
  ours-ublock-origin.js    uBlock Origin scriptlet resource for userResourcesLocation
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUR_VERSION = "0.2.0"


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read().replace("\r\n", "\n")


ARCHIVE_SRC = read(os.path.join(HERE, "src", "archive.js"))
ARCHIVE_FUNCTIONS = ["archiveWindow", "archiveLookup", "getArchivePlaylist", "archiveResolutionFor", "archiveEnter", "archiveLeave"]

BANNER_POST = """        postMessage({
            key: 'UpdateAdBlockBanner',
            isMidroll: streamInfo.IsMidroll,
            hasAds: streamInfo.IsShowingAd,
            isStrippingAdSegments: streamInfo.IsStrippingAdSegments,
            numStrippedAdSegments: streamInfo.NumStrippedAdSegments,
            activeBackupPlayerType: streamInfo.ActiveBackupPlayerType,
            allBackupsAdLaden: streamInfo.AllBackupsAdLadenAt > 0 || streamInfo.MainHeldForAdsAt > 0"""

ARCHIVE_BANNER = "postMessage({ key: 'UpdateAdBlockBanner', isMidroll: streamInfo.IsMidroll, hasAds: true, isStrippingAdSegments: false, numStrippedAdSegments: 0, activeBackupPlayerType: 'archive' });"

# Runs on every ad-laden poll, while textStr is still the main playlist.
ON_AD_POLL = r"""
            {
                const adEndAt = Math.max(streamInfo.AdPodEndAt || 0, streamInfo.AdDeclaredEndAt || 0);
                const mainEdgeNow = getPlaylistEdgeMs(textStr);
                streamInfo.AdSecondsLeft = adEndAt > 0 && mainEdgeNow > 0 && adEndAt - mainEdgeNow < 600000 ? Math.max(0, (adEndAt - mainEdgeNow) / 1000) : -1;
            }
            const archiveMainText = textStr;// the backup search below replaces textStr
            const archiveUsable = ArchiveFallback !== 'off' && !isEnhanced && !streamInfo.IsUsingModifiedM3U8;// HEVC/AV1 streams keep upstream's path for now
            // A shadow run is this function called again by the block below, off the player's
            // request: it carries on upstream's search for a live source while the player is
            // on the recording, and its returned playlist is thrown away.
            const archiveShadow = arguments[3] === true;
            if (archiveUsable && !archiveShadow && (streamInfo.ArchiveServing || (ArchiveFallback === 'first' && !streamInfo.NumStrippedAdSegments && !streamInfo.LastCommittedBackupPlayerType))) {
                const archiveAskedAt = Date.now();
                const archiveText = await getArchivePlaylist(streamInfo, archiveMainText, archiveResolutionFor(streamInfo, currentResolution), realFetch);
                if (archiveText && streamInfo.IsShowingAd) {
                    archiveEnter(streamInfo, 'tried before any live source (ArchiveFallback = first), ready in ' + (Date.now() - archiveAskedAt) + 'ms');
                    // The player gets the recording at once. A search takes up to 4s, and a player
                    // that has just been restarted has nothing buffered to wait with.
                    if (ArchiveFallback === 'last' && !streamInfo.ArchiveShadowBusy && Date.now() - streamInfo.ArchiveShadowAt >= 2000) {
                        streamInfo.ArchiveShadowBusy = true;
                        streamInfo.ArchiveShadowAt = Date.now();
                        processM3U8(url, archiveMainText, realFetch, true).catch((err) => {
                            console.log('[AD DEBUG] Archive: the background search for a live source failed (' + (err && err.message ? err.message : err) + ')');
                        }).finally(() => { streamInfo.ArchiveShadowBusy = false; });
                    }
                    @BANNER@
                    return archiveText;
                }
                archiveLeave(streamInfo, 'lost the recording, continuing this break with the backup search,', false);
            }"""

# Runs after upstream's backup search has chosen what to serve, before it blanks ad segments.
# Live first: a backup at the live edge with no ad is what the viewer gets, with no delay.
# Only when there is none does the recording stand in, and the search above keeps running on
# every poll, so the player moves to a live source the moment one is ad-free.
BEFORE_STRIP = r"""            if (archiveUsable && ArchiveFallback === 'last' && streamInfo.IsShowingAd) {
                const liveSourceClean = !!backupM3u8 && !backupCommitHasAds && SimulatedAdsDepth < 90;// simulateAds(90+) stands for "every backup has ads"
                if (archiveShadow) {
                    // The next request from the player takes the normal path and is served the backup.
                    if (liveSourceClean) { archiveLeave(streamInfo, 'the ' + backupPlayerType + ' live backup is ad-free, moving to it', true); }
                    return textStr;
                }
                if (!liveSourceClean) {
                    const archiveAskedAt = Date.now();
                    const archiveText = await getArchivePlaylist(streamInfo, archiveMainText, archiveResolutionFor(streamInfo, currentResolution), realFetch);
                    if (archiveText && streamInfo.IsShowingAd) {
                        archiveEnter(streamInfo, 'no ad-free live source (' + (streamInfo.LoggedBackupAdsByType ? streamInfo.LoggedBackupAdsByType.size : 0) + ' backup type(s) had ads), ready in ' + (Date.now() - archiveAskedAt) + 'ms');
                        @BANNER@
                        return archiveText;
                    }
                    archiveLeave(streamInfo, 'lost the recording, the ad is blanked until a source is ad-free,', false);
                } else {
                    archiveLeave(streamInfo, 'the ' + backupPlayerType + ' live backup is ad-free, moving to it', true);
                }
            }
@@"""

# The clean polls that precede the break's end still go to the recording: the break is only
# over after three of them, and until then the ad can come back.
TAIL = r"""        if (streamInfo.IsShowingAd && streamInfo.ArchiveServing && !haveAdTags) {
            const archiveTail = await getArchivePlaylist(streamInfo, textStr, archiveResolutionFor(streamInfo, streamInfo.Urls[url]), realFetch);
            if (archiveTail && streamInfo.IsShowingAd) {
                @BANNER@
                return archiveTail;
            }
        }
        streamInfo.PollsServed++;
@POST@,
            adSecondsLeft: streamInfo.IsShowingAd && haveAdTags ? streamInfo.AdSecondsLeft : -1
        });
        return textStr;
    }"""

LOCAL_STORAGE = r"""        const lsArchiveFallback = localStorage.getItem('twitchAdSolutions_archiveFallback');
        if (lsArchiveFallback === 'off' || lsArchiveFallback === 'first' || lsArchiveFallback === 'last') {
            ArchiveFallback = lsArchiveFallback;
        } else if (lsArchiveFallback !== null) {
            console.log('[AD DEBUG] twitchAdSolutions_archiveFallback is set to ' + JSON.stringify(lsArchiveFallback) + ' — ignored; use last, first or off');
        }
        const lsArchiveRestart = localStorage.getItem('twitchAdSolutions_archiveRestart');
        if (lsArchiveRestart === 'both' || lsArchiveRestart === 'exit' || lsArchiveRestart === 'none') { ArchiveRestart = lsArchiveRestart; }
        const lsArchiveQuality = localStorage.getItem('twitchAdSolutions_archiveQuality');
        if (lsArchiveQuality === 'sticky' || lsArchiveQuality === 'follow') { ArchiveQuality = lsArchiveQuality; }
        if (localStorage.getItem('twitchAdSolutions_signedInMobileBackups') === 'false') { SignedInMobileBackups = false; }
        console.log('[AD DEBUG] Config: ArchiveFallback = ' + ArchiveFallback + ', ArchiveRestart = ' + ArchiveRestart + ', ArchiveQuality = ' + ArchiveQuality + ', SignedInMobileBackups = ' + SignedInMobileBackups);
@@"""

OPTIONS = r"""@@
        scope.ArchiveFallback = 'last';// this fork (twitchAdSolutions_archiveFallback): 'last' tries live backups first and plays the channel's live recording only while none is ad-free; 'first' plays the recording before any backup search; 'off' is upstream's behaviour
        scope.ArchiveRestart = 'both';// experiment (twitchAdSolutions_archiveRestart): when the player is restarted (pause and play) around the recording: 'both', 'exit' or 'none'
        scope.SignedInMobileBackups = true;// (twitchAdSolutions_signedInMobileBackups, 'false' to turn off): for a logged-in viewer, try site@android and site@ios with the login before upstream's signed-out list
        scope.ArchiveSearchBudgetMs = 1200;// how long the first search of a break may run before the recording takes over
        scope.ArchiveQuality = 'sticky';// (twitchAdSolutions_archiveQuality): 'sticky' keeps the pre-break quality on the recording, 'follow' gives the rung the player asks for"""

FIELDS = r"""@@
            Archive: null,// this fork: the channel's live recording (see archiveLookup)
            ArchiveServing: false,// the player is on the recording
            ArchiveStartedAt: 0,
            ArchiveResolution: null,// the quality kept for this stay on the recording (archiveResolutionFor)
            ArchiveLastResolution: null,// the variant polled on the last clean poll: the quality playing before a break
            ArchiveCleanPolls: 0,
            ArchiveShadowBusy: false,// a background search for a live source is running
            ArchiveShadowAt: 0,
            PollsServed: 0,// playlists handed to the player by processM3U8's normal exit: 0 means it has not started yet
            AdSecondsLeft: -1,// seconds until the main stream's declared ad end, for the banner's countdown"""

TEARDOWN_CAPTURE = r"""                const archiveServedThisBreak = !!streamInfo.ArchiveServing;
                if (archiveServedThisBreak && hadStrippedSegments) {
                    // Upstream's reload decision below does not know the player is on the recording.
                    archiveLeave(streamInfo, 'break over', true);
                }
@@"""

TEARDOWN_RESTART = r"""                    if (archiveServedThisBreak) {
                        // A restart, not upstream's reload chain: a reload is a new session, which Twitch can give its own ad.
                        archiveLeave(streamInfo, 'break over, back to the live playlist', true);
                    } else if (streamInfo.LastCommittedBackupPlayerType && skipReloadAfterRelease) {"""

# (name, anchor, replacement). "@@" in a replacement stands for the anchor itself.
PATCHES = [
    ("header: name", "// @name         TwitchAdSolutions (vaft)", "// @name         TwitchAdSolutions (vaft + live archive, davidluthiers fork)"),
    ("header: namespace", "// @namespace    https://github.com/ryanbr/TwitchAdSolutions", "// @namespace    https://github.com/davidluthiers/TwitchAdSolutions"),
    # No update URLs: a userscript manager must not replace this build with upstream's file.
    ("header: updateURL", "// @updateURL    https://github.com/ryanbr/TwitchAdSolutions/raw/master/vaft/vaft.user.js\n", ""),
    ("header: downloadURL", "// @downloadURL  https://github.com/ryanbr/TwitchAdSolutions/raw/master/vaft/vaft.user.js\n", ""),
    ("version line",
     "console.log('[AD DEBUG] TwitchAdSolutions vaft v' + ourTwitchAdSolutionsVersion + ' loading');",
     "console.log('[AD DEBUG] TwitchAdSolutions vaft v' + ourTwitchAdSolutionsVersion + ' loading (fork " + OUR_VERSION + ": live first, live-archive fallback)');"),
    ("option defaults", "        scope.SimulatedAdsDepth = 0;", OPTIONS),
    ("streamInfo fields", "            UsherParams: usherParams,", FIELDS),
    ("blob: functions",
     "                    ${createStreamInfo.toString()}",
     "@@" + "".join("\n                    ${" + name + ".toString()}" for name in ARCHIVE_FUNCTIONS)),
    ("blob: options",
     "                    CapturePlaylists = ${CapturePlaylists};",
     "@@\n                    ArchiveFallback = ${JSON.stringify(ArchiveFallback)};\n                    ArchiveRestart = ${JSON.stringify(ArchiveRestart)};\n                    ArchiveQuality = ${JSON.stringify(ArchiveQuality)};\n                    SignedInMobileBackups = ${SignedInMobileBackups};"),
    ("localStorage options", "        const lsBackupTokensSignedOut = localStorage.getItem('twitchAdSolutions_backupTokensSignedOut');", LOCAL_STORAGE),
    ("functions", "    function parseAttributes(str) {", ARCHIVE_SRC + "@@"),
    # Look the recording up as soon as the stream session exists, so it is ready when a break starts.
    ("pre-warm",
     "                                    StreamInfos[channelName] = streamInfo = createStreamInfo(channelName, encodingsM3u8, parsedUrl.search);",
     "@@\n                                    if (ArchiveFallback !== 'off') { archiveLookup(streamInfo, realFetch); }"),
    # The quality playing before a break is the one polled on clean polls.
    ("pre-break quality",
     "            streamInfo.LastCleanNativePlaylistAt = Date.now();",
     "@@\n            if (streamInfo.Urls[url]) { streamInfo.ArchiveLastResolution = streamInfo.Urls[url]; streamInfo.ArchiveCleanPolls++; }"),
    ("on ad poll",
     "            const isEnhanced = currentCodecFamily === 'hevc' || currentCodecFamily === 'av1';",
     "@@" + ON_AD_POLL.replace("@BANNER@", ARCHIVE_BANNER)),
    # The search asks one type after another, about half a second each, and the player gets no
    # playlist meanwhile. When the first types have no ad-free stream and the recording is
    # ready, stop there for this poll: the recording takes over and the search goes on from
    # the next poll, with the player on a 10 to 20s buffer.
    ("search budget",
     "            for (let playerTypeIndex = 0; !backupM3u8 && playerTypeIndex < playerTypesToTry.length; playerTypeIndex++) {",
     "@@\n"
     "                if (archiveUsable && ArchiveFallback === 'last' && !streamInfo.ArchiveServing && !holdingLastResort && playerTypeIndex > 0 && Date.now() - backupSearchStart > ArchiveSearchBudgetMs && streamInfo.Archive && streamInfo.Archive.state === 'ready') {\n"
     "                    console.log('[AD DEBUG] Archive: no ad-free live source after ' + (Date.now() - backupSearchStart) + 'ms and ' + playerTypeIndex + ' type(s) — the recording takes over while the search goes on');\n"
     "                    break;\n"
     "                }"),
    ("before strip", "            const stripEnhanced = isEnhanced && streamInfo.ModifiedM3U8;", BEFORE_STRIP.replace("@BANNER@", ARCHIVE_BANNER)),
    ("teardown: capture", "                streamInfo.IsShowingAd = false;\n                streamInfo.IsStrippingAdSegments = false;", TEARDOWN_CAPTURE),
    ("teardown: restart", "                    if (streamInfo.LastCommittedBackupPlayerType && skipReloadAfterRelease) {", TEARDOWN_RESTART),
    ("tail", BANNER_POST + "\n        });\n        return textStr;\n    }", TAIL.replace("@BANNER@", ARCHIVE_BANNER).replace("@POST@", BANNER_POST)),
    # Live candidates asked WITH the viewer's login on the mobile platforms. For a logged-in viewer
    # the web types get the account's own break; on 11 Dec 2026 Purple AdBlock measured these
    # ad-free at 26 of 27 mid-rolls, at source quality (and with ads on 6 Dec: it flips).
    ("login candidates: parse",
     "        const raw = String(candidate || '');\n        let playerType = raw;",
     "        const signedIn = String(candidate || '').endsWith('@login');\n        const raw = String(candidate || '').replace(/@login$/, '');\n        let playerType = raw;"),
    ("login candidates: parsed",
     "        return { playerType: playerType, platform: platform, hasPlatformSuffix: playerType !== raw };",
     "        return { playerType: playerType, platform: platform, hasPlatformSuffix: playerType !== raw, signedIn: signedIn };"),
    ("login candidates: token",
     "        return gqlRequest(body, BackupTokensSignedOut === true);",
     "        return gqlRequest(body, BackupTokensSignedOut === true && !parsed.signedIn);"),
    ("login candidates: list",
     "            const playerTypesToTry = PreferLowQualityBackup ? [...BackupPlayerTypes, 'autoplay'] : [...BackupPlayerTypes];",
     "@@\n            if (SignedInMobileBackups && typeof AuthorizationHeader === 'string' && /^OAuth [a-z0-9]{20,}$/i.test(AuthorizationHeader)) {\n                playerTypesToTry.unshift('site-android@login', 'site-ios@login');// only for a logged-in page: signed out they would repeat site-IOS\n            }"),
    # No ad-free source at all: say so and count down, instead of a bare loading circle.
    ("banner countdown",
     "(data.activeBackupPlayerType ? ' (' + data.activeBackupPlayerType + ')' : '');// + (data.numStrippedAdSegments > 0",
     "(data.activeBackupPlayerType ? ' (' + data.activeBackupPlayerType + ')' : '') + (data.isStrippingAdSegments && data.adSecondsLeft >= 0 ? ' — no ad-free source for this break, the stream returns in about ' + (Math.ceil(data.adSecondsLeft) + 4) + 's' : '');// + (data.numStrippedAdSegments > 0"),
]


def build(base_path):
    text = read(base_path)
    for name, anchor, replacement in PATCHES:
        n = text.count(anchor)
        if n != 1:
            sys.exit(f"patch '{name}': its anchor occurs {n} times in {os.path.relpath(base_path, REPO)} (need exactly 1). Upstream changed this spot: update the patch in lab/build.py.")
        text = text.replace(anchor, replacement.replace("@@", anchor))
    return text


def to_ublock(userscript):
    """uBlock reads a resource up to its first blank line and drops lines that start with
    '#' or '// ' at column 0, so: no userscript header, no blank lines, and the resource
    header first. Our own source keeps to those rules; this checks it."""
    body = userscript.split("// ==/UserScript==\n", 1)[1]
    lines = [l for l in body.split("\n") if l.strip()]
    for i, l in enumerate(lines):
        if l.startswith("#") or l.startswith("// "):
            sys.exit(f"uBlock build: line {i + 1} starts at column 0 with a marker uBlock drops: {l[:60]!r}")
        if l.strip() in ("//", "/", "*", "|", "^", "://"):
            sys.exit(f"uBlock build: line {i + 1} would read as a filter for every site: {l!r}")
    return "twitch-videoad.js text/javascript\n" + "\n".join(lines) + "\n"


def main():
    opt = dict((a[2:].split("=", 1) + [""])[:2] for a in sys.argv[1:] if a.startswith("--"))
    base = os.path.join(REPO, opt.get("base", os.path.join("vaft", "vaft.user.js")))
    out_dir = os.path.join(HERE, "build")
    os.makedirs(out_dir, exist_ok=True)
    user = build(base)
    targets = {"ours.user.js": user, "ours-ublock-origin.js": to_ublock(user)}
    for name, text in targets.items():
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"wrote {os.path.relpath(path, REPO)} ({len(text) // 1024} KiB)")
    # Both must parse: the userscript whole, the scriptlet without its resource header.
    for name in targets:
        path = os.path.join(out_dir, name)
        src = read(path)
        if name.endswith("ublock-origin.js"):
            src = src.split("\n", 1)[1]
        r = subprocess.run(["node", "--check", "-"], input=src, capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0:
            sys.exit(f"{name} does not parse:\n{r.stderr[:800]}")
    print("both parse")


if __name__ == "__main__":
    main()
