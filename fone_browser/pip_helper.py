"""Trợ lý Picture-in-Picture (Hình trong hình) cho Pod Browser (Linux WebKit2GTK & WebView2)."""

from __future__ import annotations

# Script nhẹ inject vào ALL_FRAMES để:
# 1. Phát hiện chính xác thẻ <video> (kể cả dưới overlay như YouTube/Facebook/TikTok hoặc trong iframe)
# 2. Cô lập 100% thẻ <video> vào full-viewport khi reparent WebView sang cửa sổ nổi Always-on-Top (Linux)
# 3. Điều khiển Play/Pause, tua -10s/+10s, Mute/Unmute xuyên iframe, khôi phục nguyên trạng DOM khi tắt PiP
PIP_TRACKER_JS = r"""
(function() {
  if (window.__podPipInstalled) return;
  window.__podPipInstalled = true;

  var IS_TOP = (window === window.top);
  var STYLE_ID = 'pod-pip-style';
  var BACKDROP_ID = 'pod-pip-backdrop';
  var activeVideo = null;
  var activeIframe = null;
  var lastCtxVideo = null;
  var lastCtxIframe = null;
  var lastCtxTime = 0;
  var lastReportedHasVideo = null;
  var savedScrollX = 0;
  var savedScrollY = 0;
  var childIframeHasVideo = new WeakMap();

  function postHost(payload) {
    try {
      if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.podPip) {
        window.webkit.messageHandlers.podPip.postMessage(JSON.stringify(payload));
      }
    } catch (e) {}
  }

  function isUsableVideo(v) {
    if (!v || v.tagName !== 'VIDEO') return false;
    var r = v.getBoundingClientRect();
    if (r.width < 32 || r.height < 24) return false;
    if (v.readyState >= 1 || !v.paused || v.currentSrc || v.src || v.srcObject) return true;
    return false;
  }

  function allUsableVideos() {
    var list = [];
    try {
      var vids = document.querySelectorAll('video');
      for (var i = 0; i < vids.length; i++) {
        if (isUsableVideo(vids[i])) list.push(vids[i]);
      }
    } catch (e) {}
    return list;
  }

  function videoAtPoint(x, y) {
    var vids = allUsableVideos();
    for (var i = 0; i < vids.length; i++) {
      var r = vids[i].getBoundingClientRect();
      if (x >= r.left - 8 && x <= r.right + 8 && y >= r.top - 8 && y <= r.bottom + 8) {
        return vids[i];
      }
    }
    return null;
  }

  function pickBestVideo() {
    if (lastCtxVideo && document.contains(lastCtxVideo) && (Date.now() - lastCtxTime) < 15000 && isUsableVideo(lastCtxVideo)) {
      return lastCtxVideo;
    }
    var vids = allUsableVideos();
    if (!vids.length) return null;
    vids.sort(function(a, b) {
      var ap = (!a.paused && !a.ended) ? 1 : 0;
      var bp = (!b.paused && !b.ended) ? 1 : 0;
      if (ap !== bp) return bp - ap;
      var ra = a.getBoundingClientRect();
      var rb = b.getBoundingClientRect();
      return (rb.width * rb.height) - (ra.width * ra.height);
    });
    return vids[0];
  }

  function pickBestIframe() {
    if (lastCtxIframe && document.contains(lastCtxIframe) && (Date.now() - lastCtxTime) < 15000) {
      return lastCtxIframe;
    }
    var frames = document.querySelectorAll('iframe');
    var best = null;
    var bestScore = 0;
    for (var i = 0; i < frames.length; i++) {
      var f = frames[i];
      var r = f.getBoundingClientRect();
      if (r.width < 120 || r.height < 80) continue;
      var score = (r.width * r.height) + (childIframeHasVideo.get(f) ? 1e9 : 0);
      if (score > bestScore) {
        bestScore = score;
        best = f;
      }
    }
    return (best && childIframeHasVideo.get(best)) ? best : null;
  }

  function reportVideoPresence(force) {
    var hasLocal = allUsableVideos().length > 0;
    if (!IS_TOP) {
      if (force || hasLocal !== lastReportedHasVideo) {
        lastReportedHasVideo = hasLocal;
        try { window.top.postMessage({ __podPipChildHasVideo: hasLocal }, '*'); } catch (e) {}
      }
      return;
    }
    var hasAny = hasLocal || !!pickBestIframe();
    if (force || hasAny !== lastReportedHasVideo) {
      lastReportedHasVideo = hasAny;
      postHost({ type: 'presence', hasVideo: hasAny });
    }
  }

  function ensureStyle() {
    if (document.getElementById(STYLE_ID)) return;
    var st = document.createElement('style');
    st.id = STYLE_ID;
    st.textContent = [
      'html.pod-pip-active, html.pod-pip-active body {',
      '  overflow: hidden !important;',
      '  background: #000 !important;',
      '  margin: 0 !important;',
      '  padding: 0 !important;',
      '  width: 100vw !important;',
      '  height: 100vh !important;',
      '}',
      'html.pod-pip-active [data-pod-pip-ancestor="1"] {',
      '  overflow: visible !important;',
      '  transform: none !important;',
      '  filter: none !important;',
      '  perspective: none !important;',
      '  clip-path: none !important;',
      '  mask: none !important;',
      '  -webkit-mask: none !important;',
      '  contain: none !important;',
      '  opacity: 1 !important;',
      '  visibility: visible !important;',
      '  z-index: auto !important;',
      '}',
      'html.pod-pip-active #' + BACKDROP_ID + ' {',
      '  position: fixed !important;',
      '  inset: 0 !important;',
      '  width: 100vw !important;',
      '  height: 100vh !important;',
      '  background: #000 !important;',
      '  z-index: 2147483640 !important;',
      '  pointer-events: auto !important;',
      '}',
      'html.pod-pip-active [data-pod-pip-target="1"] {',
      '  position: fixed !important;',
      '  inset: 0 !important;',
      '  top: 0 !important;',
      '  left: 0 !important;',
      '  right: 0 !important;',
      '  bottom: 0 !important;',
      '  width: 100vw !important;',
      '  height: 100vh !important;',
      '  max-width: 100vw !important;',
      '  max-height: 100vh !important;',
      '  min-width: 0 !important;',
      '  min-height: 0 !important;',
      '  margin: 0 !important;',
      '  padding: 0 !important;',
      '  border: 0 !important;',
      '  border-radius: 0 !important;',
      '  background: #000 !important;',
      '  object-fit: contain !important;',
      '  transform: none !important;',
      '  visibility: visible !important;',
      '  opacity: 1 !important;',
      '  display: block !important;',
      '  z-index: 2147483644 !important;',
      '}',
      'html.pod-pip-active #pod-dub-caption {',
      '  z-index: 2147483647 !important;',
      '  font-size: 13px !important;',
      '  bottom: 8px !important;',
      '  max-width: 94vw !important;',
      '}'
    ].join('\n');
    (document.head || document.documentElement).appendChild(st);
  }

  function markAncestors(el) {
    var cur = el ? el.parentElement : null;
    while (cur && cur !== document.documentElement) {
      cur.setAttribute('data-pod-pip-ancestor', '1');
      cur = cur.parentElement;
    }
  }

  function clearMarks() {
    try {
      document.documentElement.classList.remove('pod-pip-active');
      var els = document.querySelectorAll('[data-pod-pip-ancestor],[data-pod-pip-target]');
      for (var i = 0; i < els.length; i++) {
        els[i].removeAttribute('data-pod-pip-ancestor');
        els[i].removeAttribute('data-pod-pip-target');
      }
      var bd = document.getElementById(BACKDROP_ID);
      if (bd && bd.parentNode) bd.parentNode.removeChild(bd);
    } catch (e) {}
  }

  function sendState(v) {
    if (!v) return;
    var payload = {
      type: 'state',
      paused: !!v.paused,
      muted: !!v.muted,
      width: v.videoWidth || 0,
      height: v.videoHeight || 0,
      title: document.title || ''
    };
    if (IS_TOP) {
      postHost(payload);
    } else {
      try { window.top.postMessage({ __podPipChildState: payload }, '*'); } catch (e) {}
    }
  }

  function onVideoStateEvt() {
    if (activeVideo) sendState(activeVideo);
  }

  function unbindVideo(v) {
    if (!v) return;
    try {
      v.removeEventListener('play', onVideoStateEvt);
      v.removeEventListener('pause', onVideoStateEvt);
      v.removeEventListener('volumechange', onVideoStateEvt);
      v.removeEventListener('ended', onVideoStateEvt);
    } catch (e) {}
  }

  function enterLocalPip(v) {
    if (!v) return false;
    savedScrollX = window.scrollX || 0;
    savedScrollY = window.scrollY || 0;
    clearMarks();
    ensureStyle();

    var bd = document.createElement('div');
    bd.id = BACKDROP_ID;
    (document.body || document.documentElement).appendChild(bd);

    activeVideo = v;
    activeIframe = null;
    v.setAttribute('data-pod-pip-target', '1');
    markAncestors(v);
    document.documentElement.classList.add('pod-pip-active');

    v.addEventListener('play', onVideoStateEvt);
    v.addEventListener('pause', onVideoStateEvt);
    v.addEventListener('volumechange', onVideoStateEvt);
    v.addEventListener('ended', onVideoStateEvt);
    sendState(v);
    return true;
  }

  window.__podPipEnter = function() {
    var v = pickBestVideo();
    if (v) {
      var ok = enterLocalPip(v);
      if (IS_TOP) {
        postHost({
          type: 'entered',
          ok: ok,
          width: v.videoWidth || 16,
          height: v.videoHeight || 9,
          paused: !!v.paused,
          muted: !!v.muted,
          title: document.title || ''
        });
      }
      return ok;
    }
    if (IS_TOP) {
      var f = pickBestIframe();
      if (f) {
        savedScrollX = window.scrollX || 0;
        savedScrollY = window.scrollY || 0;
        clearMarks();
        ensureStyle();
        var bd = document.createElement('div');
        bd.id = BACKDROP_ID;
        (document.body || document.documentElement).appendChild(bd);
        activeIframe = f;
        activeVideo = null;
        f.setAttribute('data-pod-pip-target', '1');
        markAncestors(f);
        document.documentElement.classList.add('pod-pip-active');
        try { f.contentWindow.postMessage({ __podPipCmd: 'enter' }, '*'); } catch (e) {}
        postHost({ type: 'entered', ok: true, width: 16, height: 9, paused: false, muted: false, title: document.title || '' });
        return true;
      }
      postHost({ type: 'entered', ok: false, reason: 'no_video' });
    }
    return false;
  };

  window.__podPipExit = function() {
    unbindVideo(activeVideo);
    activeVideo = null;
    if (activeIframe) {
      try { activeIframe.contentWindow.postMessage({ __podPipCmd: 'exit' }, '*'); } catch (e) {}
      activeIframe = null;
    }
    clearMarks();
    try { window.scrollTo(savedScrollX, savedScrollY); } catch (e) {}
    return true;
  };

  window.__podPipCmd = function(cmd) {
    if (activeVideo && document.contains(activeVideo)) {
      try {
        if (cmd === 'togglePlay') {
          if (activeVideo.paused) activeVideo.play(); else activeVideo.pause();
        } else if (cmd === 'seekBack') {
          activeVideo.currentTime = Math.max(0, (activeVideo.currentTime || 0) - 10);
        } else if (cmd === 'seekForward') {
          var dur = isFinite(activeVideo.duration) ? activeVideo.duration : (activeVideo.currentTime + 10);
          activeVideo.currentTime = Math.min(dur, (activeVideo.currentTime || 0) + 10);
        } else if (cmd === 'toggleMute') {
          activeVideo.muted = !activeVideo.muted;
        }
        sendState(activeVideo);
      } catch (e) {}
      return true;
    }
    if (activeIframe && activeIframe.contentWindow) {
      try { activeIframe.contentWindow.postMessage({ __podPipCmd: cmd }, '*'); } catch (e) {}
      return true;
    }
    return false;
  };

  // Khi bấm chuột phải: ghi nhớ đúng thẻ <video> tại tọa độ chuột & cho phép Shift+Chuột phải vượt qua menu riêng của trang
  window.addEventListener('contextmenu', function(ev) {
    var v = videoAtPoint(ev.clientX, ev.clientY);
    if (v) {
      lastCtxVideo = v;
      lastCtxTime = Date.now();
    } else if (IS_TOP) {
      var el = document.elementFromPoint(ev.clientX, ev.clientY);
      if (el && el.tagName === 'IFRAME') {
        lastCtxIframe = el;
        lastCtxTime = Date.now();
      }
    }
    reportVideoPresence(true);
    if (ev.shiftKey) {
      ev.stopImmediatePropagation();
    }
  }, true);

  window.addEventListener('message', function(ev) {
    var d = ev && ev.data;
    if (!d || typeof d !== 'object') return;
    if (IS_TOP && typeof d.__podPipChildHasVideo === 'boolean') {
      var frames = document.querySelectorAll('iframe');
      for (var i = 0; i < frames.length; i++) {
        if (frames[i].contentWindow === ev.source) {
          childIframeHasVideo.set(frames[i], d.__podPipChildHasVideo);
          break;
        }
      }
      reportVideoPresence(false);
    } else if (IS_TOP && d.__podPipChildState) {
      postHost(d.__podPipChildState);
    } else if (!IS_TOP && d.__podPipCmd) {
      if (d.__podPipCmd === 'enter') window.__podPipEnter();
      else if (d.__podPipCmd === 'exit') window.__podPipExit();
      else window.__podPipCmd(d.__podPipCmd);
    }
  });

  // Cập nhật nhẹ trạng thái có video khi trang phát hoặc tải video động (SPA như YouTube/Facebook)
  document.addEventListener('play', function() { reportVideoPresence(false); }, true);
  document.addEventListener('loadedmetadata', function() { reportVideoPresence(false); }, true);
  setTimeout(function() { reportVideoPresence(false); }, 1200);
})();
"""


def compute_pip_geometry(
    video_width: int,
    video_height: int,
    screen_w: int = 1920,
    screen_h: int = 1080,
    default_width: int = 480,
) -> tuple[int, int, int, int]:
    """Tính kích thước & tọa độ (w, h, x, y) tối ưu góc dưới-phải màn hình cho cửa sổ nổi PiP."""
    vw = max(1, int(video_width or 16))
    vh = max(1, int(video_height or 9))
    ratio = vw / vh
    ratio = max(0.5, min(2.4, ratio))

    w = max(320, min(640, int(default_width)))
    h = int(round(w / ratio))
    if h > 420:
        h = 420
        w = max(260, int(round(h * ratio)))
    elif h < 200:
        h = 200
        w = min(640, int(round(h * ratio)))

    # Cộng thêm 32px cho thanh điều khiển PiP siêu gọn phía trên
    total_h = h + 32
    margin = 24
    x = max(12, int(screen_w) - w - margin)
    y = max(36, int(screen_h) - total_h - margin - 32)
    return w, total_h, x, y
