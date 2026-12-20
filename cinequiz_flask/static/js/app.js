/* Remember — comportamento do site. Quiz, chat e menu de acessibilidade vêm do Remember original (preservados). */
(() => {
  'use strict';
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const csrf = () => document.querySelector('meta[name="csrf-token"]')?.content || '';
  const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('a11y-reduce-motion');
  const cfg = window.CINE_CONFIG || {};
  const FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),textarea:not([disabled]),iframe,[tabindex]:not([tabindex="-1"])';
  const trailerModal = $('#trailerModal'); const sideMenu = null;

  const toastEl = $('#toast'); let toastTimer;
  function toast(message) {
    if (!toastEl) return;
    clearTimeout(toastTimer); toastEl.textContent = '';
    window.setTimeout(() => { toastEl.textContent = message; toastEl.classList.add('show'); }, 30);
    toastTimer = setTimeout(() => toastEl.classList.remove('show'), 3200);
  }
  async function post(url, body) {
    const res = await fetch(url, { method: 'POST', headers: { 'X-Requested-With': 'fetch', 'X-CSRF-Token': csrf() }, body: new URLSearchParams(body || {}) });
    let data = {}; try { data = await res.json(); } catch { /* resposta sem JSON */ }
    return { status: res.status, data };
  }

  const splash = $('#rememberSplash');
  if (splash) {
    let seen = false; try { seen = !!sessionStorage.getItem('rememberSeen'); } catch { /* armazenamento bloqueado (ex.: visualizador embutido) */ }
    if (seen || reducedMotion()) splash.remove();
    else window.setTimeout(() => { splash.classList.add('leaving'); try { sessionStorage.setItem('rememberSeen', '1'); } catch { /* ignora */ } window.setTimeout(() => splash.remove(), 650); }, 1200);
  }

  // ------------------------------------------------------------ gerenciador de janelas (foco preso, Esc, retorno do foco)
  const stack = [];
  function visibleFocusables(root) { return $$(FOCUSABLE, root).filter(el => el.offsetParent !== null || el === document.activeElement); }
  function openModal(el, { trigger, focus } = {}) {
    if (!el) return;
    el.classList.add('open'); el.setAttribute('aria-hidden', 'false');
    document.body.classList.add('modal-open');
    stack.push({ el, trigger: trigger || document.activeElement });
    window.requestAnimationFrame(() => {
      const target = (typeof focus === 'string' ? $(focus, el) : focus) || visibleFocusables(el).find(n => !n.matches('.modal-close')) || visibleFocusables(el)[0];
      target?.focus();
    });
  }
  function closeModal(el, restore = true) {
    if (!el || !el.classList.contains('open')) return;
    el.classList.remove('open'); el.setAttribute('aria-hidden', 'true');
    const i = stack.findIndex(m => m.el === el);
    const entry = i >= 0 ? stack.splice(i, 1)[0] : null;
    if (!stack.length) document.body.classList.remove('modal-open');
    if (el === trailerModal) { const f = $('#trailerFrame'); if (f) f.src = ''; }
    if (restore && entry?.trigger && document.contains(entry.trigger)) entry.trigger.focus();
  }
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      const top = stack[stack.length - 1];
      if (top) { e.preventDefault(); closeModal(top.el); return; }
      if (panel && !panel.hidden) { closePanel(true); return; }
      if (sideMenu?.classList.contains('open')) { setMenu(false, true); }
    }
    if (e.key === 'Tab' && stack.length) {
      const top = stack[stack.length - 1].el;
      const items = visibleFocusables(top);
      if (!items.length) return;
      const first = items[0], last = items[items.length - 1];
      if (e.shiftKey && (document.activeElement === first || !top.contains(document.activeElement))) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && (document.activeElement === last || !top.contains(document.activeElement))) { e.preventDefault(); first.focus(); }
    }
  });


  // ------------------------------------------------------------ painel de acessibilidade
  const panel = $('#a11yPanel'); const panelBtn = $('#a11yToggle');
  const SIZES = [100, 110, 125, 140];
  const root = document.documentElement;
  let prefs = {}; try { prefs = JSON.parse(localStorage.getItem('rememberA11y') || '{}'); } catch { prefs = {}; }
  const savePrefs = () => { try { localStorage.setItem('rememberA11y', JSON.stringify(prefs)); } catch { /* armazenamento indisponível */ } };
  function applyPrefs() {
    root.classList.toggle('a11y-contrast', !!prefs.contrast);
    root.classList.toggle('a11y-links', !!prefs.links);
    root.classList.toggle('a11y-reduce-motion', !!prefs.motion);
    if (prefs.size) root.dataset.textSize = prefs.size; else delete root.dataset.textSize;
    $$('[data-a11y]').forEach(b => b.setAttribute('aria-pressed', !!prefs[b.dataset.a11y]));
    const out = $('#a11ySizeValue'); if (out) out.textContent = `${SIZES[prefs.size || 0]}%`;
  }
  function closePanel(restore) { if (!panel) return; panel.hidden = true; panelBtn?.setAttribute('aria-expanded', 'false'); if (restore) panelBtn?.focus(); }
  panelBtn?.addEventListener('click', () => { const open = panel.hidden; panel.hidden = !open; panelBtn.setAttribute('aria-expanded', open); if (open) $('button', panel)?.focus(); });
  document.addEventListener('click', e => { if (panel && !panel.hidden && !e.target.closest('.a11y-wrap')) closePanel(false); });
  panel?.addEventListener('focusout', e => { if (!panel.hidden && e.relatedTarget && !e.relatedTarget.closest('.a11y-wrap')) closePanel(false); });
  $$('[data-a11y]').forEach(b => b.addEventListener('click', () => { prefs[b.dataset.a11y] = !prefs[b.dataset.a11y]; savePrefs(); applyPrefs(); }));
  $$('[data-a11y-size]').forEach(b => b.addEventListener('click', () => {
    const next = Math.min(3, Math.max(0, (prefs.size || 0) + (b.dataset.a11ySize === 'up' ? 1 : -1)));
    prefs.size = next; savePrefs(); applyPrefs();
  }));
  $('#a11yReset')?.addEventListener('click', () => { prefs = {}; savePrefs(); applyPrefs(); toast('Opções de acessibilidade restauradas.'); });
  applyPrefs();


  // ------------------------------------------------------------ navegação, menu do perfil, mensagens
  const navBtn = $('#mobileMenu'), nav = $('#menuPrincipal');
  navBtn?.addEventListener('click', () => { const open = !nav.classList.contains('open'); nav.classList.toggle('open', open); navBtn.setAttribute('aria-expanded', open); });
  const pBtn = $('#profileBtn'), pDrop = $('#profileDrop');
  const closeProfile = () => { if (pDrop) { pDrop.hidden = true; pBtn?.setAttribute('aria-expanded', 'false'); } };
  pBtn?.addEventListener('click', () => { const open = pDrop.hidden; pDrop.hidden = !open; pBtn.setAttribute('aria-expanded', open); if (open) $('a,button', pDrop)?.focus(); });
  document.addEventListener('click', e => { if (pDrop && !e.target.closest('.profile-menu')) closeProfile(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { closeProfile(); nav?.classList.remove('open'); } });
  $$('[data-dismiss-flash]').forEach(b => b.addEventListener('click', () => b.closest('.flash')?.remove()));
  document.addEventListener('submit', e => { const f = e.target.closest('form[data-confirm]'); if (f && !window.confirm(f.dataset.confirm)) e.preventDefault(); });

  // ------------------------------------------------------------ carrosséis horizontais
  $$('[data-scroll]').forEach(b => b.addEventListener('click', () => {
    const rail = document.getElementById(b.dataset.target); if (!rail) return;
    rail.scrollBy({ left: Number(b.dataset.scroll) * rail.clientWidth * 0.85, behavior: reducedMotion() ? 'auto' : 'smooth' });
  }));

  // ------------------------------------------------------------ busca com sugestões
  const sInput = $('#searchInput'), sList = $('#searchResults'); let sTimer, sSeq = 0;
  if (sInput && sList && cfg.searchUrl) {
    const hide = () => { sList.hidden = true; sList.textContent = ''; };
    sInput.addEventListener('input', () => {
      clearTimeout(sTimer); const q = sInput.value.trim(); if (q.length < 2) { hide(); return; }
      sTimer = setTimeout(async () => {
        const seq = ++sSeq;
        try {
          const res = await fetch(`${cfg.searchUrl}?q=${encodeURIComponent(q)}`); const data = await res.json(); if (seq !== sSeq) return;
          sList.textContent = '';
          data.results.forEach(r => {
            const li = document.createElement('li'); li.setAttribute('role', 'option');
            const a = document.createElement('a'); a.href = r.url;
            if (r.cover) { const img = document.createElement('img'); img.src = r.cover; img.alt = ''; img.onerror = () => img.remove(); a.append(img); }
            const box = document.createElement('span'); const t = document.createElement('b'); t.textContent = r.title; const s = document.createElement('small'); s.textContent = ` ${r.year} · ${r.type}`;
            box.append(t, s); a.append(box); li.append(a); sList.append(li);
          });
          sList.hidden = !data.results.length;
        } catch { hide(); }
      }, 220);
    });
    document.addEventListener('click', e => { if (!e.target.closest('#busca')) hide(); });
    sInput.addEventListener('keydown', e => { if (e.key === 'Escape') hide(); if (e.key === 'ArrowDown') $('a', sList)?.focus(); });
  }

  // ------------------------------------------------------------ minha lista / curtir (sincroniza todos os botões do título)
  function needLogin() {
    if (!cfg.loggedIn) { window.location.href = cfg.loginUrl; return true; }
    if (!cfg.hasProfile) { window.location.href = '/perfis'; return true; }
    return false;
  }
  const listState = {};      // cid -> está na lista? (mantém o botão do destaque em dia ao trocar de slide)
  function setToggle(b, active, kind) {
    b.setAttribute('aria-pressed', active); b.classList.toggle('on', active);
    const icon = $('span[aria-hidden]', b); if (icon) icon.textContent = kind === 'list' ? (active ? '✓' : '+') : (active ? '♥' : '♡');
    const lbl = $('.lbl', b); if (lbl && b.dataset.labelOn) lbl.textContent = active ? b.dataset.labelOn : b.dataset.labelOff;
  }
  document.addEventListener('click', async e => {
    const btn = e.target.closest('[data-toggle]'); if (!btn) return;
    e.preventDefault(); if (needLogin()) return;
    const kind = btn.dataset.toggle, cid = btn.dataset.cid;
    const { status, data } = await post(`/${kind === 'list' ? 'lista' : 'curtir'}/${cid}`);
    if (!data.ok) { toast(data.message || 'Não foi possível salvar agora.'); return; }
    if (kind === 'list') listState[cid] = data.active;
    $$(`[data-toggle="${kind}"][data-cid="${cid}"]`).forEach(b => setToggle(b, data.active, kind));
    toast(kind === 'list' ? (data.active ? 'Adicionado à sua lista.' : 'Removido da sua lista.') : (data.active ? 'Você curtiu este título.' : 'Curtida removida.'));
  });
  $$('[data-rate]').forEach(sel => sel.addEventListener('change', async () => {
    if (sel.value === '' || needLogin()) return;
    const box = sel.closest('[data-rate-cid]'); const { data } = await post(`/avaliar/${box.dataset.rateCid}`, { rating: sel.value });
    if (data.ok) { $('[data-rate-avg]', box).textContent = `Média dos perfis: ★ ${data.rating} (${data.count})`; toast('Sua avaliação foi salva.'); } else toast(data.message || 'Não foi possível avaliar.');
  }));
  $$('[data-share]').forEach(b => b.addEventListener('click', async () => {
    const data = { title: b.dataset.title, text: `Assista a ${b.dataset.title} no Remember`, url: b.dataset.url };
    try { if (navigator.share) { await navigator.share(data); return; } await navigator.clipboard.writeText(data.url); toast('Link copiado para a área de transferência.'); }
    catch { toast('Copie o link na barra de endereços do navegador.'); }
  }));

  // ------------------------------------------------------------ horários no fuso de quem está vendo (o banco guarda UTC)
  $$('time[data-local]').forEach(t => {
    const d = new Date(t.getAttribute('datetime')); if (Number.isNaN(d.getTime())) return;
    t.textContent = t.dataset.local === 'date' ? d.toLocaleDateString('pt-BR') : d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
    t.title = d.toISOString();
  });

  // ------------------------------------------------------------ trailer (janela)
  if (trailerModal) {
    const frame = $('#trailerFrame');
    $$('[data-trailer]').forEach(b => b.addEventListener('click', () => {
      frame.src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(b.dataset.trailer)}?autoplay=1&rel=0`;
      $('#youtubeFallback').href = `https://www.youtube.com/watch?v=${encodeURIComponent(b.dataset.trailer)}`; frame.title = `Trailer de ${b.dataset.title}`;
      openModal(trailerModal, { trigger: b, focus: '[data-close-trailer]' });   // foco no botão Fechar: o iframe do YouTube engole a tecla Esc
    }));
    $('[data-close-trailer]')?.addEventListener('click', () => closeModal(trailerModal));
    trailerModal.addEventListener('click', e => { if (e.target === trailerModal) closeModal(trailerModal); });
  }

  // ------------------------------------------------------------ destaque (carrossel com pausa)
  const hero = $('#hero');
  if (hero) {
    const slides = JSON.parse(hero.dataset.slides || '[]'); let i = 0, paused = false, timer;
    const dots = $('#heroDots'), bg = $('#heroBg');
    slides.forEach((s, n) => { const d = document.createElement('button'); d.type = 'button'; d.className = 'carousel-dot'; d.setAttribute('aria-label', `Destaque ${n + 1}: ${s.title}`); d.addEventListener('click', () => show(n)); dots.append(d); });
    function show(n) {
      i = (n + slides.length) % slides.length; const s = slides[i];
      bg.classList.add('fade');
      window.setTimeout(() => { bg.style.setProperty('--img', s.image ? `url("${s.image}")` : 'none'); bg.style.setProperty('--hue', s.hue ?? 215); bg.classList.remove('fade'); }, reducedMotion() ? 0 : 250);
      $('#heroTitle').textContent = s.title; $('#heroKicker').textContent = s.kicker || ''; $('#heroDescription').textContent = s.description || '';
      const meta = $('#heroMeta'); meta.textContent = '';
      [s.year, s.genre].filter(Boolean).forEach(t => { const sp = document.createElement('span'); sp.textContent = t; meta.append(sp); });
      if (s.age) { const a = document.createElement('span'); a.className = `age-tag age-${s.age}`; a.textContent = s.age; meta.append(a); }
      if (s.rating) { const r = document.createElement('span'); r.className = 'star'; r.textContent = `★ ${s.rating}`; meta.append(r); }
      const play = $('#heroPlay'); play.href = s.play_url || '#'; play.hidden = !s.play_url;
      const tr = $('#heroTrailer'); tr.dataset.trailer = s.trailer || ''; tr.dataset.title = s.title; tr.hidden = !!s.play_url || !s.trailer;
      const info = $('#heroInfo'); info.href = s.url || '#'; info.hidden = !s.url || s.url === '#';
      const lb = $('#heroList'); lb.dataset.cid = s.cid || ''; lb.hidden = !s.cid; setToggle(lb, listState[s.cid] ?? !!s.in_list, 'list');
      $$('.carousel-dot', dots).forEach((d, n) => { d.classList.toggle('active', n === i); d.setAttribute('aria-current', n === i); });
    }
    const tick = () => { clearTimeout(timer); if (!paused && slides.length > 1 && !reducedMotion()) timer = setTimeout(() => { show(i + 1); tick(); }, 8000); };
    $('#heroPrev').addEventListener('click', () => { show(i - 1); tick(); }); $('#heroNext').addEventListener('click', () => { show(i + 1); tick(); });
    $('#heroPause').addEventListener('click', e => { paused = !paused; e.currentTarget.setAttribute('aria-pressed', paused); e.currentTarget.setAttribute('aria-label', paused ? 'Retomar rotação' : 'Pausar rotação dos destaques'); tick(); });
    hero.addEventListener('mouseenter', () => { clearTimeout(timer); }); hero.addEventListener('mouseleave', tick); hero.addEventListener('focusin', () => clearTimeout(timer));
    const first = slides[0]; if (first) { $$('.carousel-dot', dots)[0]?.classList.add('active'); }
    if (slides.length < 2) { $('#heroPrev').hidden = $('#heroNext').hidden = $('#heroPause').hidden = true; }
    tick();
  }

  // ------------------------------------------------------------ quiz
  const quizCard = $('#quizCard');
  if (quizCard) {
    const questions = JSON.parse(quizCard.dataset.questions || '[]'); let index = 0; const answers = new Array(questions.length).fill(null);
    const legend = $('#questionText'); const list = $('#answerList'); const next = $('#quizNext'); const back = $('#quizBack'); const err = $('#quizError');
    const result = $('#resultModal'); const bar = $('#quizProgress');
    function progress(done) {
      const pct = Math.round((done ? questions.length : index) / questions.length * 100);
      $('#quizProgressBar').style.width = `${pct}%`; $('#progressPercent').textContent = `${pct}%`; bar.setAttribute('aria-valuenow', pct);
    }
    function render(moveFocus) {
      const q = questions[index]; err.hidden = true;
      $('#questionNumber').innerHTML = `${String(index + 1).padStart(2, '0')} <span>/ ${String(questions.length).padStart(2, '0')}</span>`;
      $('#questionCounter').textContent = `Pergunta ${index + 1} de ${questions.length}`;
      legend.textContent = q.q; list.textContent = ''; progress(false);
      q.options.forEach((option, i) => {
        const label = document.createElement('label'); label.className = 'answer-option' + (answers[index] === i ? ' chosen' : '');
        const input = document.createElement('input'); input.type = 'radio'; input.name = 'answer'; input.value = i; input.checked = answers[index] === i;
        input.addEventListener('change', () => { answers[index] = i; err.hidden = true; $$('.answer-option', list).forEach((l, j) => l.classList.toggle('chosen', j === i)); });
        const letter = document.createElement('span'); letter.textContent = String.fromCharCode(65 + i); letter.setAttribute('aria-hidden', 'true');
        label.append(input, letter, document.createTextNode(' ' + option)); list.append(label);
      });
      back.disabled = index === 0;
      next.textContent = index === questions.length - 1 ? 'Finalizar quiz' : 'Próxima pergunta →';
      if (moveFocus) legend.focus();
    }
    back.addEventListener('click', () => { if (index > 0) { index--; render(true); } });
    quizCard.addEventListener('submit', async e => {
      e.preventDefault();
      if (answers[index] === null) { err.textContent = 'Escolha uma resposta antes de continuar.'; err.hidden = false; $('input', list)?.focus(); return; }
      if (index < questions.length - 1) { index++; render(true); return; }
      next.disabled = true; next.setAttribute('aria-busy', 'true');
      try {
        const res = await fetch(quizCard.dataset.resultUrl, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'fetch', 'X-CSRF-Token': csrf() }, body: JSON.stringify({ answers }) });
        const data = await res.json(); if (!data.ok) throw new Error();
        $('#resultScore').textContent = data.score; $('#resultTotal').textContent = data.total;
        const all = data.score === data.total;
        $('#resultMessage').textContent = (all ? 'Memória de cinéfilo! Você acertou todas.' : data.score >= 3 ? 'Mandou bem! Você lembra bastante dessas histórias.' : 'Continue explorando o catálogo e tente outra vez.') + (data.saved ? ' Resultado salvo no seu perfil.' : ' Entre na conta para salvar esse resultado.');
        const review = $('#resultReview'); review.textContent = '';
        data.review.forEach(r => {
          const li = document.createElement('li'); const v = document.createElement('span'); v.className = 'verdict'; v.textContent = r.right ? '✓ Certo — ' : '✗ Errado — ';
          li.append(v, document.createTextNode(r.question + ' '));
          if (!r.right) { const detail = document.createElement('div'); detail.textContent = `Sua resposta: ${r.chosen ?? 'sem resposta'}. Resposta certa: ${r.correct}.`; li.append(detail); }
          review.append(li);
        });
        progress(true); openModal(result, { trigger: next, focus: '.modal-close' });
      } catch { err.textContent = 'Não foi possível calcular o resultado agora. Tente de novo.'; err.hidden = false; }
      finally { next.disabled = false; next.removeAttribute('aria-busy'); }
    });
    $('[data-close-result]')?.addEventListener('click', () => closeModal(result));
    $('#retryQuiz')?.addEventListener('click', () => { answers.fill(null); index = 0; closeModal(result, false); render(true); });
    render(false);
  }

  // ------------------------------------------------------------ chat (atualiza a cada poucos segundos, sem recarregar)
  const chat = $('#conversa'); const log = $('#messagesList');
  if (chat && log) {
    const seen = new Set($$('.message', log).map(() => 0)); let lastId = Number(chat.dataset.lastId || 0); const status = $('#chatStatus');
    const nearBottom = () => log.scrollHeight - log.scrollTop - log.clientHeight < 80;
    log.scrollTop = log.scrollHeight;
    function addMessage(m) {
      if (m.id <= lastId && seen.has(m.id)) return; seen.add(m.id); lastId = Math.max(lastId, m.id);
      $('#chatEmpty')?.remove();
      const stick = nearBottom();
      const art = document.createElement('article'); art.className = 'message';
      const av = document.createElement('span'); av.className = 'message-avatar'; av.setAttribute('aria-hidden', 'true'); av.textContent = m.initial;
      const box = document.createElement('div'); const b = document.createElement('b'); b.textContent = m.name;
      const small = document.createElement('small'); small.textContent = ' ' + m.created_at; const p = document.createElement('p'); p.textContent = m.body;
      box.append(b, small, p); art.append(av, box); log.append(art);
      if (stick) log.scrollTop = log.scrollHeight;
    }
    async function poll() {
      if (document.hidden) return;
      try {
        const res = await fetch(`${chat.dataset.messagesUrl}?after=${lastId}`, { headers: { 'X-Requested-With': 'fetch' } });
        const data = await res.json(); data.messages.forEach(addMessage); if (status) status.textContent = 'Conectado';
      } catch { if (status) status.textContent = 'Sem conexão — tentando novamente'; }
    }
    setInterval(poll, 4000); document.addEventListener('visibilitychange', poll);
    const form = $('#chatForm');
    form?.addEventListener('submit', async e => {
      const input = $('#chatInput'); if (!cfg.loggedIn || !input || !input.value.trim()) return;
      e.preventDefault();
      try {
        const res = await fetch(chat.dataset.sendUrl, { method: 'POST', headers: { 'X-Requested-With': 'fetch', 'X-CSRF-Token': csrf() }, body: new URLSearchParams({ message: input.value }) });
        const data = await res.json(); if (!data.ok) throw new Error(data.message);
        addMessage(data.message); log.scrollTop = log.scrollHeight; input.value = ''; input.focus(); if (status) status.textContent = 'Conectado';
      } catch (err2) { if (status) status.textContent = 'Mensagem não enviada'; toast(err2?.message || 'Não foi possível enviar agora. Tente de novo.'); }
    });
  }
})();
