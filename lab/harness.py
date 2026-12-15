"""Ad-break probe: what does a viewer see when a Twitch stream is opened?

Usage:
  python lab/harness.py <work-dir> --variant=NAME[,NAME...] [--channels=a,b,c | --auto=N]
                        [--seconds=75] [--rounds=1] [--ls=key=value,...] [--shots=5]
                        [--simulate=DEPTH@SECONDS,...]      e.g. 99@25,1@45,0@65

Starts a separate, muted, headless Firefox on a throwaway profile (the owner's
own Firefox and profile are not touched), optionally with the script under test
injected by a tiny temporary addon, opens each channel logged out and samples
the player twice a second. Every trial writes samples, console lines, the
Twitch requests it saw and screenshots to <work-dir>/<run>/<trial>/, and one
summary line to <work-dir>/<run>/summary.jsonl.

Variants:
  none            bare Firefox: what Twitch shows without any blocker (ads)
  <path>.js       that script, injected in the page world at document_start
  stable          vaft/vaft.user.js of this checkout
  testing         vaft/vaft_testing.user.js of this checkout
  ours            lab/build/ours.user.js

Variants are interleaved per channel (A B A B ...), because one channel at one
moment is the only fair comparison: ad load differs by channel and by minute.
"""

import base64
import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DEFAULT_FIREFOX = r"C:\Program Files\Mozilla Firefox\firefox.exe"
FIREFOX = os.environ.get("FIREFOX", DEFAULT_FIREFOX)
MARIONETTE_PORT = int(os.environ.get("LAB_PORT", "28791"))   # a second run at the same time needs its own port and work dir
ADDON_ID = "twitch-lab-7c1e55@local"

NAMED = {
    "stable": os.path.join(REPO, "vaft", "vaft.user.js"),
    "testing": os.path.join(REPO, "vaft", "vaft_testing.user.js"),
    "ours": os.path.join(HERE, "build", "ours.user.js"),
}


class Marionette:
    def __init__(self, port, timeout=90):
        deadline = time.time() + timeout
        while True:
            try:
                self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
                break
            except OSError:
                if time.time() > deadline:
                    raise
                time.sleep(0.5)
        self.sock.settimeout(180)
        self.buf = b""
        self.n = 0
        self._read()

    def _read(self):
        while b":" not in self.buf:
            self.buf += self.sock.recv(65536)
        head, _, rest = self.buf.partition(b":")
        size = int(head)
        while len(rest) < size:
            rest += self.sock.recv(65536)
        self.buf = rest[size:]
        return json.loads(rest[:size])

    def cmd(self, name, **params):
        self.n += 1
        payload = json.dumps([0, self.n, name, params]).encode()
        self.sock.sendall(str(len(payload)).encode() + b":" + payload)
        while True:
            msg = self._read()
            if msg[0] == 1 and msg[1] == self.n:
                if msg[2]:
                    raise RuntimeError(f"{name}: {msg[2].get('error')}: {msg[2].get('message')}")
                return msg[3]

    def script(self, body, *args):
        return self.cmd("WebDriver:ExecuteScript", script=body, args=list(args), sandbox="default")["value"]

    def chrome(self, body, *args):
        self.cmd("Marionette:SetContext", value="chrome")
        try:
            return self.script(body, *args)
        finally:
            self.cmd("Marionette:SetContext", value="content")


def pending_firefox_update():
    """Firefox installs a waiting update whenever any copy of it starts, whatever
    the profile; the test browser is the owner's own installation."""
    root = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
    for status in glob.glob(os.path.join(root, "Mozilla-*", "updates", "*", "updates", "0", "update.status")):
        try:
            with open(status, encoding="utf-8", errors="replace") as f:
                state = f.read().strip().split(":")[0]
        except OSError:
            continue
        if state.startswith(("pending", "applied")):
            return f"{state} ({status})"
    return None


