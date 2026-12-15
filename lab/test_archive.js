// Tests for this fork's patch layer. Run: node lab/test_archive.js
// They load the functions from lab/src/archive.js and the built script, never a copy.
'use strict';
const fs = require('fs');
const path = require('path');
const assert = require('assert');

const src = fs.readFileSync(path.join(__dirname, 'src', 'archive.js'), 'utf8');
const built = fs.readFileSync(path.join(__dirname, 'build', 'ours.user.js'), 'utf8');
const ubo = fs.readFileSync(path.join(__dirname, 'build', 'ours-ublock-origin.js'), 'utf8');

let passed = 0, failed = 0;
function check(name, body) {
    try {
        const r = body();
        if (r && typeof r.then === 'function') { throw new Error('test body is async: use checkAsync'); }
        passed++;
    } catch (e) { failed++; console.log('FAIL ' + name + ': ' + e.message); }
}
const pending = [];
function checkAsync(name, body) {
    pending.push(body().then(() => { passed++; }, (e) => { failed++; console.log('FAIL ' + name + ': ' + e.message); }));
}

function load(scope) {
    // The archive functions with the blob globals they use supplied by the test.
    const names = Object.keys(scope);
    return new Function(...names, src + '\nreturn { archiveWindow, archiveLookup, getArchivePlaylist, archiveResolutionFor, archiveEnter, archiveLeave };')(...names.map((n) => scope[n]));
}

function tsPlaylist(n, opts) {
    const o = opts || {};
    const lines = ['#EXTM3U', '#EXT-X-VERSION:3', '#EXT-X-TARGETDURATION:10', '#EXT-X-PLAYLIST-TYPE:EVENT', '#EXT-X-MEDIA-SEQUENCE:0', '#EXT-X-TWITCH-ELAPSED-SECS:0.000', '#EXT-X-TWITCH-TOTAL-SECS:' + (n * 10).toFixed(3)];
    if (o.map) { lines.push('#EXT-X-MAP:URI="init-0.mp4"'); }
    for (let i = 0; i < n; i++) { lines.push('#EXTINF:10.000,', i + (o.map ? '.mp4' : '.ts')); }
    if (o.endlist) { lines.push('#EXT-X-ENDLIST'); }
    return lines.join('\n') + '\n';
}
const URL_BASE = 'https://d1.cloudfront.net/abc_chan_123/chunked/index-dvr.m3u8';
const { archiveWindow } = load({});

