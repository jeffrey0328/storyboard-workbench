/* 手机竖屏：分镜页。只有看、试听、写意见、标状态；时间线只看不改；镜头卡片是横向小卡片，点开是全屏页 */
(function () {
'use strict';
const P = window.PROTO, E = window.E, D = P.total;
const $ = id => document.getElementById(id);
const pct = t => (t / D * 100) + '%';
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 48% 38%),hsl(' + ((h + 40) % 360) + ' 38% 14%))';
const MARKS = ['待改', '已改', '通过'];
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
let lastCur = 0;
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
  const h = document.createElement('div'); h.className = 'm-head'; h.dataset.head = '1'; h.setAttribute('aria-label', '播放位置线，按住左右拖动'); $('m-tlin').appendChild(h);
}
function showInTimeline(s) {
  const sc = $('m-tlscroll'), w = $('m-tlin').offsetWidth, x = s.s / D * w, wd = (s.e - s.s) / D * w;
  if (x < sc.scrollLeft + 4 || x + wd > sc.scrollLeft + sc.clientWidth - 4) sc.scrollTo({ left: Math.max(0, x - 12), behavior: 'smooth' });
}
window.timelineDrag($('m-tlscroll'), $('m-tlin'), t => { E.seek(t); const s = shotAt(t); if (s && s.id !== E.sel) select(s.id, true); });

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

/* ---------- 镜头卡片：横向小卡片（左画面，右标题、时间、音效、字幕）；点一下，状态与意见在全屏页里 ---------- */
const reduce = () => matchMedia('(prefers-reduced-motion:reduce)').matches;
const cardOf = uid => document.querySelector('.mc[data-uid="' + uid + '"]');
const sfxOf = s => P.sfx.filter(x => x.t >= s.s && x.t < s.e + 0.2);
const frameHtml = (s, i, cls) => '<div class="' + cls + '" style="background:' + cover(s.hue) + '"><div class="mc-art' + (s.pip ? ' pip' : '') + '"></div><span class="mc-form' + (s.pip ? ' pip' : '') + '">' + s.form + '</span><span class="mc-no">' + (i + 1) + '</span></div>';
window.renderMEdit = () => {
  window.mStatus(); timeline();
  const box = $('m-list'), keep = box.scrollLeft; box.innerHTML = '';
  if (!E.shots.some(s => s.id === E.sel)) E.sel = E.shots[0].id;
  E.shots.forEach((s, i) => {
    const el = document.createElement('article'); el.className = 'mc' + (E.fresh === s.id ? ' new' : ''); el.dataset.uid = s.id;
    const sf = sfxOf(s);
    el.innerHTML = frameHtml(s, i, 'mc-frame') + '<div class="mc-body"><h3>' + s.title + '</h3><span class="mc-time">' + s.s.toFixed(1) + '–' + s.e.toFixed(1) + ' 秒</span>' +
      (sf.length ? '<div class="mc-sfx">' + sf.map(x => '<button class="sfx" data-k="' + x.k + '">▶ ' + P.sfxName[x.k].replace(/（.*/, '') + '</button>').join('') + '</div>' : '') +
      '<p class="mc-sub">' + s.sub + '</p></div>';
    el.addEventListener('click', ev => { if (!ev.target.closest('.sfx')) { E.seek(s.s); select(s.id, true); openSheet(s.id); } });
    box.appendChild(el);
  });
  E.fresh = 0; select(E.sel, false); box.scrollLeft = keep;
  if (E.mOpen) renderSheet(); else sheetEl().hidden = true;
};

