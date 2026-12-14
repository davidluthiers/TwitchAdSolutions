"""Is a live channel's archive (the VOD Twitch records during the broadcast) usable as an ad-free source?

Usage: python lab/archive_probe.py <channel> [<channel> ...]

Logged out, no browser. For each channel: the newest archive and its status, a VOD
token, the usher VOD master, the newest segments of its best variant, and the live
playlist read at the same moment for comparison (ads listed, codecs, how far the
archive's newest segment ends behind the live edge).
"""

import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

CLIENT_ID = "kimne78kx3ncx6brgo4mv6wki5h1ko"   # the public web client id the page itself sends
TOKEN_HASH = "ed230aa1e33e07eebb8928504583da78a5173989fadfb1ac94be06a04f3cdbe9"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:162.0) Gecko/20100101 Firefox/162.0"
DEVICE = "".join(random.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(32))


def http(url, data=None, headers=None, timeout=15):
    req = urllib.request.Request(url, data=data, headers=dict({"User-Agent": UA}, **(headers or {})))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def gql(body):
    status, text = http("https://gql.twitch.tv/gql", json.dumps(body).encode(),
                        {"Client-ID": CLIENT_ID, "Content-Type": "text/plain;charset=UTF-8", "X-Device-Id": DEVICE})
    try:
        return status, json.loads(text)
    except ValueError:
        return status, {"raw": text[:200]}


def token(variables):
    status, ans = gql({"operationName": "PlaybackAccessToken", "variables": variables,
                       "extensions": {"persistedQuery": {"version": 1, "sha256Hash": TOKEN_HASH}}})
    data = (ans or {}).get("data") or {}
    tok = data.get("streamPlaybackAccessToken") or data.get("videoPlaybackAccessToken")
    return (tok["value"], tok["signature"]) if tok else None, status, ans


def variants(master):
    out, lines = [], master.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("#EXT-X-STREAM-INF") and i + 1 < len(lines):
            res = (re.search(r"RESOLUTION=(\d+x\d+)", line) or [None, "?"])[1]
            codecs = (re.search(r'CODECS="([^"]+)"', line) or [None, "?"])[1]
            fps = (re.search(r"FRAME-RATE=([\d.]+)", line) or [None, "?"])[1]
            out.append({"res": res, "codecs": codecs, "fps": fps, "url": lines[i + 1].strip()})
    return out


def segments(text):
    segs, dur, pdt, title = [], 0.0, None, ""
    for line in text.splitlines():
        if line.startswith("#EXTINF:"):
            m = re.match(r"#EXTINF:([\d.]+),?(.*)", line)
            dur, title = float(m.group(1)), m.group(2)
        elif line.startswith("#EXT-X-PROGRAM-DATE-TIME:"):
            pdt = line.split(":", 1)[1]
        elif line and not line.startswith("#"):
            segs.append({"dur": dur, "pdt": pdt, "title": title, "uri": line})
            pdt = None
    return segs


def head_value(text, tag):
    m = re.search(r"^" + re.escape(tag) + r":?(.*)$", text, re.M)
    return m.group(1).strip() if m else None