check('first use: two newest segments, numbered from next', () => {
    const w = archiveWindow(tsPlaylist(5), URL_BASE, null, 100, null, 2);
    assert.strictEqual(w.base, 97);
    assert.strictEqual(w.newest, 101);
    assert.ok(w.text.includes('#EXT-X-MEDIA-SEQUENCE:100\n'));
    assert.deepStrictEqual(w.text.split('\n').filter((l) => l && !l.startsWith('#')), ['https://d1.cloudfront.net/abc_chan_123/chunked/3.ts', 'https://d1.cloudfront.net/abc_chan_123/chunked/4.ts']);
    assert.strictEqual(w.totalSecs, 50);
});
check('reads as a live playlist: no type, no endlist, no total', () => {
    const w = archiveWindow(tsPlaylist(5, { endlist: true }), URL_BASE, null, 100, null, 2);
    assert.ok(!w.text.includes('PLAYLIST-TYPE') && !w.text.includes('ENDLIST') && !w.text.includes('TOTAL-SECS'));
    assert.ok(w.text.includes('#EXT-X-TWITCH-ELAPSED-SECS:30.000'));
    assert.ok(w.text.startsWith('#EXTM3U\n'));
});
check('numbering is kept as the recording grows by one', () => {
    const w = archiveWindow(tsPlaylist(6), URL_BASE, 97, 999, 101, 2);
    assert.strictEqual(w.base, 97);
    assert.ok(w.text.includes('#EXT-X-MEDIA-SEQUENCE:101\n'));
    assert.strictEqual(w.newest, 102);
});
check('a recording that grew by three since the last read loses no segment', () => {
    const w = archiveWindow(tsPlaylist(8), URL_BASE, 97, 999, 101, 2);
    assert.ok(w.text.includes('#EXT-X-MEDIA-SEQUENCE:102\n'));
    assert.strictEqual(w.text.split('\n').filter((l) => l && !l.startsWith('#')).length, 3);
    assert.ok(w.text.includes('/5.ts') && w.text.includes('/7.ts'));
});
check('an unchanged recording gives the same window again', () => {
    const a = archiveWindow(tsPlaylist(5), URL_BASE, 97, 999, 101, 2);
    const b = archiveWindow(tsPlaylist(5), URL_BASE, 97, 999, 101, 2);
    assert.strictEqual(a.text, b.text);
    assert.ok(a.text.includes('#EXT-X-MEDIA-SEQUENCE:100\n'));
});
check('fMP4: the init segment comes first, absolute', () => {
    const w = archiveWindow(tsPlaylist(5, { map: true }), URL_BASE, null, 10, null, 2);
    const lines = w.text.split('\n');
    const mapAt = lines.indexOf('#EXT-X-MAP:URI="https://d1.cloudfront.net/abc_chan_123/chunked/init-0.mp4"');
    assert.ok(mapAt > 0 && mapAt < lines.findIndex((l) => l.startsWith('#EXTINF')));
});
check('a playlist with one segment, and an empty one', () => {
    const w = archiveWindow(tsPlaylist(1), URL_BASE, null, 7, null, 2);
    assert.ok(w.text.includes('#EXT-X-MEDIA-SEQUENCE:7\n') && w.newest === 7);
    assert.strictEqual(archiveWindow(tsPlaylist(0), URL_BASE, null, 7, null, 2), null);
});
check('CRLF playlists', () => {
    const w = archiveWindow(tsPlaylist(4).replace(/\n/g, '\r\n'), URL_BASE, null, 50, null, 2);
    assert.ok(!w.text.includes('\r') && w.text.includes('/3.ts'));
});