/* ---------- 全屏页：从卡片位置放大铺满，关闭后回到同一张卡片 ---------- */
let sheet;
const sheetEl = () => { if (!sheet) { sheet = document.createElement('section'); sheet.className = 'm-full'; sheet.id = 'm-full'; sheet.hidden = true; $('m-edit').appendChild(sheet); } return sheet; };
function clipFrom(el) {
  const a = $('m-edit').getBoundingClientRect(), r = el.getBoundingClientRect(), k = window.scaleK();
  return 'inset(' + (r.top - a.top) / k + 'px ' + (a.right - r.right) / k + 'px ' + (a.bottom - r.bottom) / k + 'px ' + (r.left - a.left) / k + 'px round 18px)';
}
const FULL = 'inset(0px 0px 0px 0px round 0px)';
function openSheet(uid) {
  const card = cardOf(uid), clip = card && clipFrom(card); E.mOpen = uid; renderSheet(); const sh = sheetEl(); sh.hidden = false; sh.querySelector('.ms-body').scrollTop = 0;
  if (clip && !reduce()) sh.animate([{ clipPath: clip, opacity: 0.4 }, { clipPath: FULL, opacity: 1 }], { duration: 440, easing: 'cubic-bezier(.22,.8,.3,1)' });
}
function closeSheet() {
  const card = cardOf(E.mOpen), sh = sheetEl(); E.mOpen = 0;
  if (!card || reduce()) { sh.hidden = true; return; }
  const a = sh.animate([{ clipPath: FULL, opacity: 1 }, { clipPath: clipFrom(card), opacity: 0.3 }], { duration: 340, easing: 'cubic-bezier(.22,.8,.3,1)', fill: 'forwards' });
  a.onfinish = () => { a.cancel(); sh.hidden = true; };
}
document.addEventListener('keydown', e => { if (e.key === 'Escape' && E.mOpen) closeSheet(); });
function renderSheet() {
  const sh = sheetEl(), s = E.shots.find(x => x.id === E.mOpen); if (!s) { sh.hidden = true; E.mOpen = 0; return; }
  const i = E.shots.indexOf(s), old = sh.querySelector('.ms-body'), top = old ? old.scrollTop : 0, notes = E.notes[s.id] || [], sf = sfxOf(s);
  sh.innerHTML = '<header class="ms-top"><button class="m-back" id="ms-close" aria-label="关闭，回到镜头卡片" title="关闭"><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button><h2>' + s.title + '</h2></header>' +
    '<div class="ms-body">' + frameHtml(s, i, 'ms-frame') + '<div class="ms-meta"><span class="mc-time">' + s.s.toFixed(1) + '–' + s.e.toFixed(1) + ' 秒</span></div>' +
    (sf.length ? '<div class="mc-sfx">' + sf.map(x => '<button class="sfx" data-k="' + x.k + '">▶ ' + x.t.toFixed(1) + 's ' + P.sfxName[x.k] + '</button>').join('') + '</div>' : '') +
    '<p class="mc-sub">' + s.sub + '</p><h4>镜头状态</h4><div class="mc-marks">' + MARKS.map(m => '<button class="' + m + (s.mark === m ? ' on' : '') + '" data-mark="' + m + '">' + m + '</button>').join('') + '</div>' +
    '<h4>意见</h4><div class="notes">' + (notes.length ? notes.map(window.noteHtml).join('') : '<p class="ms-empty">还没有意见，在下面写一条。</p>') + '</div>' +
    '<div class="mc-comp"><input aria-label="给镜头 ' + (i + 1) + ' 写意见" placeholder="给这一镜写意见" value="' + esc(E.mDraft[s.id] || '') + '"><button class="btn mc-send">发送</button></div></div>';
  sh.querySelector('#ms-close').onclick = closeSheet;
  sh.querySelectorAll('[data-mark]').forEach(b => b.onclick = () => {
    s.mark = s.mark === b.dataset.mark ? '' : b.dataset.mark; E.render();
    window.toast(s.mark ? '镜头 ' + (i + 1) + ' 标为“' + s.mark + '”' : '已取消标记');
  });
  sh.querySelectorAll('.reply button').forEach(b => b.onclick = () => {
    const v = b.previousElementSibling.value.trim(); if (!v) return window.toast('先写下回答');
    const n = notes[+b.dataset.k]; n.reply = v; n.state = '待处理'; E.render(); window.toast('已回答，变回“待处理”');
  });
  const inp = sh.querySelector('.mc-comp input'), body = sh.querySelector('.ms-body');
  inp.addEventListener('input', () => { E.mDraft[s.id] = inp.value; });
  const send = () => {
    const v = inp.value.trim(); if (!v) return window.toast('先写下意见');
    (E.notes[s.id] = E.notes[s.id] || []).push({ who: window.me(), text: v, state: '待处理' }); E.mDraft[s.id] = '';
    E.render(); const b = sheetEl().querySelector('.ms-body'); b.scrollTop = b.scrollHeight; window.toast('意见已发送，状态是“待处理”');
  };
  sh.querySelector('.mc-send').onclick = send;
  inp.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });
  body.scrollTop = top;
}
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