# Chrome-context recorder: console API lines (page and workers) and Twitch requests.
INSTALL_RECORDER = r"""
const store = Services.__twLab || (Services.__twLab = { console: [], net: [], installed: false });
if (!store.installed) {
  store.installed = true;
  const fmt = (a) => { try { return typeof a === 'string' ? a : JSON.stringify(a); } catch (e) { return String(a); } };
  const api = Cc["@mozilla.org/consoleAPI-storage;1"].getService(Ci.nsIConsoleAPIStorage);
  const onLog = (ev) => {
    try {
      const e = ev.wrappedJSObject || ev;
      const text = (e.arguments || []).map(fmt).join(' ');
      if (store.console.length < 20000) store.console.push([Date.now(), e.level, String(e.innerID || '').slice(0, 12), text.slice(0, 1500)]);
    } catch (err) {}
  };
  try { api.addLogEventListener(onLog, Cc["@mozilla.org/systemprincipal;1"].createInstance(Ci.nsIPrincipal)); }
  catch (e) { Services.obs.addObserver({ observe: (s) => onLog(s) }, "console-api-log-event"); }
  const obs = {
    observe(subject, topic) {
      try {
        const ch = subject.QueryInterface(Ci.nsIHttpChannel);
        const u = ch.URI.spec;
        if (!/twitch\.tv|ttvnw\.net|twitchcdn|amazon-adsystem|live-video\.net|doubleclick|imasdk/.test(u)) return;
        let status = 0, len = -1;
        try { status = ch.responseStatus; } catch (e) {}
        try { len = ch.contentLength; } catch (e) {}
        if (store.net.length < 40000) store.net.push([Date.now(), ch.requestMethod, status, len, u.slice(0, 600)]);
      } catch (err) {}
    }
  };
  Services.obs.addObserver(obs, "http-on-examine-response");
  store.obs = obs;
}
return true;
"""

DRAIN_RECORDER = r"""
const store = Services.__twLab;
const out = { console: store.console, net: store.net };
store.console = []; store.net = [];
return out;
"""

SAMPLE = r"""
const vids = [...document.querySelectorAll('video')];
const seen = (e) => { const r = e.getBoundingClientRect(); const c = getComputedStyle(e); return r.width > 2 && r.height > 2 && c.display !== 'none' && c.visibility !== 'hidden' && c.opacity !== '0'; };
const txt = (sel, n) => [...document.querySelectorAll(sel)].filter(seen).map(e => (e.innerText || e.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 100)).filter(Boolean).slice(0, n || 3);
const out = {
  videos: vids.length,
  adLabel: txt('[data-a-target="video-ad-label"], [data-a-target="video-ad-countdown"], [data-test-selector="ad-banner-default-text"], [data-a-target="ax-overlay"]'),
  blockNote: txt('.adblock-overlay, [class*="adblock-overlay"], [class*="twitch-adblock"]'),
  overlays: txt('[data-a-target="player-overlay-content-gate"], [data-a-target*="content-classification-gate"], [data-a-target="player-overlay-mature-accept"], [data-a-target="player-overlay-play-button"], .content-overlay-gate', 2),
  adTargets: [...new Set([...document.querySelectorAll('[data-a-target]')].filter(e => /(^|-)ads?(-|$)/.test(e.getAttribute('data-a-target')) && seen(e)).map(e => e.getAttribute('data-a-target')))].slice(0, 6),
  title: document.title.slice(0, 60),
};
if (vids.length) {
  const v = vids.sort((a, b) => (b.videoWidth * b.videoHeight) - (a.videoWidth * a.videoHeight) || (b.currentTime - a.currentTime))[0];
  const q = v.getVideoPlaybackQuality ? v.getVideoPlaybackQuality() : {};
  Object.assign(out, {
    t: v.currentTime, rs: v.readyState, paused: v.paused, muted: v.muted, vol: v.volume, h: v.videoHeight, w: v.videoWidth,
    buf: v.buffered.length ? v.buffered.end(v.buffered.length - 1) : 0,
    frames: q.totalVideoFrames || 0, dropped: q.droppedVideoFrames || 0, src: (v.currentSrc || '').slice(0, 60),
    shown: v.getBoundingClientRect().width > 50 && getComputedStyle(v).visibility !== 'hidden' && getComputedStyle(v).display !== 'none',
    all: vids.map(x => [x.videoHeight, Math.round(x.currentTime * 10) / 10, x.paused, x.muted, Math.round(x.getBoundingClientRect().width)]),
  });
}
return out;
"""

LIVE_CHANNELS = r"""
return [...document.querySelectorAll('a[data-a-target="preview-card-image-link"]')].map(a => a.getAttribute('href')).filter(Boolean).slice(0, 30);
"""