def probe(channel):
    out = {"channel": channel}
    status, ans = gql({"query": 'query { user(login: %s) { videos(first: 1, type: ARCHIVE, sort: TIME) { edges { node { id status createdAt lengthSeconds } } } stream { id createdAt } } }' % json.dumps(channel)})
    user = ((ans.get("data") or {}).get("user")) or {}
    edges = ((user.get("videos") or {}).get("edges")) or []
    node = edges[0]["node"] if edges else None
    out["live"] = bool(user.get("stream"))
    out["archive"] = node
    # Live side, for comparison.
    live_tok, st, _ = token({"isLive": True, "login": channel, "isVod": False, "vodID": "", "playerType": "site", "platform": "web"})
    live_text = None
    if live_tok:
        q = urllib.parse.urlencode({"allow_source": "true", "fast_bread": "true", "p": random.randint(0, 9999999), "player_backend": "mediaplayer",
                                    "playlist_include_framerate": "true", "reassignments_supported": "true", "supported_codecs": "av1,h265,h264",
                                    "sig": live_tok[1], "token": live_tok[0], "cdm": "wv", "player_version": "1.40.0"})
        st, live_master = http(f"https://usher.ttvnw.net/api/v2/channel/hls/{channel}.m3u8?{q}")
        out["live_master_status"] = st
        if st == 200:
            lv = variants(live_master)
            out["live_variants"] = [f'{v["res"]}@{v["fps"]} {v["codecs"]}' for v in lv]
            if lv:
                st, live_text = http(lv[0]["url"])
                out["live_ads_listed"] = "stitched-ad" in live_text
                out["live_container"] = "fmp4" if "#EXT-X-MAP" in live_text else "ts"
    if not node or node.get("status") != "RECORDING":
        return out
    vod_tok, st, ans = token({"isLive": False, "login": "", "isVod": True, "vodID": node["id"], "playerType": "site", "platform": "web"})
    out["vod_token"] = bool(vod_tok)
    if not vod_tok:
        out["vod_token_answer"] = json.dumps(ans)[:200]
        return out
    q = urllib.parse.urlencode({"allow_source": "true", "allow_audio_only": "true", "p": random.randint(0, 9999999), "platform": "web",
                                "player_backend": "mediaplayer", "playlist_include_framerate": "true", "supported_codecs": "av1,h265,h264",
                                "sig": vod_tok[1], "token": vod_tok[0]})
    st, master = http(f"https://usher.ttvnw.net/vod/{node['id']}.m3u8?{q}")
    out["vod_master_status"] = st
    if st != 200:
        out["vod_master_body"] = master[:160]
        return out
    vv = variants(master)
    out["vod_variants"] = [f'{v["res"]}@{v["fps"]} {v["codecs"]}' for v in vv]
    if not vv:
        return out
    t0 = time.time()
    st, text = http(vv[0]["url"])
    out["vod_media_status"] = st
    out["vod_media_host"] = urllib.parse.urlparse(vv[0]["url"]).netloc
    if st != 200:
        return out
    segs = segments(text)
    out["vod_bytes"] = len(text)
    out["vod_fetch_ms"] = round((time.time() - t0) * 1000)
    out["vod_segments"] = len(segs)
    out["vod_container"] = "fmp4" if "#EXT-X-MAP" in text else "ts"
    out["vod_type"] = head_value(text, "#EXT-X-PLAYLIST-TYPE")
    out["vod_endlist"] = "#EXT-X-ENDLIST" in text
    out["vod_ads_listed"] = "stitched-ad" in text
    out["vod_last"] = [{"dur": s["dur"], "title": s["title"], "uri": s["uri"][:40]} for s in segs[-3:]]
    out["vod_total_secs"] = round(sum(s["dur"] for s in segs), 1)
    out["vod_twitch_total"] = head_value(text, "#EXT-X-TWITCH-TOTAL-SECS")
    out["vod_unmuted_note"] = sum(1 for s in segs if "muted" in s["uri"] or "unmuted" in s["uri"])
    if live_text:
        ls = segments(live_text)
        elapsed = float(head_value(live_text, "#EXT-X-TWITCH-ELAPSED-SECS") or 0)
        live_edge = elapsed + sum(s["dur"] for s in ls)
        out["live_edge_elapsed"] = round(live_edge, 1)
        out["archive_behind_live_s"] = round(live_edge - out["vod_total_secs"], 1)
        out["live_segments"] = len(ls)
        out["live_seq"] = head_value(live_text, "#EXT-X-MEDIA-SEQUENCE")
    # How fast does the archive grow? Read it again a little later.
    time.sleep(6)
    st, text2 = http(vv[0]["url"])
    if st == 200:
        out["vod_grew_by_s_in_6s"] = round(sum(s["dur"] for s in segments(text2)) - out["vod_total_secs"], 1)
    return out


if __name__ == "__main__":
    for ch in sys.argv[1:]:
        print(json.dumps(probe(ch.lower()), indent=1))
