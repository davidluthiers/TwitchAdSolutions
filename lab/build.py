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
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUR_VERSION = "0.1.0"


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read().replace("\r\n", "\n")


ARCHIVE_SRC = read(os.path.join(HERE, "src", "archive.js"))

# (name, anchor, replacement). "@@" in a replacement stands for the anchor itself.
PATCHES = [
    ("header: name", "// @name         TwitchAdSolutions (vaft)", "// @name         TwitchAdSolutions (vaft + live archive, davidluthiers fork)"),
    ("header: namespace", "// @namespace    https://github.com/ryanbr/TwitchAdSolutions", "// @namespace    https://github.com/davidluthiers/TwitchAdSolutions"),
    # No update URLs: a userscript manager must not replace this build with upstream's file.
    ("header: updateURL", "// @updateURL    https://github.com/ryanbr/TwitchAdSolutions/raw/master/vaft/vaft.user.js\n", ""),
    ("header: downloadURL", "// @downloadURL  https://github.com/ryanbr/TwitchAdSolutions/raw/master/vaft/vaft.user.js\n", ""),
    ("version line",
     "console.log('[AD DEBUG] TwitchAdSolutions vaft v' + ourTwitchAdSolutionsVersion + ' loading');",
     "console.log('[AD DEBUG] TwitchAdSolutions vaft v' + ourTwitchAdSolutionsVersion + ' loading (fork " + OUR_VERSION + ": live-archive fallback)');"),
    ("option default",
     "        scope.SimulatedAdsDepth = 0;",
     "@@\n        scope.ArchiveFallback = 'first';// this fork: 'first' serves a break from the channel's live recording before any backup search; 'off' is upstream's behaviour (twitchAdSolutions_archiveFallback)\n        scope.ArchiveRestart = 'both';// experiment: when the player is restarted (pause and play) around the recording: 'both', 'exit' or 'none' (twitchAdSolutions_archiveRestart)"),
    ("streamInfo fields",
     "            UsherParams: usherParams,",
     "@@\n            Archive: null,// this fork: the channel's live recording (see archiveLookup)\n            ArchiveServing: false,// the player is on the recording for this break\n            ArchiveStartedAt: 0,\n            ArchiveMisses: 0,\n            AdSecondsLeft: -1,// this fork: seconds until the main stream's declared ad end, for the banner's countdown"),
    ("blob: functions",
     "                    ${createStreamInfo.toString()}",
     "@@\n                    ${archiveWindow.toString()}\n                    ${archiveLookup.toString()}\n                    ${getArchivePlaylist.toString()}"),
    ("blob: option",
     "                    CapturePlaylists = ${CapturePlaylists};",
     "@@\n                    ArchiveFallback = ${JSON.stringify(ArchiveFallback)};\n                    ArchiveRestart = ${JSON.stringify(ArchiveRestart)};"),
    ("localStorage option",
     "        const lsBackupTokensSignedOut = localStorage.getItem('twitchAdSolutions_backupTokensSignedOut');",
     "        const lsArchiveFallback = localStorage.getItem('twitchAdSolutions_archiveFallback');\n"
     "        if (lsArchiveFallback === 'off' || lsArchiveFallback === 'first') {\n"
     "            ArchiveFallback = lsArchiveFallback;\n"
     "        } else if (lsArchiveFallback !== null) {\n"
     "            console.log('[AD DEBUG] twitchAdSolutions_archiveFallback is set to ' + JSON.stringify(lsArchiveFallback) + ' — ignored; use first or off');\n"
     "        }\n"
     "        const lsArchiveRestart = localStorage.getItem('twitchAdSolutions_archiveRestart');\n"
     "        if (lsArchiveRestart === 'both' || lsArchiveRestart === 'exit' || lsArchiveRestart === 'none') { ArchiveRestart = lsArchiveRestart; }\n"
     "        console.log('[AD DEBUG] Config: ArchiveFallback = ' + ArchiveFallback + ', ArchiveRestart = ' + ArchiveRestart);\n"
     "@@"),
    ("functions", "    function parseAttributes(str) {", ARCHIVE_SRC + "@@"),
    # Look the recording up as soon as the stream session exists, so it is ready when a break starts.
    ("pre-warm",
     "                                    StreamInfos[channelName] = streamInfo = createStreamInfo(channelName, encodingsM3u8, parsedUrl.search);",
     "@@\n                                    if (ArchiveFallback !== 'off') { archiveLookup(streamInfo, realFetch); }"),
    # An ad-laden poll: the recording first. HEVC/AV1 streams keep upstream's path for now.
    ("serve on ad poll",
     "            const isEnhanced = currentCodecFamily === 'hevc' || currentCodecFamily === 'av1';",
     "@@\n"
     "            {\n"
     "                const adEndAt = Math.max(streamInfo.AdPodEndAt || 0, streamInfo.AdDeclaredEndAt || 0);\n"
     "                const mainEdgeNow = getPlaylistEdgeMs(textStr);\n"
     "                streamInfo.AdSecondsLeft = adEndAt > 0 && mainEdgeNow > 0 && adEndAt - mainEdgeNow < 600000 ? Math.max(0, (adEndAt - mainEdgeNow) / 1000) : -1;\n"
     "            }\n"
     "            if (ArchiveFallback !== 'off' && !isEnhanced && !streamInfo.IsUsingModifiedM3U8 && !streamInfo.NumStrippedAdSegments && !streamInfo.LastCommittedBackupPlayerType) {\n"
     "                const archiveAskedAt = Date.now();\n"
     "                const archiveText = await getArchivePlaylist(streamInfo, textStr, currentResolution, realFetch);\n"
     "                if (archiveText && streamInfo.IsShowingAd) {\n"
     "                    if (!streamInfo.ArchiveServing) {\n"
     "                        streamInfo.ArchiveServing = true;\n"     "                        streamInfo.ArchiveMisses = 0;\n"
     "                        streamInfo.ArchiveStartedAt = Date.now();\n"
     "                        const wasPlaying = streamInfo.LastCleanNativePlaylistAt > 0;\n"
     "                        console.log('[AD DEBUG] Blocking' + (streamInfo.IsMidroll ? ' midroll ' : ' ') + 'ads (archive) — serving the live recording, ready in ' + (Date.now() - archiveAskedAt) + 'ms' + (wasPlaying ? ', ' + (ArchiveRestart === 'both' ? 'restarting the player onto it' : 'no restart (ArchiveRestart = ' + ArchiveRestart + ')') : ', the player starts on it'));\n"
     "                        // The recording runs a few seconds behind and its segments do not end where the player's last one did.\n"
     "                        if (wasPlaying && ArchiveRestart === 'both') { postMessage({ key: 'PauseResumePlayer' }); }\n"
     "                    }\n"
     "                    postMessage({ key: 'UpdateAdBlockBanner', isMidroll: streamInfo.IsMidroll, hasAds: streamInfo.IsShowingAd, isStrippingAdSegments: false, numStrippedAdSegments: 0, activeBackupPlayerType: 'archive' });\n"
     "                    return archiveText;\n"
     "                }\n"
     "                if (streamInfo.ArchiveServing && streamInfo.IsShowingAd && streamInfo.Archive && streamInfo.Archive.state === 'ready' && (streamInfo.ArchiveMisses = (streamInfo.ArchiveMisses || 0) + 1) <= 4) {\n"
     "                    // One read that failed is not the recording gone: an empty poll makes the player ask again in a moment.\n"
     "                    await new Promise((resolve) => setTimeout(resolve, 400));\n"
     "                    const archiveRetry = await getArchivePlaylist(streamInfo, textStr, currentResolution, realFetch);\n"
     "                    if (archiveRetry && streamInfo.IsShowingAd) { streamInfo.ArchiveMisses = 0; return archiveRetry; }\n"
     "                }\n"
     "                if (streamInfo.ArchiveServing) {\n"
     "                    streamInfo.ArchiveServing = false;\n"
     "                    if (streamInfo.Archive) { streamInfo.Archive.base = null; streamInfo.Archive.newest = null; }\n"
     "                    console.log('[AD DEBUG] Archive: lost the recording ' + ((Date.now() - streamInfo.ArchiveStartedAt) / 1000).toFixed(1) + 's into serving it — continuing this break with the backup search');\n"
     "                }\n"
     "            }"),
    # Break end: say so, and restart the player onto the main playlist instead of the reload
    # chain (a reload is a new session, which Twitch can give its own ad).
    ("teardown: capture",
     "                streamInfo.IsShowingAd = false;\n                streamInfo.IsStrippingAdSegments = false;",
     "                const archiveServedThisBreak = !!streamInfo.ArchiveServing;\n"
     "                streamInfo.ArchiveServing = false;\n"
     "                if (streamInfo.Archive) { streamInfo.Archive.base = null; streamInfo.Archive.newest = null; }\n"
     "@@"),
    ("teardown: restart",
     "                    if (streamInfo.LastCommittedBackupPlayerType && skipReloadAfterRelease) {",
     "                    if (archiveServedThisBreak) {\n"
     "                        console.log('[AD DEBUG] Archive: break over after ' + ((Date.now() - streamInfo.ArchiveStartedAt) / 1000).toFixed(1) + 's on the recording — restarting the player onto the live playlist');\n"
     "                        if (ArchiveRestart !== 'none') { postMessage({ key: 'PauseResumePlayer' }); }\n"
     "                    } else if (streamInfo.LastCommittedBackupPlayerType && skipReloadAfterRelease) {"),
    # The clean polls that precede the break's end still go to the recording: the break is
    # only over after three of them, and until then the ad can come back.
    ("serve until break end",
     "        postMessage({\n            key: 'UpdateAdBlockBanner',\n            isMidroll: streamInfo.IsMidroll,\n            hasAds: streamInfo.IsShowingAd,\n            isStrippingAdSegments: streamInfo.IsStrippingAdSegments,\n            numStrippedAdSegments: streamInfo.NumStrippedAdSegments,\n            activeBackupPlayerType: streamInfo.ActiveBackupPlayerType,\n            allBackupsAdLaden: streamInfo.AllBackupsAdLadenAt > 0 || streamInfo.MainHeldForAdsAt > 0\n        });\n        return textStr;\n    }",
     "        if (streamInfo.IsShowingAd && streamInfo.ArchiveServing && !haveAdTags) {\n"
     "            const archiveTail = await getArchivePlaylist(streamInfo, textStr, streamInfo.Urls[url], realFetch);\n"
     "            if (archiveTail && streamInfo.IsShowingAd) {\n"
     "                postMessage({ key: 'UpdateAdBlockBanner', isMidroll: streamInfo.IsMidroll, hasAds: true, isStrippingAdSegments: false, numStrippedAdSegments: 0, activeBackupPlayerType: 'archive' });\n"
     "                return archiveTail;\n"
     "            }\n"
     "        }\n"
     "        postMessage({\n            key: 'UpdateAdBlockBanner',\n            isMidroll: streamInfo.IsMidroll,\n            hasAds: streamInfo.IsShowingAd,\n            isStrippingAdSegments: streamInfo.IsStrippingAdSegments,\n            numStrippedAdSegments: streamInfo.NumStrippedAdSegments,\n            activeBackupPlayerType: streamInfo.ActiveBackupPlayerType,\n            allBackupsAdLaden: streamInfo.AllBackupsAdLadenAt > 0 || streamInfo.MainHeldForAdsAt > 0,\n            adSecondsLeft: streamInfo.IsShowingAd && haveAdTags ? streamInfo.AdSecondsLeft : -1\n        });\n        return textStr;\n    }"),
    # No ad-free source: say so and count down, instead of a bare loading circle.
    ("banner countdown",
     "(data.activeBackupPlayerType ? ' (' + data.activeBackupPlayerType + ')' : '');// + (data.numStrippedAdSegments > 0",
     "(data.activeBackupPlayerType ? ' (' + data.activeBackupPlayerType + ')' : '') + (data.isStrippingAdSegments && data.adSecondsLeft >= 0 ? ' \u2014 no ad-free source for this break, the stream returns in about ' + (Math.ceil(data.adSecondsLeft) + 4) + 's' : '');// + (data.numStrippedAdSegments > 0"),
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
