/* 手机竖屏：分镜页（原型 medit.js 移植）。只有看、试听、写意见；时间线只看不改；
   横向卡片只浏览不动时间线，点开是全屏意见页；时间来自真实视频。 */
(function () {
'use strict';
const E = window.E;
if (!E) return;
const $ = id => document.getElementById(id);
const D = E.D;
const pct = t => (t / D * 100) + '%';
let lastCur = 0;

window.mStatus = () => {
  const t = $('m-title'); if (!t) return;
  t.textContent = E.edit.title;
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
    const b = blk(sh, (s.pip || /画中画/.test(s.form) ? 'pip' : 'speak'), s.s, s.e, (i + 1) + ' ' + s.title, () => { E.seek(s.s); select(s.id, true); });
    b.dataset.uid = s.id; b.setAttribute('aria-label', '跳到镜头 ' + (i + 1));
  });
  const subs = E.subs();
  subs.forEach(c => blk(sb, 'sub', c[0], c[1], c[2], () => E.seek(c[0])));
  E.sfxArr().forEach(x => {
    const b = document.createElement('button'); b.className = 'mmk'; b.style.left = pct(x.t); b.textContent = '▶'; b.setAttribute('aria-label', '试听' + (E.SFX[x.k] || x.k));
    b.onclick = () => window.playSfx(x.k); sf.appendChild(b);
  });
  E.cuts().forEach(c => { const d = document.createElement('div'); d.className = 'mcut'; d.style.left = pct(c.t); d.style.width = pct(c.d); ct.appendChild(d); });
  const h = document.createElement('div'); h.className = 'm-head'; h.setAttribute('aria-label', '播放位置线，按住左右拖动'); $('m-tlin').appendChild(h);
}
function showInTimeline(s) {
  const sc = $('m-tlscroll'), w = $('m-tlin').offsetWidth, x = s.s / D * w, wd = (s.e - s.s) / D * w;
  if (x < sc.scrollLeft + 4 || x + wd > sc.scrollLeft + sc.clientWidth - 4) sc.scrollTo({ left: Math.max(0, x - 12), behavior: 'smooth' });
}
window.timelineDrag($('m-tlscroll'), $('m-tlin'), { D: D, getT: () => window.tv(), onSeek: t => { E.seek(t); const s = shotAt(t); if (s && s.id !== E.sel) select(s.id, true); } });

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
  if (scroll) { centerCard(uid, true); const s = E.shots.find(x => x.id === uid); if (s) showInTimeline(s); }
}

/* ---------- 镜头卡片：横向小卡片（左图真实截图，右标题、时间、音效、字幕）；点一下，意见在全屏页里 ---------- */
const sfxOf = s => E.sfxArr().filter(x => x.t >= s.s && x.t < s.e + 0.2);
window.renderMEdit = () => {
  window.mStatus(); timeline();
  const box = $('m-list'), keep = box.scrollLeft; box.innerHTML = '';
  if (!E.shots.some(s => s.id === E.sel)) E.sel = E.shots[0].id;
  E.shots.forEach((s, i) => {
    const el = document.createElement('article'); el.className = 'mc'; el.dataset.uid = s.id;
    const sf = sfxOf(s);
    el.innerHTML = window.ShotSheet.frameHtml(s, i, 'mc-frame', window.unreadHtml(s.id)) + '<div class="mc-body"><h3>' + s.title + '</h3><span class="mc-time">' + s.s.toFixed(1) + '–' + s.e.toFixed(1) + ' 秒</span>' +
      '<p class="mc-sub">' + s.sub + '</p>' +
      (sf.length ? '<div class="mc-sfx">' + sf.map(x => '<button class="sfx" data-k="' + x.k + '">▶ ' + (E.SFX[x.k] || x.k).replace(/（.*/, '') + '</button>').join('') + '</div>' : '') +
      '</div>';
    el.addEventListener('click', ev => { if (!ev.target.closest('.sfx')) { window.ShotSheet.open(s.id); E.seek(s.s); select(s.id, true); } });
    box.appendChild(el);
  });
  select(E.sel, false); box.scrollLeft = keep;
};

window.dragCarousel($('m-list'), '.mc');

$('m-vplay').onclick = () => window.E.toggle();
$('m-back').onclick = () => {
  const go = () => { location.href = 'index.html'; };
  if (matchMedia('(prefers-reduced-motion:reduce)').matches) return go();
  document.body.classList.remove('enter'); document.body.classList.add('leave');
  setTimeout(go, 300);
};
$('m-tlscroll').addEventListener('click', e => {
  if (e.target.closest('button,.m-head')) return;
  const r = $('m-tlin').getBoundingClientRect(), t = (e.clientX - r.left) / r.width * D;
  if (t < 0 || t > D) return;
  E.seek(t); const s = shotAt(t); if (s) select(s.id, true);
});

window.mTick = () => {
  if (!window.isNarrow()) return;
  const t = window.tv();
  $('m-vtime').textContent = t.toFixed(1) + ' / ' + Math.round(D) + ' 秒';
  const cur = shotAt(t);
  document.querySelectorAll('.mc').forEach(c => c.classList.toggle('cur', !!cur && +c.dataset.uid === cur.id));
  document.querySelectorAll('.m-head').forEach(h => h.style.left = (t / D * 100) + '%');
  const playing = !document.getElementById('v').paused && !document.getElementById('v').ended;
  if (playing) {
    const sc = $('m-tlscroll'), hx = t / D * $('m-tlin').offsetWidth;
    if (hx < sc.scrollLeft + 10 || hx > sc.scrollLeft + sc.clientWidth - 30) sc.scrollLeft = Math.max(0, hx - sc.clientWidth * 0.3);
    if (cur && cur.id !== lastCur) { lastCur = cur.id; select(cur.id, true); }
  }
};
})();
