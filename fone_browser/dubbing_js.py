"""Mã JavaScript tiêm vào trang web khi người dùng bật Lồng tiếng tiếng Việt trên Pod.

Hoạt động trên MỌI trang web có thẻ <video>:
- YouTube: đọc trực tiếp phụ đề (ưu tiên tiếng Việt hoặc bản dịch tlang=vi của YouTube,
  hỗ trợ chuyển video SPA không cần F5).
- Mọi trang HTML5 khác (Coursera, Udemy, Vimeo, TED, web phim...): đọc <track> / video.textTracks.
- Video không có phụ đề (Facebook, TikTok, livestream...): báo về Pod để kích hoạt
  Tầng 2 "AI Nghe trực tiếp (Offline · 0 token)".
- Tự động hạ âm nền video gốc (Audio Ducking) khi giọng tiếng Việt đọc, tự chỉnh tốc độ đọc
  tránh chồng câu, đồng bộ Play/Pause/Tua tức thì và hiển thị thanh phụ đề tiếng Việt gọn đẹp.
"""

from __future__ import annotations

import json


def build_dubbing_controller_js(initial_cfg: dict) -> str:
    """Trả về đoạn JS tự khép kín khởi tạo/cập nhật `window.__podDub`."""
    cfg_json = json.dumps(initial_cfg, ensure_ascii=False)
    return f"""
(function() {{
  const INITIAL_CFG = {cfg_json};

  function postNative(payload) {{
    try {{
      const msg = JSON.stringify(payload);
      if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.podDub) {{
        window.webkit.messageHandlers.podDub.postMessage(msg);
      }} else if (window.chrome && window.chrome.webview && window.chrome.webview.postMessage) {{
        window.chrome.webview.postMessage(msg);
      }}
    }} catch (_e) {{}}
  }}

  if (window.__podDub) {{
    window.__podDub.configure(INITIAL_CFG);
    return;
  }}

  const state = {{
    enabled: !!INITIAL_CFG.enabled,
    bgVolume: typeof INITIAL_CFG.bgVolume === 'number' ? INITIAL_CFG.bgVolume : 0.18,
    rate: typeof INITIAL_CFG.rate === 'number' ? INITIAL_CFG.rate : 1.05,
    showSubtitles: INITIAL_CFG.showSubtitles !== false,
    mode: 'idle', // idle | subtitle | live
    video: null,
    videoKey: '',
    origVolume: null,
    isDucked: false,
    duckRestoreTimer: null,
    cues: [],
    audioCache: new Map(),   // cueId -> dataUrl
    pendingReq: new Set(),   // cueId đang chờ TTS
    playedIds: new Set(),    // cueId đã đọc kể từ lần tua gần nhất
    queuedNextIdx: -1,       // câu kế tiếp đang chờ câu hiện tại đọc xong (không bỏ sót câu)
    activeAudio: null,
    liveQueue: [],
    livePlaying: false,
    tickTimer: null,
    scanTimer: null,
    domObs: null,
    domPollTimer: null,
    domCommitTimer: null,
    domLastRaw: '',
    domLastSpoken: '',
    overlayEl: null,
    overlayTextEl: null,
    overlayBadgeEl: null,
    lastUrl: location.href,
  }};

  function ensureOverlay() {{
    if (state.overlayEl && document.contains(state.overlayEl)) return state.overlayEl;
    const box = document.createElement('div');
    box.id = '__pod_dub_overlay';
    box.style.cssText = [
      'position:fixed',
      'left:50%',
      'bottom:58px',
      'transform:translateX(-50%)',
      'z-index:2147483646',
      'max-width:min(820px, 88vw)',
      'padding:10px 18px',
      'border-radius:14px',
      'background:rgba(12, 16, 24, 0.84)',
      'backdrop-filter:blur(10px)',
      '-webkit-backdrop-filter:blur(10px)',
      'border:1px solid rgba(52, 211, 153, 0.35)',
      'box-shadow:0 10px 30px rgba(0,0,0,0.45)',
      'color:#F8FAFC',
      'font:600 18px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif',
      'text-align:center',
      'pointer-events:none',
      'transition:opacity 0.18s ease',
      'opacity:0',
      'display:none',
    ].join(';');

    const badge = document.createElement('div');
    badge.style.cssText = 'font-size:11px;font-weight:700;letter-spacing:0.4px;color:#34D399;margin-bottom:3px;text-transform:uppercase;';
    badge.textContent = 'Pod Lồng tiếng VI';

    const txt = document.createElement('div');
    txt.style.cssText = 'text-shadow:0 1px 3px rgba(0,0,0,0.85);';
    box.appendChild(badge);
    box.appendChild(txt);

    const mount = document.fullscreenElement || document.body || document.documentElement;
    if (mount) mount.appendChild(box);
    state.overlayEl = box;
    state.overlayBadgeEl = badge;
    state.overlayTextEl = txt;
    return box;
  }}

  function showSubtitle(text, badgeText) {{
    if (!state.enabled || !state.showSubtitles || !text) {{
      hideSubtitle();
      return;
    }}
    const box = ensureOverlay();
    const mount = document.fullscreenElement || document.body;
    if (mount && box.parentNode !== mount) {{
      try {{ mount.appendChild(box); }} catch (_e) {{}}
    }}
    if (badgeText && state.overlayBadgeEl) state.overlayBadgeEl.textContent = badgeText;
    if (state.overlayTextEl) state.overlayTextEl.textContent = text;
    box.style.display = 'block';
    box.style.opacity = '1';
  }}

  function hideSubtitle() {{
    if (!state.overlayEl) return;
    state.overlayEl.style.opacity = '0';
    state.overlayEl.style.display = 'none';
  }}

  function setDuck(active) {{
    const v = state.video;
    if (!v) return;
    if (state.duckRestoreTimer) {{
      clearTimeout(state.duckRestoreTimer);
      state.duckRestoreTimer = null;
    }}
    if (active) {{
      if (!state.isDucked) {{
        state.origVolume = typeof v.volume === 'number' ? v.volume : 1.0;
        state.isDucked = true;
      }}
      const target = Math.max(0, Math.min(1, state.bgVolume));
      try {{ v.volume = Math.min(state.origVolume, target); }} catch (_e) {{}}
    }} else if (state.isDucked) {{
      state.duckRestoreTimer = setTimeout(() => {{
        try {{
          if (state.video && state.origVolume !== null) {{
            state.video.volume = state.origVolume;
          }}
        }} catch (_e) {{}}
        state.isDucked = false;
      }}, 420);
    }}
  }}

  function restoreVolumeImmediate() {{
    if (state.duckRestoreTimer) {{
      clearTimeout(state.duckRestoreTimer);
      state.duckRestoreTimer = null;
    }}
    if (state.isDucked && state.video && state.origVolume !== null) {{
      try {{ state.video.volume = state.origVolume; }} catch (_e) {{}}
    }}
    state.isDucked = false;
  }}

  function stopCurrentAudio() {{
    if (state.activeAudio) {{
      try {{
        state.activeAudio.onended = null;
        state.activeAudio.onerror = null;
        state.activeAudio.pause();
        state.activeAudio.src = '';
      }} catch (_e) {{}}
      state.activeAudio = null;
    }}
    state.liveQueue = [];
    state.livePlaying = false;
    restoreVolumeImmediate();
  }}

  function findPrimaryVideo() {{
    const vids = Array.from(document.querySelectorAll('video'));
    if (!vids.length) return null;
    let best = null;
    let bestScore = -1;
    for (const v of vids) {{
      const rect = v.getBoundingClientRect();
      const area = Math.max(0, rect.width) * Math.max(0, rect.height);
      const playingBonus = (!v.paused && !v.ended) ? 1000000 : 0;
      const srcBonus = (v.currentSrc || v.src) ? 50000 : 0;
      const score = area + playingBonus + srcBonus;
      if (score > bestScore) {{
        bestScore = score;
        best = v;
      }}
    }}
    return best;
  }}

  function getYouTubeVideoId() {{
    try {{
      const u = new URL(location.href);
      if (u.hostname.includes('youtube.com')) {{
        if (u.pathname === '/watch') return u.searchParams.get('v') || '';
        const m = u.pathname.match(/^\\/(?:shorts|embed|live)\\/([^/?#]+)/);
        if (m) return m[1];
      }}
    }} catch (_e) {{}}
    return '';
  }}

  async function extractYouTubeCaptionTracks(videoId) {{
    let pr = window.ytInitialPlayerResponse;
    let tracks = pr && pr.captions && pr.captions.playerCaptionsTracklistRenderer && pr.captions.playerCaptionsTracklistRenderer.captionTracks;
    const currentId = pr && pr.videoDetails && pr.videoDetails.videoId;

    // Khi YouTube chuyển video SPA, ytInitialPlayerResponse có thể là của video cũ -> fetch HTML trang watch hiện tại
    if (!tracks || !tracks.length || (videoId && currentId && currentId !== videoId)) {{
      try {{
        const watchUrl = location.pathname.startsWith('/shorts/')
          ? location.href
          : ('https://www.youtube.com/watch?v=' + encodeURIComponent(videoId));
        const res = await fetch(watchUrl, {{ credentials: 'include' }});
        const htmlText = await res.text();
        const marker = '"captionTracks":';
        const pos = htmlText.indexOf(marker);
        if (pos !== -1) {{
          const sub = htmlText.slice(pos + marker.length);
          let depth = 0, end = -1, inStr = false, esc = false;
          for (let i = 0; i < sub.length; i++) {{
            const ch = sub[i];
            if (inStr) {{
              if (esc) esc = false;
              else if (ch === '\\\\') esc = true;
              else if (ch === '"') inStr = false;
            }} else {{
              if (ch === '"') inStr = true;
              else if (ch === '[') depth++;
              else if (ch === ']') {{
                depth--;
                if (depth === 0) {{ end = i + 1; break; }}
              }}
            }}
          }}
          if (end > 0) {{
            tracks = JSON.parse(sub.slice(0, end));
          }}
        }}
      }} catch (_e) {{}}
    }}
    return Array.isArray(tracks) ? tracks : [];
  }}

  function pickBestYouTubeTrack(tracks) {{
    if (!tracks || !tracks.length) return null;
    const viManual = tracks.find(t => (t.languageCode || '').toLowerCase().startsWith('vi') && t.kind !== 'asr');
    if (viManual) return {{ track: viManual, alreadyVi: true }};
    const viAsr = tracks.find(t => (t.languageCode || '').toLowerCase().startsWith('vi'));
    if (viAsr) return {{ track: viAsr, alreadyVi: true }};
    const enManual = tracks.find(t => (t.languageCode || '').toLowerCase().startsWith('en') && t.kind !== 'asr');
    if (enManual) return {{ track: enManual, alreadyVi: false }};
    const anyManual = tracks.find(t => t.kind !== 'asr');
    return {{ track: anyManual || tracks[0], alreadyVi: false }};
  }}

  function stopDomCaptionObserver() {{
    if (state.domObs) {{
      try {{ state.domObs.disconnect(); }} catch (_e) {{}}
      state.domObs = null;
    }}
    if (state.domPollTimer) {{ clearInterval(state.domPollTimer); state.domPollTimer = null; }}
    if (state.domCommitTimer) {{ clearTimeout(state.domCommitTimer); state.domCommitTimer = null; }}
    state.domLastRaw = '';
    state.domLastSpoken = '';
  }}

  function findAuthedTimedTextUrl(ytId) {{
    try {{
      const entries = performance.getEntriesByType('resource') || [];
      for (let i = entries.length - 1; i >= 0; i--) {{
        const name = entries[i] && entries[i].name;
        if (name && name.includes('/api/timedtext') && name.includes('v=' + ytId)) {{
          return name;
        }}
      }}
    }} catch (_e) {{}}
    return '';
  }}

  function extractDeltaPhrase(prev, curr) {{
    const a = (prev || '').trim();
    const b = (curr || '').trim();
    if (!b || b === a) return '';
    if (a && b.startsWith(a)) {{
      const rest = b.slice(a.length).trim();
      return rest.length >= 2 ? rest : '';
    }}
    // Xử lý phụ đề cuộn 2 dòng của YouTube: tìm đoạn nối gối đầu (overlap) giữa cuối câu cũ và đầu câu mới
    if (a) {{
      const aWords = a.split(/\\s+/);
      const bWords = b.split(/\\s+/);
      const maxOv = Math.min(aWords.length, bWords.length);
      for (let k = maxOv; k >= 2; k--) {{
        const tail = aWords.slice(aWords.length - k).join(' ').toLowerCase();
        const head = bWords.slice(0, k).join(' ').toLowerCase();
        if (tail === head) {{
          const rest = bWords.slice(k).join(' ').trim();
          return rest.length >= 2 ? rest : '';
        }}
      }}
    }}
    return b;
  }}

  function startYouTubeDomCaptions(ytId, vKey) {{
    stopDomCaptionObserver();
    state.mode = 'live';
    postNative({{ type: 'status', mode: 'dom_sub', detail: 'Đang lồng tiếng trực tiếp từ phụ đề YouTube (0 token)' }});

    // Thử bắt URL timedtext có sẵn pot= sau khi YouTube vừa bật CC (~900ms) để nâng cấp lên chế độ nạp trước 0 độ trễ
    setTimeout(async () => {{
      if (!state.enabled || state.videoKey !== vKey || state.mode === 'subtitle') return;
      const authed = findAuthedTimedTextUrl(ytId);
      if (!authed) return;
      try {{
        const u = new URL(authed);
        u.searchParams.set('fmt', 'json3');
        const resp = await fetch(u.toString(), {{ credentials: 'include' }});
        const txt = await resp.text();
        if (txt && txt.includes('"events"') && state.enabled && state.videoKey === vKey) {{
          stopDomCaptionObserver();
          postNative({{
            type: 'captions',
            format: 'json3',
            lang: u.searchParams.get('tlang') || u.searchParams.get('lang') || 'auto',
            raw: txt,
            videoKey: vKey,
          }});
        }}
      }} catch (_e) {{}}
    }}, 950);

    function readDomCaption() {{
      const segs = document.querySelectorAll('.ytp-caption-segment');
      if (!segs || !segs.length) return '';
      return Array.from(segs).map(s => (s.textContent || '').trim()).filter(Boolean).join(' ').replace(/\\s+/g, ' ').trim();
    }}

    function flushDomCaption() {{
      if (!state.enabled || state.videoKey !== vKey || state.mode === 'subtitle') return;
      if (state.video && (state.video.paused || state.video.ended)) return;
      const curr = readDomCaption();
      if (!curr) return;
      const delta = extractDeltaPhrase(state.domLastSpoken, curr);
      if (!delta || delta.length < 2) return;
      state.domLastSpoken = curr;
      postNative({{ type: 'live_caption', text: delta, videoKey: vKey }});
    }}

    function onDomMutation() {{
      if (!state.enabled || state.videoKey !== vKey || state.mode === 'subtitle') return;
      const curr = readDomCaption();
      if (!curr || curr === state.domLastRaw) return;
      state.domLastRaw = curr;
      if (state.domCommitTimer) clearTimeout(state.domCommitTimer);
      // Nếu kết thúc dấu câu thì đọc ngay; nếu đang chạy từng chữ thì chờ 380ms gom trọn cụm
      const delay = /[.!?…。！？]$/.test(curr) ? 120 : 380;
      state.domCommitTimer = setTimeout(flushDomCaption, delay);
    }}

    const root = document.querySelector('.html5-video-player') || document.body;
    if (root && typeof MutationObserver !== 'undefined') {{
      state.domObs = new MutationObserver(onDomMutation);
      state.domObs.observe(root, {{ childList: true, subtree: true, characterData: true }});
    }}
    state.domPollTimer = setInterval(onDomMutation, 300);
    onDomMutation();
  }}

  async function loadCaptionsForVideo(v) {{
    stopDomCaptionObserver();
    state.cues = [];
    state.audioCache.clear();
    state.pendingReq.clear();
    state.playedIds.clear();
    state.queuedNextIdx = -1;
    stopCurrentAudio();

    const ytId = getYouTubeVideoId();
    if (ytId) {{
      postNative({{ type: 'status', mode: 'loading', detail: 'Đang lấy phụ đề chuẩn từ YouTube…' }});
      // Ưu tiên #1: Nhờ Pod native lấy trọn bộ phụ đề chuẩn thời gian qua YouTube Innertube (không bị POT/429, ưu tiên bản tiếng Việt gốc!)
      postNative({{
        type: 'fetch_youtube',
        videoId: ytId,
        currentTime: (v && isFinite(v.currentTime)) ? v.currentTime : 0,
        videoKey: state.videoKey,
      }});
      return;
    }}

    // Trang HTML5 bất kỳ: kiểm tra <track> & video.textTracks
    const trackEls = Array.from(v.querySelectorAll('track[kind="subtitles"], track[kind="captions"], track:not([kind])'));
    if (trackEls.length) {{
      const chosen = trackEls.find(t => (t.srclang || '').toLowerCase().startsWith('vi'))
        || trackEls.find(t => (t.srclang || '').toLowerCase().startsWith('en'))
        || trackEls[0];
      if (chosen && chosen.src) {{
        try {{
          const r = await fetch(chosen.src);
          const vtt = await r.text();
          if (vtt && vtt.includes('-->')) {{
            postNative({{
              type: 'captions',
              format: 'vtt',
              lang: chosen.srclang || 'auto',
              raw: vtt,
              videoKey: state.videoKey,
            }});
            return;
          }}
        }} catch (_e) {{
          // Bị CORS -> nhờ Pod native tải hộ URL phụ đề
          postNative({{
            type: 'fetch_track_url',
            trackUrl: chosen.src,
            referer: location.href,
            lang: chosen.srclang || 'auto',
            videoKey: state.videoKey,
          }});
          return;
        }}
      }}
    }}

    const tt = v.textTracks ? Array.from(v.textTracks).filter(t => !t.kind || t.kind === 'subtitles' || t.kind === 'captions') : [];
    if (tt.length) {{
      const chosen = tt.find(t => (t.language || '').toLowerCase().startsWith('vi'))
        || tt.find(t => (t.language || '').toLowerCase().startsWith('en'))
        || tt[0];
      if (chosen) {{
        const prevMode = chosen.mode;
        if (prevMode === 'disabled') chosen.mode = 'hidden';
        await new Promise(res => setTimeout(res, 450));
        const cues = [];
        if (chosen.cues && chosen.cues.length) {{
          for (let i = 0; i < chosen.cues.length; i++) {{
            const c = chosen.cues[i];
            if (c && c.text) {{
              cues.push({{ start: c.startTime, end: c.endTime, text: c.text }});
            }}
          }}
        }}
        if (cues.length) {{
          postNative({{
            type: 'captions',
            format: 'cues',
            lang: chosen.language || 'auto',
            raw: cues,
            videoKey: state.videoKey,
          }});
          return;
        }}
      }}
    }}

    // Không có phụ đề -> kích hoạt Tầng 2 (AI Nghe trực tiếp Offline)
    postNative({{ type: 'no_captions', url: location.href, isYouTube: false, videoKey: state.videoKey }});
  }}

  function requestLookahead(startIdx) {{
    if (!state.cues.length) return;
    const endIdx = Math.min(state.cues.length - 1, startIdx + 5);
    for (let i = startIdx; i <= endIdx; i++) {{
      const cue = state.cues[i];
      if (!cue || state.audioCache.has(cue.id) || state.pendingReq.has(cue.id)) continue;
      state.pendingReq.add(cue.id);
      postNative({{
        type: 'tts_req',
        id: cue.id,
        text: cue.text,
        translated: !!cue.translated,
        videoKey: state.videoKey,
      }});
    }}
  }}

  function playCue(cue, idx) {{
    const dataUrl = state.audioCache.get(cue.id);
    if (!dataUrl || !state.enabled || !state.video || state.video.paused) return;

    if (state.activeAudio) {{
      try {{
        state.activeAudio.onended = null;
        state.activeAudio.pause();
      }} catch (_e) {{}}
      state.activeAudio = null;
    }}

    state.playedIds.add(cue.id);
    if (state.queuedNextIdx === idx) state.queuedNextIdx = -1;
    postNative({{ type: 'progress', cueIndex: idx, videoKey: state.videoKey }});
    const audio = new Audio(dataUrl);
    state.activeAudio = audio;

    audio.onloadedmetadata = () => {{
      if (state.activeAudio !== audio) return;
      let pbRate = state.rate;
      const nextCue = state.cues[idx + 1];
      const vTime = state.video ? state.video.currentTime : cue.start;
      const avail = nextCue ? Math.max(1.1, nextCue.start - vTime - 0.05) : Math.max(2.0, cue.end - vTime + 0.8);
      if (audio.duration && isFinite(audio.duration) && audio.duration > avail) {{
        const needed = audio.duration / avail;
        pbRate = Math.min(Math.max(state.rate, needed), Math.min(1.48, state.rate * 1.35));
      }}
      try {{ audio.playbackRate = Math.max(0.75, Math.min(1.5, pbRate)); }} catch (_e) {{}}
    }};

    audio.onplay = () => {{
      setDuck(true);
      showSubtitle(cue.text, 'Pod Lồng tiếng VI');
    }};
    audio.onended = () => {{
      if (state.activeAudio === audio) {{
        state.activeAudio = null;
        // Nếu câu kế tiếp đã đến giờ khi câu này vừa xong -> phát nối tiếp ngay lập tức, KHÔNG bỏ sót câu!
        if (state.queuedNextIdx >= 0 && state.queuedNextIdx < state.cues.length) {{
          const qIdx = state.queuedNextIdx;
          const qCue = state.cues[qIdx];
          state.queuedNextIdx = -1;
          if (qCue && !state.playedIds.has(qCue.id) && state.audioCache.has(qCue.id)) {{
            const vt = state.video ? state.video.currentTime : qCue.start;
            if (vt - qCue.end <= 2.5) {{
              playCue(qCue, qIdx);
              return;
            }}
          }}
        }}
        setDuck(false);
        setTimeout(() => {{
          if (!state.activeAudio) hideSubtitle();
        }}, 900);
      }}
    }};
    audio.onerror = () => {{
      if (state.activeAudio === audio) {{
        state.activeAudio = null;
        setDuck(false);
      }}
    }};

    audio.play().catch(() => {{
      setDuck(false);
    }});
  }}

  function onTick() {{
    if (!state.enabled) return;
    if (location.href !== state.lastUrl) {{
      state.lastUrl = location.href;
      attachToActiveVideo(true);
      return;
    }}
    const v = state.video;
    if (!v || !document.contains(v)) {{
      attachToActiveVideo(false);
      return;
    }}
    if (state.mode !== 'subtitle' || !state.cues.length) return;
    if (v.paused || v.ended) return;

    const t = v.currentTime;
    // Tìm câu chưa đọc đang nằm trong khung thời gian hiện tại (có khoảng bắt kịp để không bao giờ sót câu)
    let activeIdx = -1;
    let firstAheadIdx = -1;
    for (let i = 0; i < state.cues.length; i++) {{
      const c = state.cues[i];
      if (c.start > t + 0.15) {{
        firstAheadIdx = i;
        break;
      }}
      const endWin = Math.max(c.end + 0.85, c.start + 2.2);
      if (t >= c.start - 0.15 && t <= endWin && !state.playedIds.has(c.id)) {{
        activeIdx = i;
        break;
      }}
    }}
    if (activeIdx === -1) {{
      if (firstAheadIdx >= 0) requestLookahead(firstAheadIdx);
      return;
    }}

    requestLookahead(activeIdx);
    const cue = state.cues[activeIdx];
    if (state.activeAudio) {{
      // Câu trước đang đọc dở -> xếp câu này vào hàng đợi đọc nối tiếp ngay khi câu trước xong
      state.queuedNextIdx = activeIdx;
      return;
    }}
    if (state.audioCache.has(cue.id)) {{
      playCue(cue, activeIdx);
    }}
  }}

  function bindVideoEvents(v) {{
    if (v.__podDubBound) return;
    v.__podDubBound = true;
    v.addEventListener('pause', () => {{
      if (state.video === v) {{
        if (state.activeAudio) {{
          try {{ state.activeAudio.pause(); }} catch (_e) {{}}
        }}
        restoreVolumeImmediate();
      }}
    }});
    v.addEventListener('play', () => {{
      if (state.video === v && state.enabled) {{
        if (state.activeAudio && state.activeAudio.paused) {{
          setDuck(true);
          state.activeAudio.play().catch(() => {{}});
        }}
      }}
    }});
    v.addEventListener('seeked', () => {{
      if (state.video === v && state.enabled) {{
        stopCurrentAudio();
        state.playedIds.clear();
        state.queuedNextIdx = -1;
        hideSubtitle();
        if (state.mode === 'subtitle' && state.cues.length) {{
          const t = v.currentTime || 0;
          postNative({{ type: 'seek', currentTime: t, videoKey: state.videoKey }});
          const idx = state.cues.findIndex(c => c.end >= t);
          if (idx >= 0) requestLookahead(idx);
        }}
      }}
    }});
    v.addEventListener('ended', () => {{
      if (state.video === v) {{
        stopCurrentAudio();
        hideSubtitle();
      }}
    }});
  }}

  function attachToActiveVideo(forceReload) {{
    const v = findPrimaryVideo();
    if (!v) {{
      if (state.video) {{
        stopCurrentAudio();
        state.video = null;
        state.videoKey = '';
      }}
      postNative({{ type: 'status', mode: 'waiting', detail: 'Đang chờ phát video trên trang…' }});
      return;
    }}
    const ytId = getYouTubeVideoId();
    const key = ytId ? ('yt:' + ytId) : (location.href + '|' + (v.currentSrc || v.src || 'v'));
    if (!forceReload && state.video === v && state.videoKey === key) return;

    restoreVolumeImmediate();
    state.video = v;
    state.videoKey = key;
    bindVideoEvents(v);
    loadCaptionsForVideo(v);
  }}

  function pumpLiveQueue() {{
    if (!state.enabled || state.livePlaying || !state.liveQueue.length) return;
    const item = state.liveQueue.shift();
    if (!item || !item.dataUrl) {{
      pumpLiveQueue();
      return;
    }}
    state.livePlaying = true;
    const audio = new Audio(item.dataUrl);
    state.activeAudio = audio;
    try {{ audio.playbackRate = Math.max(0.85, Math.min(1.45, state.rate)); }} catch (_e) {{}}
    audio.onplay = () => {{
      setDuck(true);
      showSubtitle(item.text, item.badge || 'Pod Lồng tiếng VI');
    }};
    audio.onended = () => {{
      state.livePlaying = false;
      if (state.activeAudio === audio) state.activeAudio = null;
      if (state.liveQueue.length) {{
        pumpLiveQueue();
      }} else {{
        setDuck(false);
        setTimeout(() => {{
          if (!state.activeAudio && !state.liveQueue.length) hideSubtitle();
        }}, 1400);
      }}
    }};
    audio.onerror = () => {{
      state.livePlaying = false;
      if (state.activeAudio === audio) state.activeAudio = null;
      setDuck(false);
      pumpLiveQueue();
    }};
    audio.play().catch(() => {{
      state.livePlaying = false;
      setDuck(false);
    }});
  }}

  window.addEventListener('yt-navigate-finish', () => {{
    if (state.enabled) {{
      state.lastUrl = location.href;
      setTimeout(() => attachToActiveVideo(true), 350);
    }}
  }});

  window.__podDub = {{
    configure(cfg) {{
      if (!cfg) return;
      const wasEnabled = state.enabled;
      if (typeof cfg.bgVolume === 'number') state.bgVolume = cfg.bgVolume;
      if (typeof cfg.rate === 'number') state.rate = cfg.rate;
      if (typeof cfg.showSubtitles === 'boolean') {{
        state.showSubtitles = cfg.showSubtitles;
        if (!state.showSubtitles) hideSubtitle();
      }}
      if (cfg.clearAudioCache) {{
        state.audioCache.clear();
        state.pendingReq.clear();
      }}
      if (typeof cfg.enabled === 'boolean') {{
        state.enabled = cfg.enabled;
      }}
      if (state.enabled && !wasEnabled) {{
        if (!state.tickTimer) state.tickTimer = setInterval(onTick, 150);
        if (!state.scanTimer) state.scanTimer = setInterval(() => attachToActiveVideo(false), 1800);
        attachToActiveVideo(true);
      }} else if (!state.enabled) {{
        if (state.tickTimer) {{ clearInterval(state.tickTimer); state.tickTimer = null; }}
        if (state.scanTimer) {{ clearInterval(state.scanTimer); state.scanTimer = null; }}
        stopDomCaptionObserver();
        stopCurrentAudio();
        hideSubtitle();
        state.mode = 'idle';
      }} else if (state.enabled && state.isDucked && state.video && state.origVolume !== null) {{
        try {{ state.video.volume = Math.min(state.origVolume, state.bgVolume); }} catch (_e) {{}}
      }}
    }},

    onCuesReady(payload) {{
      if (!state.enabled || !payload) return;
      if (payload.videoKey && payload.videoKey !== state.videoKey) return;
      stopDomCaptionObserver();
      state.cues = Array.isArray(payload.cues) ? payload.cues : [];
      state.audioCache.clear();
      state.pendingReq.clear();
      state.playedIds.clear();
      state.queuedNextIdx = -1;
      state.mode = state.cues.length ? 'subtitle' : 'idle';
      if (state.cues.length && state.video) {{
        const t = state.video.currentTime || 0;
        let idx = state.cues.findIndex(c => c.end >= t);
        if (idx < 0) idx = 0;
        requestLookahead(idx);
      }}
    }},

    onYouTubeFallbackDom(payload) {{
      if (!state.enabled || !payload) return;
      if (payload.videoKey && payload.videoKey !== state.videoKey) return;
      const ytId = getYouTubeVideoId();
      const ccBtn = document.querySelector('.ytp-subtitles-button');
      const hasCc = !!(ccBtn && ccBtn.style.display !== 'none' && ccBtn.getAttribute('aria-disabled') !== 'true');
      if (ytId && hasCc) {{
        if (ccBtn.getAttribute('aria-pressed') === 'false') {{
          try {{ ccBtn.click(); }} catch (_e) {{}}
        }}
        startYouTubeDomCaptions(ytId, state.videoKey);
      }} else {{
        postNative({{ type: 'no_captions', url: location.href, isYouTube: true, videoKey: state.videoKey }});
      }}
    }},

    onTtsReady(payload) {{
      if (!state.enabled || !payload) return;
      if (payload.videoKey && payload.videoKey !== state.videoKey) return;
      state.pendingReq.delete(payload.id);
      const idx = state.cues.findIndex(c => c.id === payload.id);
      if (idx >= 0 && payload.text) {{
        state.cues[idx].text = payload.text;
        state.cues[idx].translated = true;
      }}
      if (payload.dataUrl) {{
        state.audioCache.set(payload.id, payload.dataUrl);
        if (state.audioCache.size > 85) {{
          const firstKey = state.audioCache.keys().next().value;
          state.audioCache.delete(firstKey);
        }}
        // Nếu câu vừa tổng hợp xong đang đúng thời điểm phát -> đọc ngay không phải chờ vòng tick sau!
        if (idx >= 0 && !state.activeAudio && state.video && !state.video.paused && !state.playedIds.has(payload.id)) {{
          const c = state.cues[idx];
          const t = state.video.currentTime || 0;
          if (t >= c.start - 0.15 && t <= Math.max(c.end + 0.85, c.start + 2.2)) {{
            playCue(c, idx);
          }}
        }}
      }}
    }},

    onExternalSpeak(payload) {{
      // Dùng khi Tier 2 phát âm thanh bằng trình phát gốc riêng (tránh vọng vào micro thu âm tab): chỉ hạ nền video & hiện phụ đề!
      if (!state.enabled || !payload) return;
      if (payload.speaking) {{
        setDuck(true);
        if (payload.text) showSubtitle(payload.text, payload.badge || 'Pod AI Nghe trực tiếp (Offline · 0 token)');
      }} else {{
        setDuck(false);
        setTimeout(() => {{
          if (!state.activeAudio) hideSubtitle();
        }}, 1200);
      }}
    }},

    onLiveAudio(payload) {{
      if (!state.enabled || !payload || !payload.dataUrl) return;
      state.mode = 'live';
      if (state.liveQueue.length >= 4) state.liveQueue.shift();
      state.liveQueue.push({{ text: payload.text || '', dataUrl: payload.dataUrl, badge: payload.badge || 'Pod Lồng tiếng VI' }});
      pumpLiveQueue();
    }},

    onLiveStatus(text) {{
      if (!state.enabled) return;
      if (text) showSubtitle(text, 'Pod AI Nghe trực tiếp (Offline · 0 token)');
    }},
  }};

  if (state.enabled) {{
    state.tickTimer = setInterval(onTick, 150);
    state.scanTimer = setInterval(() => attachToActiveVideo(false), 1800);
    attachToActiveVideo(true);
  }}
}})();
"""