class Browser:
    def __init__(self, work, script_path=None):
        waiting = pending_firefox_update()
        if waiting and FIREFOX == DEFAULT_FIREFOX and not os.environ.get("LAB_ALLOW_FIREFOX_UPDATE"):
            sys.exit("A Firefox update is waiting to be installed: starting the test browser would install it\n"
                     f"under the owner's open Firefox. Restart Firefox first, or point FIREFOX at another copy. [{waiting}]")
        self.profile = os.path.join(work, "profile")
        self.kill()
        shutil.rmtree(self.profile, ignore_errors=True)
        os.makedirs(self.profile)
        prefs = {
            "marionette.port": MARIONETTE_PORT,
            "media.volume_scale": "0.0",   # silent: the owner is at this machine while tests run
            "media.autoplay.default": 0,
            "media.autoplay.blocking_policy": 0,
            "browser.shell.checkDefaultBrowser": False,
            "browser.startup.page": 0,
            "browser.aboutwelcome.enabled": False,
            "datareporting.policy.dataSubmissionPolicyBypassNotification": True,
            "toolkit.telemetry.reportingpolicy.firstRun": False,
            "app.update.disabledForTesting": True,
            "extensions.update.enabled": False,
            "browser.safebrowsing.malware.enabled": False,
            "browser.safebrowsing.phishing.enabled": False,
            "browser.safebrowsing.downloads.enabled": False,
            "media.gmp-manager.updateEnabled": False,
            "network.captive-portal-service.enabled": False,
            "network.connectivity-service.enabled": False,
            "intl.accept_languages": "es-ES, es, en",
            "devtools.console.stdout.content": True,   # console API lines (page and workers) go to stdout
            "browser.dom.window.dump.enabled": True,
        }
        with open(os.path.join(self.profile, "user.js"), "w", encoding="utf-8") as f:
            for k, v in prefs.items():
                f.write(f"user_pref({json.dumps(k)}, {json.dumps(v)});\n")
        self.proc = subprocess.Popen([FIREFOX, "-headless", "-no-remote", "-wait-for-browser", "-profile", self.profile,
                                      "-width", "1600", "-height", "900",
                                      "-marionette", "-remote-allow-system-access", "about:blank"],
                                     env=dict(os.environ, MOZ_REMOTE_ALLOW_SYSTEM_ACCESS="1"),
                                     stdout=open(os.path.join(work, "firefox-stdout.log"), "wb"), stderr=subprocess.DEVNULL)
        self.stdout_path = os.path.join(work, "firefox-stdout.log")
        self.stdout_pos = 0
        try:
            self.m = Marionette(MARIONETTE_PORT)
            self.m.cmd("WebDriver:NewSession", capabilities={"alwaysMatch": {"pageLoadStrategy": "eager"}})
            self.m.cmd("WebDriver:SetTimeouts", script=30000, pageLoad=60000, implicit=0)
            self.m.chrome(INSTALL_RECORDER)
            if script_path:
                addon = os.path.join(work, "addon")
                shutil.rmtree(addon, ignore_errors=True)
                os.makedirs(addon)
                shutil.copyfile(script_path, os.path.join(addon, "inject.js"))
                manifest = {
                    "manifest_version": 2, "name": "Twitch lab injector", "version": "0.0.1",
                    "browser_specific_settings": {"gecko": {"id": ADDON_ID}},
                    "content_scripts": [{"matches": ["*://*.twitch.tv/*"], "js": ["inject.js"], "run_at": "document_start",
                                         "all_frames": True, "world": "MAIN"}],
                }
                with open(os.path.join(addon, "manifest.json"), "w", encoding="utf-8") as f:
                    json.dump(manifest, f)
                self.m.cmd("Addon:Install", path=addon, temporary=True)
                time.sleep(1.0)
        except BaseException:
            self.kill()
            raise

    def kill(self):
        """Stop this run's test browser, and only it: matched by its scratch
        profile path, never by process name (the owner's Firefox is running)."""
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"Get-CimInstance Win32_Process -Filter \"Name='firefox.exe'\" | Where-Object {{ $_.CommandLine -like '*{self.profile}*' }} | ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force }}"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def read_stdout(self):
        """New console lines Firefox printed since the last call."""
        try:
            with open(self.stdout_path, "rb") as f:
                f.seek(self.stdout_pos)
                data = f.read()
        except OSError:
            return []
        cut = data.rfind(b"\n") + 1
        self.stdout_pos += cut
        return [l for l in data[:cut].decode("utf-8", "replace").splitlines() if l.strip()]

    def close(self):
        try:
            self.m.cmd("Marionette:Quit", flags=["eForceQuit"])
        except Exception:
            pass
        try:
            self.proc.wait(timeout=20)
        except Exception:
            self.kill()

    def live_channels(self, n, lang_path="/directory/all"):
        self.m.cmd("WebDriver:Navigate", url="https://www.twitch.tv" + lang_path)
        links, deadline = [], time.time() + 40
        while time.time() < deadline and len(links) < n:
            time.sleep(1)
            try:
                links = self.m.script(LIVE_CHANNELS)
            except RuntimeError:
                links = []
        seen, out = set(), []
        for href in links:
            name = href.strip("/").split("/")[0].lower()
            if name and name not in seen:
                seen.add(name)
                out.append(name)
        return out[:n]

    def trial(self, channel, seconds, out_dir, ls=None, shots=5, simulate=None):
        """simulate: [(depth, at_s), ...] calls the script's own simulateAds(depth) at each
        time: a fake break on a real stream. Depth 1 and up: the main playlist counts as
        ad-laden and backup type number `depth` is the first one accepted. 90 and up (our
        build): every backup counts as ad-laden. 0 ends the break. It exercises the moves
        between sources, not Twitch's ads."""
        os.makedirs(out_dir, exist_ok=True)
        m = self.m
        if ls:
            # localStorage is per origin: set it on a light page of the same origin first.
            m.cmd("WebDriver:Navigate", url="https://www.twitch.tv/robots.txt")
            m.script("for (const [k, v] of Object.entries(arguments[0])) localStorage.setItem(k, v); return true;", ls)
        m.chrome(DRAIN_RECORDER)
        self.read_stdout()
        out_lines = []
        started = time.time()
        try:
            m.cmd("WebDriver:Navigate", url=f"https://www.twitch.tv/{channel}")
        except RuntimeError as e:
            print("  navigate:", e)
        samples, next_shot, shot_n = [], 3.0, 0
        sim_state, events = 0, []
        while time.time() - started < seconds:
            now = time.time() - started
            try:
                s = m.script(SAMPLE)
            except RuntimeError:
                s = None
            if s:
                s["wall"] = round(now, 2)
                samples.append(s)
            out_lines += [(now, l) for l in self.read_stdout()]
            if simulate and sim_state < len(simulate) and now >= simulate[sim_state][1]:
                depth = simulate[sim_state][0]
                try:
                    ok = m.script("const w = window.wrappedJSObject; if (typeof w.simulateAds !== 'function') return false; w.simulateAds(arguments[0]); return true;", depth)
                except RuntimeError as e:
                    ok = str(e)
                events.append({"wall": round(now, 2), "simulateAds": depth, "ok": ok})
                sim_state += 1
            if shots and now >= next_shot:
                next_shot += shots
                try:
                    png = m.cmd("WebDriver:TakeScreenshot", full=False)["value"]
                    with open(os.path.join(out_dir, f"shot-{int(now):03d}.png"), "wb") as f:
                        f.write(base64.b64decode(png))
                    shot_n += 1
                except RuntimeError:
                    pass
            time.sleep(max(0.0, 0.5 - ((time.time() - started) - now)))
        rec = m.chrome(DRAIN_RECORDER)
        rec["stdout"] = out_lines
        rec["events"] = events
        with open(os.path.join(out_dir, "page-console.log"), "w", encoding="utf-8") as f:
            for at, line in out_lines:
                f.write(f"{at:8.2f} {line[:2000]}\n")
        t0 = started * 1000
        with open(os.path.join(out_dir, "samples.jsonl"), "w", encoding="utf-8") as f:
            for s in samples:
                f.write(json.dumps(s) + "\n")
        with open(os.path.join(out_dir, "console.log"), "w", encoding="utf-8") as f:
            for ts, level, inner, text in rec["console"]:
                f.write(f"{(ts - t0) / 1000:8.2f} {level:5} {inner:12} {text}\n")
        with open(os.path.join(out_dir, "net.log"), "w", encoding="utf-8") as f:
            for ts, method, status, length, url in rec["net"]:
                f.write(f"{(ts - t0) / 1000:8.2f} {method:4} {status} {length:9} {url}\n")
        # Leave the page and forget the visit, so the next trial is a new viewer.
        try:
            m.cmd("WebDriver:Navigate", url="https://www.twitch.tv/robots.txt")
            m.script("localStorage.clear(); sessionStorage.clear(); return true;")
            m.cmd("WebDriver:DeleteAllCookies")
            m.cmd("WebDriver:Navigate", url="about:blank")
        except RuntimeError:
            pass
        return samples, rec


