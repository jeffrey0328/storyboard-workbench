/* 手机竖屏：分镜页。只有看、试听、写意见、标状态；时间线只看不改，镜头卡片横向轮播，点卡片展开状态与意见 */
(function () {
'use strict';
const P = window.PROTO, E = window.E, D = P.total;
const $ = id => document.getElementById(id);
const pct = t => (t / D * 100) + '%';
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 48% 38%),hsl(' + ((h + 40) % 360) + ' 38% 14%))';
const MARKS = ['待改', '已改', '通过'];
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
let lastCur = 0, settle = 0;
E.mOpen = 0; E.mDraft = {};

window.mStatus = () => {
  if (!E.edit) return;
  $('m-title').textContent = E.edit.title;
  const st = $('m-status'); st.textContent = E.status; st.className = 'st s-' + E.status;
};

/* ---------- 时间线：和电脑一样的五条轨道，放不下就左右滑动；靠近播放线时拖的是播放位置 ---------- */
function track(cls) { const t = document.createElement('div'); t.className = 'mtk ' + cls; $('m-tlin').appendChild(t); return t; }
function blk(parent, cls, s, e, text, fn) {
  const b = document.createElement('button'); b.className = 'mblk ' + cls; b.style.left = pct(s); b.style.width = 'calc(' + pct(e - s) + ' - 2px)';
  b.textContent = text; if (fn) b.onclick = fn; parent.appendChild(b); return b;
}
const shotAt = t => E.shots.find(x => t >= x.s && t < x.e);
function scrub(head) {
  let on = false;
  const timeAt = x => { const r = $('m-tlin').getBoundingClientRect(); return Math.max(0, Math.min(D - 0.01, (x - r.left) / r.width * D)); };
  head.addEventListener('pointerdown', e => { on = true; head.setPointerCapture(e.pointerId); head.classList.add('drag'); e.preventDefault(); });
  head.addEventListener('pointermove', e => {
    if (!on) return;
    const t = timeAt(e.clientX); E.seek(t); const s = shotAt(t);
    if (s && s.id !== E.sel) select(s.id, true);
  });
  const end = () => { on = false; head.classList.remove('drag'); };
  head.addEventListener('pointerup', end); head.addEventListener('pointercancel', end);
}
function timeline() {
  $('m-tlin').innerHTML = '';
  const rl = track('rl'), sh = track('sh'), cd = track('cd'), sf = track('sf'), ct = track('ct'), sb = track('sb');
  for (let t = 0; t <= D; t += 5) { const d = document.createElement('div'); d.className = 'mtick'; d.style.left = pct(t); d.textContent = t + 's'; rl.appendChild(d); }
  E.shots.forEach((s, i) => {
    const b = blk(sh, (s.pip ? 'pip' : 'speak') + (s.mark ? ' m-' + s.mark : ''), s.s, s.e, (i + 1) + ' ' + s.title, () => { E.seek(s.s); select(s.id, true); });
    b.dataset.uid = s.id; b.setAttribute('aria-label', '跳到镜头 ' + (i + 1));
    blk(sb, 'sub', s.s, s.e, s.sub, () => { E.seek(s.s); select(s.id, true); });
  });
  P.cards.forEach(c => blk(cd, 'card', c.s, c.e, c.t, () => E.seek(c.s)));
  P.sfx.forEach(x => {
    const b = document.createElement('button'); b.className = 'mmk'; b.style.left = pct(x.t); b.textContent = '▶'; b.setAttribute('aria-label', '试听' + P.sfxName[x.k]);
    b.onclick = () => window.beep(x.k); sf.appendChild(b);
  });
  P.cuts.forEach(c => { const d = document.createElement('div'); d.className = 'mcut'; d.style.left = pct(c.t); d.style.width = pct(c.d); ct.appendChild(d); });
  const h = document.createElement('div'); h.className = 'm-head'; h.dataset.head = '1'; h.setAttribute('aria-label', '播放位置线，按住左右拖动'); $('m-tlin').appendChild(h); scrub(h);
}
function showInTimeline(s) {
  const sc = $('m-tlscroll'), w = $('m-tlin').offsetWidth, x = s.s / D * w, wd = (s.e - s.s) / D * w;
  if (x < sc.scrollLeft + 4 || x + wd > sc.scrollLeft + sc.clientWidth - 4) sc.scrollTo({ left: Math.max(0, x - 12), behavior: 'smooth' });
}
/* 鼠标在窄屏预览里按住时间线空白处或镜头块拖动 = 平移（触摸走自带滑动） */
(function () {
  const sc = $('m-tlscroll'); let down = false, moved = false, x0 = 0, l0 = 0;
  sc.addEventListener('pointerdown', e => { if (e.pointerType !== 'mouse' || e.button !== 0 || e.target.closest('.m-head')) return; down = true; moved = false; x0 = e.clientX; l0 = sc.scrollLeft; });
  sc.addEventListener('pointermove', e => {
    if (!down) return; const dx = (e.clientX - x0) / window.scaleK();
    if (!moved && Math.abs(dx) > 4) { moved = true; sc.setPointerCapture(e.pointerId); }
    if (moved) sc.scrollLeft = l0 - dx;
  });
  const end = () => { down = false; };
  sc.addEventListener('pointerup', end); sc.addEventListener('pointercancel', end);
  sc.addEventListener('click', e => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
})();

/* ---------- 选中某一镜：卡片居中、时间线高亮 ---------- */
function centerCard(uid, smooth) {
  const el = document.querySelector('.mc[data-uid="' + uid + '"]'), box = $('m-list'); if (!el) return;
  const b = box.getBoundingClientRect(), r = el.getBoundingClientRect();
  box.scrollTo({ left: box.scrollLeft + ((r.left + r.width / 2) - (b.left + b.width / 2)) / window.scaleK(), behavior: smooth ? 'smooth' : 'auto' });
}
function select(uid, scroll) {
  E.sel = uid;
  document.querySelectorAll('.mc').forEach(c => c.classList.toggle('sel', +c.dataset.uid === uid));
  document.querySelectorAll('.mblk[data-uid]').forEach(b => b.classList.toggle('hl', +b.dataset.uid === uid));
  if (scroll) { centerCard(uid, true); showInTimeline(E.shots.find(s => s.id === uid)); }
}

/* ---------- 镜头卡片：默认只有标题、时间、画面、音效、字幕；点一下展开状态与意见 ---------- */
function toggle(uid, el) {
  E.mOpen = E.mOpen === uid ? 0 : uid;
  document.querySelectorAll('.mc').forEach(c => { const o = +c.dataset.uid === E.mOpen; c.classList.toggle('open', o); c.querySelector('.mc-toggle').setAttribute('aria-expanded', o); });
}
window.renderMEdit = () => {
  window.mStatus(); timeline();
  const box = $('m-list'); box.innerHTML = '';
  if (!E.shots.some(s => s.id === E.sel)) E.sel = E.shots[0].id;
  E.shots.forEach((s, i) => {
    const sfxHere = P.sfx.filter(x => x.t >= s.s && x.t < s.e + 0.2);
    const el = document.createElement('article'); el.className = 'mc' + (E.fresh === s.id ? ' new' : '') + (E.mOpen === s.id ? ' open' : ''); el.dataset.uid = s.id;
    el.innerHTML = '<div class="mc-frame" style="background:' + cover(s.hue) + '"><div class="mc-art' + (s.pip ? ' pip' : '') + '"></div><span class="mc-form' + (s.pip ? ' pip' : '') + '">' + s.form + '</span><span class="mc-no">' + (i + 1) + '</span></div>' +
      '<div class="mc-body"><div class="mc-head"><h3>' + s.title + '</h3><span class="mc-time">' + s.s.toFixed(1) + '–' + s.e.toFixed(1) + ' 秒</span></div>' +
      (sfxHere.length ? '<div class="mc-sfx">' + sfxHere.map(x => '<button class="sfx" data-k="' + x.k + '">▶ ' + x.t.toFixed(1) + 's ' + P.sfxName[x.k] + '</button>').join('') + '</div>' : '') +
      '<p class="mc-sub">' + s.sub + '</p>' +
      '<button class="mc-toggle" aria-expanded="' + (E.mOpen === s.id) + '" aria-label="展开或收起镜头状态与意见">状态与意见<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg></button>' +
      '<div class="mc-more"><div class="mc-moreinner">' +
      '<div class="mc-marks">' + MARKS.map(m => '<button class="' + m + (s.mark === m ? ' on' : '') + '" data-mark="' + m + '">' + m + '</button>').join('') + '</div>' +
      '<div class="notes">' + (E.notes[s.id] || []).map(window.noteHtml).join('') + '</div>' +
      '<div class="mc-comp"><input aria-label="给镜头 ' + (i + 1) + ' 写意见" placeholder="给这一镜写意见" value="' + esc(E.mDraft[s.id] || '') + '"><button class="btn mc-send">发送</button></div>' +
      '</div></div></div>';
    el.addEventListener('click', ev => {
      if (ev.target.closest('.mc-more') || ev.target.closest('.sfx')) return;
      select(s.id, true); E.seek(s.s); toggle(s.id, el);
    });
    el.querySelectorAll('[data-mark]').forEach(b => b.onclick = () => {
      s.mark = s.mark === b.dataset.mark ? '' : b.dataset.mark; E.render();
      window.toast(s.mark ? '镜头 ' + (i + 1) + ' 标为“' + s.mark + '”' : '已取消标记');
    });
    el.querySelectorAll('.reply button').forEach(b => b.onclick = () => {
      const v = b.previousElementSibling.value.trim(); if (!v) return window.toast('先写下回答');
      const n = E.notes[s.id][+b.dataset.k]; n.reply = v; n.state = '待处理'; E.render(); window.toast('已回答，变回“待处理”');
    });
    const inp = el.querySelector('.mc-comp input');
    inp.addEventListener('input', () => { E.mDraft[s.id] = inp.value; });
    const send = () => {
      const v = inp.value.trim(); if (!v) return window.toast('先写下意见');
      (E.notes[s.id] = E.notes[s.id] || []).push({ who: window.me(), text: v, state: '待处理' }); E.mDraft[s.id] = '';
      E.render(); window.toast('意见已发送，状态是“待处理”');
    };
    el.querySelector('.mc-send').onclick = send;
    inp.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });
    box.appendChild(el);
  });
  E.fresh = 0; select(E.sel, false); centerCard(E.sel, false);
};

