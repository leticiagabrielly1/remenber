/* Player do Remember: MP4/WebM/HLS, qualidades reais cadastradas, áudio, legendas, velocidade, progresso e próximo episódio. */
(() => {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const root = $('#player'); if (!root) return;
  const cfg = JSON.parse(root.dataset.config);
  const video = $('#video'), csrf = document.querySelector('meta[name="csrf-token"]')?.content || '';
  const store = { get: k => { try { return localStorage.getItem('rp_' + k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem('rp_' + k, v); } catch { /* sem armazenamento */ } } };
  const RANK = { '480p': 480, '720p': 720, '1080p': 1080, '1440p': 1440, '4K': 2160, 'original': 0 };
  const fmt = s => { s = Math.max(0, Math.floor(s || 0)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = String(s % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`; };
  const status = $('#pStatus'); let statusTimer;
  function say(msg) { status.textContent = msg; status.classList.add('show'); clearTimeout(statusTimer); statusTimer = setTimeout(() => status.classList.remove('show'), 2200); }

  // ---------- fontes: áudio -> qualidades
  const audioKey = s => `${s.audio_lang}|${s.audio_type}`;
  const audios = [...new Map(cfg.sources.map(s => [audioKey(s), s])).values()];
  let audio = store.get('audio'); if (!audios.some(a => audioKey(a) === audio)) audio = audioKey(audios.find(a => a.audio_lang === 'pt-BR' && a.audio_type === 'original') || audios[0]);
  let hls = null, hlsLevels = [], currentSrc = null, wantAuto = true, pendingSeek = cfg.resume || 0, pendingPlay = false;
  const sourcesFor = key => cfg.sources.filter(s => audioKey(s) === key).sort((a, b) => (RANK[b.quality] || 0) - (RANK[a.quality] || 0));
  function pickSource() {
    const list = sourcesFor(audio), pref = store.get('quality');
    return list.find(s => s.quality === pref) || list[0];
  }
  function loadHlsLib() {
    return new Promise((res, rej) => { if (window.Hls) return res(); const t = document.createElement('script'); t.src = cfg.hlsScript; t.onload = res; t.onerror = rej; document.head.append(t); });
  }
  async function load(src, seek, play) {
    currentSrc = src; pendingSeek = seek || 0; pendingPlay = !!play;
    if (hls) { hls.destroy(); hls = null; hlsLevels = []; }
    if (src.format === 'hls') {
      if (video.canPlayType('application/vnd.apple.mpegurl')) video.src = src.url;
      else {
        try { await loadHlsLib(); } catch { say('Não foi possível carregar o suporte a HLS.'); return; }
        if (!window.Hls.isSupported()) { say('Este navegador não reproduz HLS.'); return; }
        hls = new window.Hls({ startPosition: pendingSeek || -1 }); hls.loadSource(src.url); hls.attachMedia(video);
        hls.on(window.Hls.Events.MANIFEST_PARSED, (_e, d) => { hlsLevels = d.levels.map((l, i) => ({ i, h: l.height })).filter(l => l.h); buildMenus(); });
        hls.on(window.Hls.Events.ERROR, (_e, d) => { if (d.fatal) say('Erro ao carregar o vídeo (HLS).'); });
      }
    } else video.src = src.url;
    buildMenus();
  }
  video.addEventListener('loadedmetadata', () => {
    if (pendingSeek > 0 && pendingSeek < video.duration - 2) { video.currentTime = pendingSeek; if (cfg.resume && pendingSeek === cfg.resume) say(`Retomando de ${fmt(pendingSeek)}`); }
    pendingSeek = 0; if (pendingPlay) { video.play().catch(() => {}); pendingPlay = false; }
    applySubs();
  });
  video.addEventListener('error', () => say('Não foi possível reproduzir este vídeo. Verifique o arquivo ou a URL cadastrada.'));

  // ---------- legendas
  cfg.tracks.forEach((t, i) => { const el = document.createElement('track'); el.kind = 'subtitles'; el.label = t.label; el.srclang = t.lang.slice(0, 2); el.src = t.url; el.dataset.idx = i; video.append(el); });
  let subIdx = Number(store.get('sub') ?? -1); if (!(subIdx >= 0 && subIdx < cfg.tracks.length)) subIdx = -1;
  function applySubs() { [...video.textTracks].forEach((t, i) => { t.mode = i === subIdx ? 'showing' : 'disabled'; }); }

  // ---------- menus
  const menus = { speed: $('#menu-speed'), quality: $('#menu-quality'), audio: $('#menu-audio'), subs: $('#menu-subs') };
  function fill(ul, items, onPick) {
    ul.textContent = '';
    items.forEach(it => { const li = document.createElement('li'); const b = document.createElement('button'); b.type = 'button'; b.setAttribute('role', 'menuitemradio'); b.setAttribute('aria-checked', !!it.on); b.textContent = it.label; b.addEventListener('click', () => { onPick(it); closeMenus(); }); li.append(b); ul.append(li); });
  }
  function buildMenus() {
    fill(menus.speed, [0.5, 0.75, 1, 1.25, 1.5, 2].map(v => ({ v, label: v === 1 ? 'Normal' : `${v}×`, on: video.playbackRate === v })), it => { video.playbackRate = it.v; buildMenus(); say(`Velocidade ${it.label}`); });
    if (currentSrc && currentSrc.format === 'hls' && hlsLevels.length) {
      const items = [{ i: -1, label: 'Automática', on: hls ? hls.autoLevelEnabled : true }, ...hlsLevels.sort((a, b) => b.h - a.h).map(l => ({ i: l.i, label: `${l.h}p`, on: hls && !hls.autoLevelEnabled && hls.currentLevel === l.i }))];
      fill(menus.quality, items, it => { if (hls) hls.currentLevel = it.i; buildMenus(); say(`Qualidade: ${it.label}`); });
    } else {
      const list = sourcesFor(audio);
      fill(menus.quality, list.map(s => ({ s, label: s.label + (s.format === 'hls' ? ' (HLS)' : ''), on: currentSrc && s.id === currentSrc.id })), it => {
        if (it.s.id === currentSrc.id) return; store.set('quality', it.s.quality); const t = video.currentTime, p = !video.paused; load(it.s, t, p); say(`Qualidade: ${it.label}`);
      });
    }
    fill(menus.audio, audios.map(a => ({ a, label: `${a.audio_lang} · ${a.audio_type}`, on: audioKey(a) === audio })), it => {
      if (audioKey(it.a) === audio) return; audio = audioKey(it.a); store.set('audio', audio); const t = video.currentTime, p = !video.paused; load(pickSource(), t, p); say(`Áudio: ${it.label}`);
    });
    fill(menus.subs, [{ i: -1, label: 'Desativadas', on: subIdx === -1 }, ...cfg.tracks.map((t, i) => ({ i, label: t.label, on: subIdx === i }))], it => { subIdx = it.i; store.set('sub', it.i); applySubs(); buildMenus(); say(it.i < 0 ? 'Legendas desativadas' : `Legendas: ${it.label}`); });
  }
  document.querySelectorAll('[data-menu]').forEach(b => b.addEventListener('click', e => {
    e.stopPropagation(); const ul = menus[b.dataset.menu], open = ul.hidden; closeMenus(); ul.hidden = !open; b.setAttribute('aria-expanded', open); if (open) ul.querySelector('button')?.focus();
  }));
  function closeMenus() { Object.values(menus).forEach(u => { u.hidden = true; }); document.querySelectorAll('[data-menu]').forEach(b => b.setAttribute('aria-expanded', 'false')); }
  document.addEventListener('click', closeMenus);

  // ---------- controles
  const seek = $('#pSeek'), playBtn = $('#pPlay'), overlay = $('#pOverlay'), timeEl = $('#pTime'), vol = $('#pVol'), mute = $('#pMute');
  let dragging = false;
  const toggle = () => { if (video.paused) video.play().catch(() => say('Toque em reproduzir para iniciar.')); else video.pause(); };
  playBtn.addEventListener('click', toggle); $('#pBig').addEventListener('click', toggle); video.addEventListener('click', toggle);
  video.addEventListener('play', () => { playBtn.textContent = '❚❚'; playBtn.setAttribute('aria-label', 'Pausar'); overlay.classList.add('hide'); });
  video.addEventListener('pause', () => { playBtn.textContent = '▶'; playBtn.setAttribute('aria-label', 'Reproduzir'); if (!video.ended) overlay.classList.remove('hide'); save(); });
  $('#pBack').addEventListener('click', () => { video.currentTime = Math.max(0, video.currentTime - 10); say('−10 s'); });
  $('#pFwd').addEventListener('click', () => { video.currentTime = Math.min(video.duration || 1e9, video.currentTime + 10); say('+10 s'); });
  seek.addEventListener('input', () => { dragging = true; if (video.duration) timeEl.textContent = `${fmt(seek.value / 1000 * video.duration)} / ${fmt(video.duration)}`; });
  seek.addEventListener('change', () => { if (video.duration) video.currentTime = seek.value / 1000 * video.duration; dragging = false; });
  video.addEventListener('timeupdate', () => {
    if (!dragging && video.duration) { seek.value = Math.round(video.currentTime / video.duration * 1000); timeEl.textContent = `${fmt(video.currentTime)} / ${fmt(video.duration)}`; }
    seek.setAttribute('aria-valuetext', `${fmt(video.currentTime)} de ${fmt(video.duration)}`);
    if (cfg.intro) skip.hidden = !(video.currentTime >= cfg.intro[0] && video.currentTime < cfg.intro[1]);
  });
  vol.addEventListener('input', () => { video.volume = Number(vol.value); video.muted = video.volume === 0; });
  video.addEventListener('volumechange', () => { mute.textContent = video.muted || video.volume === 0 ? '🔇' : '🔊'; vol.value = video.muted ? 0 : video.volume; store.set('vol', video.volume); });
  mute.addEventListener('click', () => { video.muted = !video.muted; });
  const savedVol = parseFloat(store.get('vol')); if (!Number.isNaN(savedVol)) video.volume = savedVol;
  const full = $('#pFull');
  full.addEventListener('click', () => { if (document.fullscreenElement) document.exitFullscreen(); else (root.requestFullscreen || root.webkitRequestFullscreen)?.call(root); });
  video.addEventListener('dblclick', () => full.click());
  let idleTimer; const wake = () => { root.classList.remove('idle'); clearTimeout(idleTimer); idleTimer = setTimeout(() => { if (!video.paused) root.classList.add('idle'); }, 3000); };
  ['mousemove', 'touchstart', 'keydown', 'focusin'].forEach(ev => root.addEventListener(ev, wake)); wake();
  document.addEventListener('keydown', e => {
    if (e.target.closest('input,select,textarea,.p-menu ul') || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.toLowerCase();
    if (k === ' ' || k === 'k') { e.preventDefault(); toggle(); } else if (k === 'arrowleft' || k === 'j') { e.preventDefault(); $('#pBack').click(); } else if (k === 'arrowright' || k === 'l') { e.preventDefault(); $('#pFwd').click(); }
    else if (k === 'arrowup') { e.preventDefault(); video.volume = Math.min(1, video.volume + 0.1); say(`Volume ${Math.round(video.volume * 100)}%`); } else if (k === 'arrowdown') { e.preventDefault(); video.volume = Math.max(0, video.volume - 0.1); say(`Volume ${Math.round(video.volume * 100)}%`); }
    else if (k === 'f') full.click(); else if (k === 'm') video.muted = !video.muted; else if (k === 'c') { subIdx = cfg.tracks.length ? (subIdx + 1 >= cfg.tracks.length ? -1 : subIdx + 1) : -1; applySubs(); buildMenus(); say(subIdx < 0 ? 'Legendas desativadas' : cfg.tracks[subIdx].label); }
  });

  // ---------- pular introdução
  const skip = $('#pSkip'); skip.addEventListener('click', () => { video.currentTime = cfg.intro[1]; skip.hidden = true; say('Introdução pulada'); });

  // ---------- progresso e visualização
  let lastSave = 0, counted = false;
  function payload() { const f = new FormData(); f.append('csrf_token', csrf); f.append('content_id', cfg.contentId); f.append('episode_id', cfg.episodeId); f.append('position', video.currentTime || 0); f.append('duration', video.duration || 0); return f; }
  function save(beacon) {
    if (!video.duration || video.currentTime < 1) return; lastSave = Date.now();
    if (beacon && navigator.sendBeacon) { navigator.sendBeacon(cfg.progressUrl, payload()); return; }
    fetch(cfg.progressUrl, { method: 'POST', body: payload(), headers: { 'X-Requested-With': 'fetch' }, keepalive: true }).catch(() => {});
  }
  video.addEventListener('playing', () => {
    if (counted) return; counted = true; const f = new FormData(); f.append('csrf_token', csrf); f.append('content_id', cfg.contentId); f.append('episode_id', cfg.episodeId);
    fetch(cfg.viewUrl, { method: 'POST', body: f, headers: { 'X-Requested-With': 'fetch' } }).catch(() => {});
  });
  video.addEventListener('timeupdate', () => { if (!video.paused && Date.now() - lastSave > 10000) save(); });
  window.addEventListener('pagehide', () => save(true)); document.addEventListener('visibilitychange', () => { if (document.hidden) save(true); });

  // ---------- próximo episódio (reprodução automática)
  const nextBox = $('#pNext'); let nextTimer;
  video.addEventListener('ended', () => {
    save(); overlay.classList.remove('hide');
    if (!cfg.next) { say('Fim da reprodução.'); return; }
    if (!cfg.next.playable) { say(`${cfg.next.label} ainda não tem vídeo.`); return; }
    let n = 8; nextBox.hidden = false; const text = $('#pNextText');
    const render = () => { text.textContent = `Próximo: ${cfg.next.label} · ${cfg.next.title} em ${n}s`; };
    render(); nextTimer = setInterval(() => { n -= 1; if (n <= 0) { clearInterval(nextTimer); window.location.href = cfg.next.url; } else render(); }, 1000);
  });
  $('#pNextGo').addEventListener('click', () => { window.location.href = cfg.next.url; });
  $('#pNextCancel').addEventListener('click', () => { clearInterval(nextTimer); nextBox.hidden = true; });
  video.addEventListener('play', () => { clearInterval(nextTimer); nextBox.hidden = true; });

  load(pickSource(), pendingSeek, false);
})();