def analyse(samples, rec):
    """Viewer-facing numbers for one trial. 'good' = a visible, unpaused video
    whose clock moves, with no Twitch ad label on screen."""
    out = {"samples": len(samples)}
    if not samples:
        return out
    step = 0.5
    ad = [s for s in samples if s.get("adLabel") or s.get("adTargets")]
    out["ad_targets"] = sorted({t for s in samples for t in s.get("adTargets", [])})[:6]
    note = [s for s in samples if s.get("blockNote")]
    out["ad_label_s"] = round(len(ad) * step, 1)
    out["ad_first"] = ad[0]["wall"] if ad else None
    out["ad_last"] = ad[-1]["wall"] if ad else None
    out["block_note_s"] = round(len(note) * step, 1)
    out["block_note_text"] = sorted({t for s in note for t in s["blockNote"]})[:3]
    good, first_good, stalls, cur, heights = 0, None, [], None, {}
    for a, b in zip(samples, samples[1:]):
        moving = b.get("t") is not None and a.get("t") is not None and (b["t"] - a["t"] > 0.05 or b.get("src") != a.get("src")) and b.get("h", 0) > 0 and not b.get("paused")
        if moving and not b.get("adLabel") and not b.get("adTargets"):
            good += 1
            heights[b["h"]] = heights.get(b["h"], 0) + 1
            if first_good is None:
                first_good = b["wall"]
        if first_good is not None and not moving:
            if cur is None:
                cur = [a["wall"], b["wall"]]
            else:
                cur[1] = b["wall"]
        elif cur is not None:
            stalls.append(cur)
            cur = None
    if cur is not None:
        stalls.append(cur)
    stalls = [(round(s, 1), round(e - s, 1)) for s, e in stalls if e - s >= 1.0]
    # The picture alone, whatever Twitch's ad label says: with a blocker that label can stay
    # on screen over the live stream after a break, so it is an ad measure only without one.
    moving = [b["wall"] for a, b in zip(samples, samples[1:])
              if b.get("t") is not None and a.get("t") is not None and (b["t"] - a["t"] > 0.05) and b.get("h", 0) > 0 and not b.get("paused")]
    out["first_picture"] = moving[0] if moving else None
    out["picture_s"] = round(len(moving) * step, 1)
    out["no_picture_s"] = round(max(0.0, samples[-1]["wall"] - len(moving) * step), 1)
    out["first_good"] = first_good
    out["good_s"] = round(good * step, 1)
    out["stalls"] = stalls[:12]
    out["stalled_s"] = round(sum(d for _, d in stalls), 1)
    out["heights_s"] = {str(h): round(n * step, 1) for h, n in sorted(heights.items())}
    out["muted_s"] = round(sum(1 for s in samples if s.get("muted")) * step, 1)
    out["overlays"] = sorted({t for s in samples for t in s.get("overlays", [])})[:3]
    net = rec["net"]
    out["ad_requests"] = sum(1 for n in net if "amazon-adsystem" in n[4] or "doubleclick" in n[4] or "imasdk" in n[4] or "/ads/" in n[4])
    out["usher"] = sum(1 for n in net if "usher.ttvnw.net" in n[4])
    out["console_lines"] = len(rec.get("stdout", []))
    lines = rec.get("stdout", [])
    out["ad_debug_lines"] = sum(1 for _, l in lines if "AD DEBUG" in l)
    def first(needle):
        return next((round(at, 1) for at, l in lines if needle in l), None)
    def count(needle):
        return sum(1 for _, l in lines if needle in l)
    out["log"] = {
        "ad_detected": count("Ad detected"), "ad_detected_at": first("Ad detected"),
        "backup_found": count("backup found in"), "backup_found_at": first("backup found in"),
        "backup_has_ads": count("also has ads"), "all_ad_laden": count("All backup player types ad-laden"),
        "no_backup": count("No ad-free backup stream found"), "all_stripped": count("All segments stripped"),
        "finished": count("Finished blocking ads"), "finished_at": first("Finished blocking ads"),
        "reloads": count("Reloading") + count("reloading player"), "csai": count("never saw this ad"),
    }
    out["events"] = rec.get("events", [])
    ev = [e["wall"] for e in out["events"]]
    if len(ev) >= 2:
        # Viewer-facing cost of the fake break: time without a moving picture from its start to 25s past its end.
        lo, hi = ev[0], ev[-1] + 25
        win = [s for s in samples if lo <= s["wall"] <= hi]
        still = 0
        for a, b in zip(win, win[1:]):
            if not (b.get("t") is not None and a.get("t") is not None and b["t"] - a["t"] > 0.05 and b.get("h", 0) > 0 and not b.get("paused")):
                still += 1
        out["sim_still_s"] = round(still * step, 1)
        out["sim_heights"] = sorted({s.get("h", 0) for s in win})
        # Seconds at each picture height in that window, and how far the buffer ran ahead
        # of the playhead (a live-edge player keeps 1 to 4s; on the recording it is 10 to 20s).
        hs = {}
        for s in win:
            hs[s.get("h", 0)] = hs.get(s.get("h", 0), 0) + step
        out["sim_height_s"] = {str(h): round(n, 1) for h, n in sorted(hs.items())}
        ahead = [round(s["buf"] - s["t"], 1) for s in win if s.get("t") is not None]
        out["sim_buffer_ahead"] = {"at_end": ahead[-1] if ahead else None, "max": max(ahead) if ahead else None}
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = dict((a[2:].split("=", 1) + [""])[:2] for a in sys.argv[1:] if a.startswith("--"))
    if not args:
        sys.exit(__doc__)
    work = os.path.abspath(args[0])
    variants = opt.get("variant", "none").split(",")
    seconds = float(opt.get("seconds", 75))
    rounds = int(opt.get("rounds", 1))
    shots = float(opt.get("shots", 5))
    ls = dict(p.split("=", 1) for p in opt["ls"].split(",")) if opt.get("ls") else None
    simulate = [(int(p.split("@")[0]), float(p.split("@")[1])) for p in opt["simulate"].split(",")] if opt.get("simulate") else None
    run_dir = os.path.join(work, time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(run_dir, exist_ok=True)

    def script_for(v):
        if v == "none":
            return None
        p = NAMED.get(v, v)
        if not os.path.isfile(p):
            sys.exit(f"variant {v}: no such script {p}")
        return p

    scripts = {v: script_for(v) for v in variants}
    channels = [c for c in opt.get("channels", "").split(",") if c]
    if not channels:
        b = Browser(work)
        try:
            channels = b.live_channels(int(opt.get("auto", 3)), opt.get("dir", "/directory/all"))
        finally:
            b.close()
    print("channels:", ", ".join(channels))
    summary = open(os.path.join(run_dir, "summary.jsonl"), "a", encoding="utf-8")
    trial_n = 0
    for r in range(rounds):
        for channel in channels:
            for v in variants:
                name = os.path.splitext(os.path.basename(v))[0] if v not in NAMED and v != "none" else v
                trial_n += 1
                trial_dir = os.path.join(run_dir, f"{trial_n:02d}-r{r}-{channel}-{name}")
                # A new browser per trial: a new profile is the only way to be a new viewer for sure.
                b = Browser(work, scripts[v])
                try:
                    samples, rec = b.trial(channel, seconds, trial_dir, ls=ls, shots=shots, simulate=simulate if v != "none" else None)
                finally:
                    b.close()
                res = analyse(samples, rec)
                res.update(variant=name, channel=channel, round=r, at=time.strftime("%H:%M:%S"))
                summary.write(json.dumps(res) + "\n")
                summary.flush()
                print(json.dumps(res))
    print("results in", run_dir)


if __name__ == "__main__":
    main()
