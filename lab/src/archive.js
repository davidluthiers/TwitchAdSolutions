    // ---- Live-archive fallback (this fork) -------------------------------------------------
    // During a break the player is given the channel's live archive: the VOD Twitch records
    // while the broadcast runs. Its playlist lists no stitched ad, its segments carry the live
    // stream's timestamps, and it ends a few seconds behind the live edge. Technique first
    // shipped by Purple AdBlock (F-62, 2026-12-11); this is an independent implementation.
    // Every function here is serialized into the worker blob: they may use only blob globals.
    function archiveWindow(text, url, base, next, newest, size) {
        // The archive's newest `size` segments as a live-looking playlist. `base`: the number the
        // archive's segment 0 has for the player (null on first use: the window then starts at
        // `next`, the number after the player's last). `newest`: the newest number already given,
        // so a player one read behind misses no segment.
        const header = [];
        const segments = [];
        let pending = [];
        let map = null;
        let started = false;
        let elapsed = 0;
        let duration = 0;
        const lines = text.split('\n');
        for (let i = 0; i < lines.length; i++) {
            const line = lines[i].trim();
            if (!line || line === '#EXT-X-ENDLIST') { continue; }
            if (line.charCodeAt(0) !== 35) {
                segments.push({ lines: pending, uri: line, map: map, elapsed: elapsed, duration: duration });
                elapsed += duration;
                duration = 0;
                pending = [];
                started = true;
                continue;
            }
            if (line.startsWith('#EXT-X-MAP:')) { map = line; started = true; continue; }
            if (!started && line.startsWith('#EXT-X-TWITCH-ELAPSED-SECS:')) { elapsed = Number(line.slice(27)) || 0; }
            if (line.startsWith('#EXTINF:')) { duration = parseFloat(line.slice(8)) || 0; started = true; }
            else if (line.startsWith('#EXT-X-PROGRAM-DATE-TIME:') || line.startsWith('#EXT-X-DISCONTINUITY') || line.startsWith('#EXT-X-BYTERANGE:') || line.startsWith('#EXT-X-DATERANGE:') || line.startsWith('#EXT-X-KEY:') || line.startsWith('#EXT-X-GAP') || line.startsWith('#EXT-X-BITRATE:')) { started = true; }
            (started ? pending : header).push(line);
        }
        if (!segments.length) { return null; }
        const absolute = (uri) => { try { return new URL(uri, url).href; } catch (e) { return uri; } };
        const last = segments.length - 1;
        let first = Math.max(0, segments.length - (size || 2));
        if (base != null && newest != null) { first = Math.max(0, Math.min(first, newest + 1 - base)); }
        const numbering = base != null ? base : next - first;
        const out = [];
        let sequenceWritten = false;
        for (let i = 0; i < header.length; i++) {
            const line = header[i];
            if (line.startsWith('#EXT-X-PLAYLIST-TYPE:') || line.startsWith('#EXT-X-TWITCH-TOTAL-SECS:')) { continue; }
            if (line.startsWith('#EXT-X-MEDIA-SEQUENCE:')) {
                out.push('#EXT-X-MEDIA-SEQUENCE:' + (numbering + first));
                sequenceWritten = true;
            } else if (line.startsWith('#EXT-X-TWITCH-ELAPSED-SECS:')) {
                out.push('#EXT-X-TWITCH-ELAPSED-SECS:' + segments[first].elapsed.toFixed(3));
            } else {
                out.push(line);
            }
        }
        if (!sequenceWritten) { out.splice(Math.min(1, out.length), 0, '#EXT-X-MEDIA-SEQUENCE:' + (numbering + first)); }
        let given = null;
        for (let i = first; i < segments.length; i++) {
            const segment = segments[i];
            if (segment.map && segment.map !== given) {
                out.push(segment.map.replace(/URI="([^"]*)"/, (m, uri) => 'URI="' + absolute(uri) + '"'));
                given = segment.map;
            }
            for (let j = 0; j < segment.lines.length; j++) { out.push(segment.lines[j]); }
            out.push(absolute(segment.uri));
        }
        const lastSegment = segments[last];
        return { text: out.join('\n') + '\n', base: numbering, newest: numbering + last, count: segments.length, totalSecs: lastSegment.elapsed + lastSegment.duration };
    }
    function archiveLookup(streamInfo, realFetch) {
        // The channel's archive while Twitch records it: its id (GQL), a VOD token and the usher
        // VOD master. Asked signed out. Asked again 10 minutes after one was found and 60s after
        // none was; a call while one is in flight gets that one's promise.
        const a = streamInfo.Archive || (streamInfo.Archive = { state: 'unknown', checkedAt: 0, lookup: null, id: null, master: null, masterUrl: '', media: {}, base: null, newest: null, totalSecs: 0, grewAt: 0, failedAt: 0 });
        if (a.lookup) { return a.lookup; }
        const now = Date.now();
        if (a.checkedAt && now - a.checkedAt < (a.state === 'ready' ? 600000 : 60000)) { return Promise.resolve(); }
        a.checkedAt = now;
        const within = (promise, ms, label) => new Promise((resolve, reject) => {
            const timer = setTimeout(() => reject(new Error(label + ' timed out after ' + (ms / 1000) + 's')), ms);
            promise.then((v) => { clearTimeout(timer); resolve(v); }, (e) => { clearTimeout(timer); reject(e); });
        });
        a.lookup = (async () => {
            const startedAt = Date.now();
            try {
                const query = 'query { user(login: ' + JSON.stringify(streamInfo.ChannelName) + ') { videos(first: 1, type: ARCHIVE, sort: TIME) { edges { node { id status } } } } }';
                const idAnswer = await (await within(gqlRequest({ query: query }, true), 6000, 'archive lookup')).json();
                const node = idAnswer && idAnswer.data && idAnswer.data.user && idAnswer.data.user.videos && idAnswer.data.user.videos.edges && idAnswer.data.user.videos.edges[0] && idAnswer.data.user.videos.edges[0].node;
                if (!node || node.status !== 'RECORDING' || !node.id) {
                    a.state = 'none';
                    console.log('[AD DEBUG] Archive: ' + streamInfo.ChannelName + ' has no recording in progress (' + (node ? 'newest is ' + node.status : 'none listed') + ') — breaks will use the backup search');
                    return;
                }
                const tokenBody = {
                    operationName: 'PlaybackAccessToken',
                    variables: { isLive: false, login: '', isVod: true, vodID: String(node.id), playerType: 'site', platform: 'web' },
                    extensions: { persistedQuery: { version: 1, sha256Hash: 'ed230aa1e33e07eebb8928504583da78a5173989fadfb1ac94be06a04f3cdbe9' } }
                };
                const tokenAnswer = await (await within(gqlRequest(tokenBody, true), 6000, 'archive token')).json();
                const token = tokenAnswer && tokenAnswer.data && tokenAnswer.data.videoPlaybackAccessToken;
                if (!token || !token.value || !token.signature) {
                    a.state = 'none';
                    console.log('[AD DEBUG] Archive: no playback token for the recording of ' + streamInfo.ChannelName + ' — breaks will use the backup search');
                    return;
                }
                let codecs = 'avc1';
                try { codecs = new URLSearchParams(streamInfo.UsherParams || '').get('supported_codecs') || codecs; } catch (e) {}
                const masterUrl = 'https://usher.ttvnw.net/vod/' + encodeURIComponent(String(node.id)) + '.m3u8?allow_source=true&allow_audio_only=true&p=' + Math.floor(Math.random() * 1e7)
                    + '&platform=web&player_backend=mediaplayer&playlist_include_framerate=true&supported_codecs=' + encodeURIComponent(codecs)
                    + '&sig=' + encodeURIComponent(token.signature) + '&token=' + encodeURIComponent(token.value);
                const masterResponse = await within(realFetch(masterUrl), 8000, 'archive master');
                if (masterResponse.status !== 200) {
                    a.state = 'none';
                    console.log('[AD DEBUG] Archive: the recording\'s master answered ' + masterResponse.status + ' for ' + streamInfo.ChannelName + ' — breaks will use the backup search');
                    return;
                }
                const master = await masterResponse.text();
                if (master.indexOf('#EXT-X-STREAM-INF') === -1) {
                    a.state = 'none';
                    console.log('[AD DEBUG] Archive: the recording\'s master lists no variant — breaks will use the backup search');
                    return;
                }
                a.id = String(node.id);
                a.master = master;
                a.masterUrl = masterUrl;
                a.media = {};// per playing variant: { url, text, at, inFlight }
                a.totalSecs = 0;
                a.grewAt = 0;
                a.state = 'ready';
                console.log('[AD DEBUG] Archive: recording ' + a.id + ' of ' + streamInfo.ChannelName + ' ready in ' + (Date.now() - startedAt) + 'ms — breaks will be served from it');
            } catch (err) {
                a.state = 'failed';
                console.log('[AD DEBUG] Archive: lookup failed for ' + streamInfo.ChannelName + ' (' + (err && err.message ? err.message : err) + ') — breaks will use the backup search');
            }
        })().finally(() => { a.lookup = null; });
        return a.lookup;
    }
    async function getArchivePlaylist(streamInfo, mainText, currentResolution, realFetch) {
        // The playlist to give the player on this poll of a break, or null when the archive
        // cannot serve it (none, not ready in time, gone, or no longer growing).
        try {
            let a = streamInfo.Archive;
            if (!a || a.state !== 'ready') {
                const pending = archiveLookup(streamInfo, realFetch);
                a = streamInfo.Archive;
                if (a.state !== 'ready') {
                    // A break at page open arrives before the lookup has answered: wait for it, briefly.
                    await Promise.race([pending, new Promise((resolve) => setTimeout(resolve, 4000))]);
                    if (a.state !== 'ready') { return null; }
                }
            } else {
                archiveLookup(streamInfo, realFetch);// refresh when due; not awaited
            }
            const now = Date.now();
            if (a.failedAt && now - a.failedAt < 30000) { return null; }
            const key = currentResolution.Resolution + '@' + (currentResolution.FrameRate || '') + '/' + (currentResolution.Codecs || '');
            let media = a.media[key];
            if (!media) {
                // The recording's variant nearest the one playing: same codec family, then
                // closest picture area, then closest frame rate.
                const family = videoCodecFamily(currentResolution.Codecs);
                const wanted = String(currentResolution.Resolution || '').split('x').map(Number);
                const wantedArea = (wanted[0] || 0) * (wanted[1] || 0);
                const wantedRate = parseFloat(currentResolution.FrameRate) || 0;
                const masterLines = a.master.split(/\r?\n/);
                let best = null;
                let bestScore = Infinity;
                for (let i = 0; i < masterLines.length - 1; i++) {
                    if (!masterLines[i].startsWith('#EXT-X-STREAM-INF')) { continue; }
                    const uri = masterLines[i + 1].trim();
                    if (!uri || uri.charCodeAt(0) === 35) { continue; }
                    const attributes = parseAttributes(masterLines[i]);
                    if (!attributes['RESOLUTION']) { continue; }// audio_only
                    const variantFamily = videoCodecFamily(attributes['CODECS']);
                    if (family !== 'unknown' && variantFamily !== 'unknown' && variantFamily !== family) { continue; }// a different codec is a player error
                    const size = String(attributes['RESOLUTION']).split('x').map(Number);
                    const score = Math.abs((size[0] || 0) * (size[1] || 0) - wantedArea) + Math.abs((parseFloat(attributes['FRAME-RATE']) || 0) - wantedRate);
                    if (score < bestScore) { bestScore = score; best = uri; }
                }
                if (!best) {
                    if (!a.loggedNoVariant) { a.loggedNoVariant = true; console.log('[AD DEBUG] Archive: the recording has no variant in the playing codec (' + (currentResolution.Codecs || '?') + ') — using the backup search'); }
                    return null;
                }
                let resolved = best;
                try { resolved = new URL(best, a.masterUrl).href; } catch (e) {}
                media = a.media[key] = { url: resolved, text: null, at: 0, inFlight: null };
            }
            const mediaUrl = media.url;
            // Read the recording's playlist at most every 3s; a failed read reuses the last one for 20s.
            if (!media.text || now - media.at >= 3000) {
                if (!media.inFlight) {
                    media.inFlight = (async () => {
                        const controller = new AbortController();
                        const timer = setTimeout(() => { try { controller.abort(); } catch (e) {} }, 6000);
                        try {
                            const response = await realFetch(mediaUrl, { signal: controller.signal });
                            if (response.status === 200) {
                                const body = await response.text();
                                media.text = body;
                                media.at = Date.now();
                            } else if (response.status === 403 || response.status === 404 || response.status === 410) {
                                console.log('[AD DEBUG] Archive: the recording\'s playlist answered ' + response.status + ' — dropping it until the next lookup');
                                a.state = 'none';
                                a.checkedAt = Date.now();
                                media.text = null;
                            }
                        } catch (e) {
                        } finally {
                            clearTimeout(timer);
                            media.inFlight = null;
                        }
                    })();
                }
                await media.inFlight;
            }
            if (a.state !== 'ready' || !media.text || Date.now() - media.at > 20000) { return null; }
            // The number after the player's last: the main playlist's newest listed segment, plus
            // the two prefetch hints a low-latency player may already have asked for.
            const sequence = parseInt((mainText.match(/#EXT-X-MEDIA-SEQUENCE:(\d+)/) || [])[1], 10) || 0;
            const listed = (mainText.match(/^#EXTINF:/gm) || []).length;
            const windowed = archiveWindow(media.text, mediaUrl, a.base, sequence + listed + 2, a.newest, 2);
            if (!windowed) { return null; }
            // The recording must reach at least the start of the main playlist's window (the
            // elapsed time of its first listed segment): one that ends well before it is stale.
            const mainElapsed = parseFloat((mainText.match(/#EXT-X-TWITCH-ELAPSED-SECS:([\d.]+)/) || [])[1]) || 0;
            if (mainElapsed > 0 && windowed.totalSecs < mainElapsed - 20) {
                if (!a.loggedStale) { a.loggedStale = true; console.log('[AD DEBUG] Archive: the recording ends ' + (mainElapsed - windowed.totalSecs).toFixed(0) + 's before the live playlist begins — not using it'); }
                a.failedAt = Date.now();
                return null;
            }
            // A recording that has stopped growing would loop the player on its last 20s.
            if (windowed.totalSecs > a.totalSecs + 0.5 || !a.grewAt) { a.totalSecs = windowed.totalSecs; a.grewAt = Date.now(); }
            if (Date.now() - a.grewAt > 35000) {
                console.log('[AD DEBUG] Archive: the recording has not grown for ' + ((Date.now() - a.grewAt) / 1000).toFixed(0) + 's — leaving it');
                a.failedAt = Date.now();
                return null;
            }
            a.base = windowed.base;
            a.newest = windowed.newest;
            return windowed.text;
        } catch (err) {
            console.log('[AD DEBUG] Archive: could not build the playlist (' + (err && err.message ? err.message : err) + ') — using the backup search');
            return null;
        }
    }
    function archiveResolutionFor(streamInfo, currentResolution) {
        // Which of the recording's qualities to play. After each restart the player starts on its
        // lowest rung and climbs, which on 10s segments is about 10s of low quality. 'sticky'
        // answers every rung with the quality that was playing before the break instead (the
        // top one when the break is at page open, before the player has settled), and keeps it
        // for the whole break. 'follow' gives whatever rung the player asks for.
        if (ArchiveQuality !== 'sticky' || !currentResolution) { return currentResolution; }
        if (streamInfo.ArchiveResolution) { return streamInfo.ArchiveResolution; }
        const family = videoCodecFamily(currentResolution.Codecs);
        let pick = streamInfo.ArchiveCleanPolls >= 6 ? streamInfo.ArchiveLastResolution : null;
        if (!pick) {
            let bestArea = -1;
            const list = streamInfo.ResolutionList || [];
            for (let i = 0; i < list.length; i++) {
                if (videoCodecFamily(list[i].Codecs) !== family) { continue; }// never a codec the player is not on
                const size = String(list[i].Resolution || '').split('x').map(Number);
                const area = (size[0] || 0) * (size[1] || 0);
                if (area > bestArea) { bestArea = area; pick = list[i]; }
            }
        }
        if (!pick || videoCodecFamily(pick.Codecs) !== family) { pick = currentResolution; }
        streamInfo.ArchiveResolution = pick;
        return pick;
    }
    function archiveEnter(streamInfo, note) {
        // The first poll of a break answered from the recording. It runs behind the live edge and
        // its segments do not end where the player's last one did, so a player that has already
        // been given a playlist is restarted (pause and play) onto it.
        if (streamInfo.ArchiveServing) { return; }
        streamInfo.ArchiveServing = true;
        streamInfo.ArchiveStartedAt = Date.now();
        const restart = streamInfo.PollsServed > 0 && ArchiveRestart === 'both';
        const quality = streamInfo.ArchiveResolution ? ', quality ' + streamInfo.ArchiveResolution.Resolution : '';
        console.log('[AD DEBUG] Blocking' + (streamInfo.IsMidroll ? ' midroll ' : ' ') + 'ads (archive) — serving the live recording: ' + note + quality
            + (streamInfo.AdBreakStartedAt ? ', ' + ((Date.now() - streamInfo.AdBreakStartedAt) / 1000).toFixed(1) + 's into the break' : '')
            + (restart ? ', restarting the player onto it' : streamInfo.PollsServed > 0 ? ', no restart (ArchiveRestart = ' + ArchiveRestart + ')' : ', the player starts on it'));
        if (restart) { postMessage({ key: 'PauseResumePlayer' }); }
    }
    function archiveLeave(streamInfo, why, restart) {
        // The player stops being given the recording. True when it was on it.
        if (!streamInfo.ArchiveServing) { return false; }
        streamInfo.ArchiveServing = false;
        streamInfo.ArchiveResolution = null;
        if (streamInfo.Archive) { streamInfo.Archive.base = null; streamInfo.Archive.newest = null; }
        const doRestart = restart && ArchiveRestart !== 'none';
        console.log('[AD DEBUG] Archive: ' + why + ' after ' + ((Date.now() - streamInfo.ArchiveStartedAt) / 1000).toFixed(1) + 's on the recording' + (doRestart ? ' — restarting the player' : ''));
        if (doRestart) { postMessage({ key: 'PauseResumePlayer' }); }
        return true;
    }