// getArchivePlaylist end to end, with the network and GQL stubbed.
function scenario(opts) {
    const o = Object.assign({ status: 'RECORDING', masterStatus: 200, mediaStatus: 200, segments: 30 }, opts);
    const log = [];
    const calls = { gql: 0, master: 0, media: 0 };
    const state = { segments: o.segments };
    const response = (status, body) => ({ status, text: async () => body, json: async () => JSON.parse(body) });
    const master = '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=6000000,RESOLUTION=1920x1080,CODECS="avc1.64002A,mp4a.40.2",VIDEO="chunked",FRAME-RATE=60.000\nhttps://d1.cloudfront.net/x/chunked/index-dvr.m3u8\n'
        + '#EXT-X-STREAM-INF:BANDWIDTH=3000000,RESOLUTION=1280x720,CODECS="avc1.4D401F,mp4a.40.2",VIDEO="720p60",FRAME-RATE=60.000\nhttps://d1.cloudfront.net/x/720p60/index-dvr.m3u8\n'
        + '#EXT-X-STREAM-INF:BANDWIDTH=160000,CODECS="mp4a.40.2",VIDEO="audio_only"\nhttps://d1.cloudfront.net/x/audio_only/index-dvr.m3u8\n';
    const scope = {
        console: { log: (m) => log.push(m) },
        gqlRequest: async (body, signedOut) => {
            calls.gql++;
            assert.strictEqual(signedOut, true, 'archive requests go signed out');
            if (body.query) { return response(200, JSON.stringify({ data: { user: { videos: { edges: o.status ? [{ node: { id: '555', status: o.status } }] : [] } } } })); }
            assert.strictEqual(body.variables.isVod, true);
            return response(200, JSON.stringify({ data: { videoPlaybackAccessToken: { value: '{"t":1}', signature: 'sig' } } }));
        },
        videoCodecFamily: (c) => (/avc1/.test(c || '') ? 'avc' : /hev1|hvc1/.test(c || '') ? 'hevc' : /av01/.test(c || '') ? 'av1' : 'unknown'),
        parseAttributes: (line) => Object.fromEntries([...line.slice(line.indexOf(':') + 1).matchAll(/([A-Z0-9-]+)=("[^"]*"|[^,]*)/g)].map((m) => [m[1], m[2].replace(/^"|"$/g, '')])),
    };
    const fns = load(scope);
    const realFetch = async (url) => {
        if (url.includes('usher.ttvnw.net/vod/')) { calls.master++; calls.masterUrl = url; return response(o.masterStatus, master); }
        calls.media++; calls.mediaUrl = url;
        return response(o.mediaStatus, tsPlaylist(state.segments));
    };
    const streamInfo = { ChannelName: 'chan', UsherParams: '?supported_codecs=h265%2Ch264&sig=x', Archive: null };
    const main = '#EXTM3U\n#EXT-X-MEDIA-SEQUENCE:2000\n#EXT-X-TWITCH-ELAPSED-SECS:280.000\n' + '#EXTINF:2.000,live\nhttps://v/seg.ts\n'.repeat(14);
    const res1080 = { Resolution: '1920x1080', FrameRate: 60, Codecs: 'avc1.64002A,mp4a.40.2' };
    return { fns, realFetch, streamInfo, main, res1080, log, calls, state };
}

checkAsync('a recording in progress serves the break', async () => {
    const s = scenario();
    const text = await s.fns.getArchivePlaylist(s.streamInfo, s.main, s.res1080, s.realFetch);
    assert.ok(text && text.includes('/chunked/28.ts') && text.includes('/chunked/29.ts'), 'two newest segments of the playing variant');
    assert.ok(text.includes('#EXT-X-MEDIA-SEQUENCE:2016\n'), 'numbered after main\'s last segment and its two prefetch hints');
    assert.ok(s.calls.masterUrl.includes('supported_codecs=h265%2Ch264') && s.calls.masterUrl.includes('sig=sig'));
    assert.strictEqual(s.calls.gql, 2);
    // A second poll within 3s reads nothing new and gives the same window.
    const again = await s.fns.getArchivePlaylist(s.streamInfo, s.main, s.res1080, s.realFetch);
    assert.strictEqual(again, text);
    assert.strictEqual(s.calls.media, 1);
});
checkAsync('the variant follows the quality the player switches to, with its own playlist', async () => {
    const s = scenario();
    await s.fns.getArchivePlaylist(s.streamInfo, s.main, s.res1080, s.realFetch);
    const text = await s.fns.getArchivePlaylist(s.streamInfo, s.main, { Resolution: '1280x720', FrameRate: 60, Codecs: 'avc1.4D401F,mp4a.40.2' }, s.realFetch);
    assert.ok(text && text.includes('/720p60/29.ts'));
    assert.ok(text.includes('#EXT-X-MEDIA-SEQUENCE:2016\n'), 'same numbering across variants');
    const back = await s.fns.getArchivePlaylist(s.streamInfo, s.main, s.res1080, s.realFetch);
    assert.ok(back && back.includes('/chunked/29.ts'));
});
checkAsync('no recording, a finished one, a refused master: null, and no retry storm', async () => {
    for (const o of [{ status: null }, { status: 'RECORDED' }, { masterStatus: 403 }]) {
        const s = scenario(o);
        assert.strictEqual(await s.fns.getArchivePlaylist(s.streamInfo, s.main, s.res1080, s.realFetch), null);
        const gql = s.calls.gql;
        assert.strictEqual(await s.fns.getArchivePlaylist(s.streamInfo, s.main, s.res1080, s.realFetch), null);
        assert.strictEqual(s.calls.gql, gql, 'not asked again within a minute');
        assert.strictEqual(s.calls.media, 0);
    }
});
checkAsync('a playing HEVC variant with an AVC-only recording: null', async () => {
    const s = scenario();
    assert.strictEqual(await s.fns.getArchivePlaylist(s.streamInfo, s.main, { Resolution: '2560x1440', FrameRate: 60, Codecs: 'hev1.1.6.L150,mp4a.40.2' }, s.realFetch), null);
});
checkAsync('a recording that ends before the live window begins is not used', async () => {
    const s = scenario({ segments: 10 });// 100s of recording, main's window starts at 280s
    assert.strictEqual(await s.fns.getArchivePlaylist(s.streamInfo, s.main, s.res1080, s.realFetch), null);
    assert.ok(s.log.some((l) => l.includes('before the live playlist begins')));
});
checkAsync('a playlist that answers 404 drops the recording', async () => {
    const s = scenario({ mediaStatus: 404 });
    assert.strictEqual(await s.fns.getArchivePlaylist(s.streamInfo, s.main, s.res1080, s.realFetch), null);
    assert.strictEqual(s.streamInfo.Archive.state, 'none');
});

// Quality kept on the recording, and the moves onto and off it.
const family = (c) => (/avc1/.test(c || '') ? 'avc' : /hev1|hvc1/.test(c || '') ? 'hevc' : 'unknown');
const R = (res, codecs) => ({ Resolution: res, FrameRate: 60, Codecs: codecs || 'avc1.4D401F,mp4a.40.2' });
function qualityScope(quality) {
    const posted = [];
    const log = [];
    const fns = load({ console: { log: (m) => log.push(m) }, videoCodecFamily: family, ArchiveQuality: quality, ArchiveRestart: 'both', postMessage: (m) => posted.push(m) });
    return { fns, posted, log };
}
check('sticky quality: the pre-break quality, kept for the whole stay', () => {
    const { fns } = qualityScope('sticky');
    const si = { ArchiveResolution: null, ArchiveLastResolution: R('1280x720'), ArchiveCleanPolls: 40, ResolutionList: [R('1920x1080'), R('1280x720'), R('640x360')] };
    assert.strictEqual(fns.archiveResolutionFor(si, R('640x360')).Resolution, '1280x720');
    si.ArchiveLastResolution = R('640x360');// the player restarts on its lowest rung: must not follow it
    assert.strictEqual(fns.archiveResolutionFor(si, R('640x360')).Resolution, '1280x720');
});
check('sticky quality at page open: the top variant of the playing codec', () => {
    const { fns } = qualityScope('sticky');
    const si = { ArchiveResolution: null, ArchiveLastResolution: R('640x360'), ArchiveCleanPolls: 2, ResolutionList: [R('2560x1440', 'hev1.1.6.L150,mp4a.40.2'), R('1920x1080'), R('640x360')] };
    assert.strictEqual(fns.archiveResolutionFor(si, R('640x360')).Resolution, '1920x1080');
});
check('follow quality gives the rung asked for', () => {
    const { fns } = qualityScope('follow');
    const si = { ArchiveResolution: null, ArchiveLastResolution: R('1920x1080'), ArchiveCleanPolls: 40, ResolutionList: [R('1920x1080'), R('640x360')] };
    assert.strictEqual(fns.archiveResolutionFor(si, R('640x360')).Resolution, '640x360');
    assert.strictEqual(si.ArchiveResolution, null);
});
check('entering restarts a player that has been fed, and only once', () => {
    const a = qualityScope('sticky');
    const si = { ArchiveServing: false, PollsServed: 12, IsMidroll: true, AdBreakStartedAt: Date.now() - 1500, ArchiveResolution: R('1280x720') };
    a.fns.archiveEnter(si, 'test');
    a.fns.archiveEnter(si, 'test');
    assert.strictEqual(si.ArchiveServing, true);
    assert.deepStrictEqual(a.posted, [{ key: 'PauseResumePlayer' }]);
    assert.ok(a.log.length === 1 && a.log[0].includes('restarting the player onto it') && a.log[0].includes('quality 1280x720'));
    const b = qualityScope('sticky');
    b.fns.archiveEnter({ ArchiveServing: false, PollsServed: 0 }, 'test');// a break at page open: the player starts on it
    assert.deepStrictEqual(b.posted, []);
});
check('leaving clears the stay and restarts only when asked', () => {
    const a = qualityScope('sticky');
    assert.strictEqual(a.fns.archiveLeave({ ArchiveServing: false }, 'x', true), false);
    assert.deepStrictEqual(a.posted, []);
    const si = { ArchiveServing: true, ArchiveStartedAt: Date.now() - 5000, ArchiveResolution: R('1280x720'), Archive: { base: 97, newest: 101 } };
    assert.strictEqual(a.fns.archiveLeave(si, 'break over', true), true);
    assert.ok(si.ArchiveServing === false && si.ArchiveResolution === null && si.Archive.base === null && si.Archive.newest === null);
    assert.deepStrictEqual(a.posted, [{ key: 'PauseResumePlayer' }]);
    const b = qualityScope('sticky');
    b.fns.archiveLeave({ ArchiveServing: true, ArchiveStartedAt: Date.now() }, 'lost', false);
    assert.deepStrictEqual(b.posted, []);
});

// The built script.
check('live sources come first, and the search leaves the playlist path while on the recording', () => {
    assert.ok(built.includes("scope.ArchiveFallback = 'last';"), 'default order');
    assert.ok(built.includes('const archiveShadow = arguments[3] === true;'));
    assert.ok(built.includes('processM3U8(url, archiveMainText, realFetch, true)'), 'background search');
    const before = built.indexOf("if (archiveUsable && ArchiveFallback === 'last' && streamInfo.IsShowingAd) {");
    const strip = built.indexOf('const stripEnhanced = isEnhanced && streamInfo.ModifiedM3U8;');
    assert.ok(before > 0 && before < strip, 'the recording is chosen before ad segments are blanked');
    assert.ok(built.includes("playerTypesToTry.unshift('site-android@login', 'site-ios@login');"));
    assert.ok(built.includes('return gqlRequest(body, BackupTokensSignedOut === true && !parsed.signedIn);'));
});
check('every archive function is serialized into the worker blob', () => {
    for (const name of ['archiveWindow', 'archiveLookup', 'getArchivePlaylist', 'archiveResolutionFor', 'archiveEnter', 'archiveLeave']) {
        assert.ok(built.includes('${' + name + '.toString()}'), name + ' missing from the blob list');
        assert.ok(built.includes('    function ' + name + '(') || built.includes('    async function ' + name + '('), name + ' not defined');
    }
    assert.ok(built.includes('ArchiveFallback = ${JSON.stringify(ArchiveFallback)};'));
});
check('archive code touches neither window nor document (it runs in the worker)', () => {
    assert.ok(!/\b(window|document|localStorage)\b/.test(src.replace(/\/\/.*$/gm, '')));
});
check('the uBlock build keeps to uBlock\'s resource rules', () => {
    const lines = ubo.split('\n');
    assert.strictEqual(lines[0], 'twitch-videoad.js text/javascript');
    assert.ok(!lines.slice(0, -1).some((l) => !l.trim()), 'no blank line');
    assert.ok(!lines.some((l) => l.startsWith('#') || l.startsWith('// ')), 'no dropped line');
    assert.ok(ubo.includes('function getArchivePlaylist('));
});

Promise.all(pending).then(() => {
    console.log(passed + ' passed, ' + failed + ' failed');
    process.exit(failed ? 1 : 0);
});