/* 滑到（或用鼠标拖到）哪一镜，就切到哪一镜：播放位置跳到该镜开头，时间线高亮跟着变 */
$('m-list').addEventListener('scroll', () => {
  clearTimeout(settle);
  settle = setTimeout(() => {
    const box = $('m-list'), b = box.getBoundingClientRect(), mid = b.left + b.width / 2; let best = null, bd = 1e9;
    box.querySelectorAll('.mc').forEach(c => { const r = c.getBoundingClientRect(), d = Math.abs(r.left + r.width / 2 - mid); if (d < bd) { bd = d; best = c; } });
    if (!best || +best.dataset.uid === E.sel) return;
    const uid = +best.dataset.uid, s = E.shots.find(x => x.id === uid);
    select(uid, false); E.seek(s.s); showInTimeline(s);
  }, 110);
});
window.dragCarousel($('m-list'), '.mc');

$('m-vplay').onclick = () => { E.playing = !E.playing; $('m-vplay').textContent = E.playing ? '❚❚' : '▶'; };
$('m-back').onclick = () => window.goBack();
$('m-tlscroll').addEventListener('click', e => {
  if (e.target.closest('button,.m-head')) return;
  const r = $('m-tlin').getBoundingClientRect(), t = (e.clientX - r.left) / r.width * D;
  if (t < 0 || t > D) return;
  E.seek(t); const s = shotAt(t); if (s) select(s.id, true);
});

window.mTick = () => {
  if (!window.isNarrow() || !E.edit) return;
  $('m-vtime').textContent = E.t.toFixed(1) + ' / ' + D + ' 秒';
  const cur = shotAt(E.t);
  document.querySelectorAll('.mc').forEach(c => c.classList.toggle('cur', !!cur && +c.dataset.uid === cur.id));
  if (E.playing) {
    const sc = $('m-tlscroll'), hx = E.t / D * $('m-tlin').offsetWidth;
    if (hx < sc.scrollLeft + 10 || hx > sc.scrollLeft + sc.clientWidth - 30) sc.scrollLeft = Math.max(0, hx - sc.clientWidth * 0.3);
    if (cur && cur.id !== lastCur) { lastCur = cur.id; select(cur.id, true); }
  }
};
})();
