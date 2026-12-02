/* 手机竖屏：分镜页。只有看、试听、写意见、标状态；时间线只看不改，镜头卡片左右滑动切换 */
(function () {
'use strict';
const P = window.PROTO, E = window.E, D = P.total;
const $ = id => document.getElementById(id);
const pct = t => (t / D * 100) + '%';
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 48% 38%),hsl(' + ((h + 40) % 360) + ' 38% 14%))';
const MARKS = ['待改', '已改', '通过'];
let lastCur = 0, settle = 0;

window.mStatus = () => {
  if (!E.edit) return;
  $('m-title').textContent = E.edit.title;
  const st = $('m-status'); st.textContent = E.status; st.className = 'st s-' + E.status;
};

/* ---------- 时间线：和电脑一样的五条轨道，放不下就左右滑动 ---------- */
function track(cls) { const t = document.createElement('div'); t.className = 'mtk ' + cls; $('m-tlin').appendChild(t); return t; }
function blk(parent, cls, s, e, text, fn) {
  const b = document.createElement('button'); b.className = 'mblk ' + cls; b.style.left = pct(s); b.style.width = 'calc(' + pct(e - s) + ' - 2px)';
  b.textContent = text; if (fn) b.onclick = fn; parent.appendChild(b); return b;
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
  const h = document.createElement('div'); h.className = 'm-head'; h.dataset.head = '1'; $('m-tlin').appendChild(h);
}
function showInTimeline(s) {
  const sc = $('m-tlscroll'), w = $('m-tlin').offsetWidth, x = s.s / D * w, wd = (s.e - s.s) / D * w;
  if (x < sc.scrollLeft + 4 || x + wd > sc.scrollLeft + sc.clientWidth - 4) sc.scrollTo({ left: Math.max(0, x - 12), behavior: 'smooth' });
}

/* ---------- 选中某一镜：卡片居中、时间线高亮、底部意见框的对象一起切换 ---------- */
function centerCard(uid, smooth) {
  const el = document.querySelector('.mc[data-uid="' + uid + '"]'), box = $('m-list'); if (!el) return;
  const b = box.getBoundingClientRect(), r = el.getBoundingClientRect();
  box.scrollTo({ left: box.scrollLeft + (r.left + r.width / 2) - (b.left + b.width / 2), behavior: smooth ? 'smooth' : 'auto' });
}
function select(uid, scroll) {
  E.sel = uid;
  document.querySelectorAll('.mc').forEach(c => c.classList.toggle('sel', +c.dataset.uid === uid));
  document.querySelectorAll('.mblk[data-uid]').forEach(b => b.classList.toggle('hl', +b.dataset.uid === uid));
  const i = E.shots.findIndex(s => s.id === uid);
  $('m-target').textContent = '镜头 ' + (i + 1);
  if (scroll) { centerCard(uid, true); showInTimeline(E.shots[i]); }
}

window.renderMEdit = () => {
  window.mStatus(); timeline();
  const box = $('m-list'); box.innerHTML = '';
  if (!E.shots.some(s => s.id === E.sel)) E.sel = E.shots[0].id;
  E.shots.forEach((s, i) => {
    const sfxHere = P.sfx.filter(x => x.t >= s.s && x.t < s.e + 0.2);
    const el = document.createElement('article'); el.className = 'mc' + (E.fresh === s.id ? ' new' : ''); el.dataset.uid = s.id;
    el.innerHTML = '<div class="mc-frame" style="background:' + cover(s.hue) + '"><div class="mc-art' + (s.pip ? ' pip' : '') + '"></div><span class="mc-form' + (s.pip ? ' pip' : '') + '">' + s.form + '</span><span class="mc-no">' + (i + 1) + '</span><span class="mc-time">' + s.s.toFixed(1) + '–' + s.e.toFixed(1) + ' 秒</span></div>' +
      '<div class="mc-body"><h3>' + s.title + '</h3><p class="mc-sub">' + s.sub + '</p>' +
      (sfxHere.length ? '<div class="mc-sfx">' + sfxHere.map(x => '<button class="sfx" data-k="' + x.k + '">▶ ' + x.t.toFixed(1) + 's ' + P.sfxName[x.k] + '</button>').join('') + '</div>' : '') +
      '<div class="mc-marks">' + MARKS.map(m => '<button class="' + m + (s.mark === m ? ' on' : '') + '" data-mark="' + m + '">' + m + '</button>').join('') + '</div>' +
      '<div class="notes">' + (E.notes[s.id] || []).map(window.noteHtml).join('') + '</div></div>';
    el.addEventListener('click', ev => { if (!ev.target.closest('button,input') && E.sel !== s.id) { select(s.id, true); E.seek(s.s); } });
    el.querySelectorAll('[data-mark]').forEach(b => b.onclick = () => {
      select(s.id, false); s.mark = s.mark === b.dataset.mark ? '' : b.dataset.mark; E.render();
      window.toast(s.mark ? '镜头 ' + (i + 1) + ' 标为“' + s.mark + '”' : '已取消标记');
    });
    el.querySelectorAll('.reply button').forEach(b => b.onclick = () => {
      const v = b.previousElementSibling.value.trim(); if (!v) return window.toast('先写下回答');
      const n = E.notes[s.id][+b.dataset.k]; n.reply = v; n.state = '待处理'; E.render(); window.toast('已回答，变回“待处理”');
    });
    box.appendChild(el);
  });
  E.fresh = 0; select(E.sel, false); centerCard(E.sel, false);
};

/* 手指滑到哪一镜，就切到哪一镜：播放位置跳到该镜开头，时间线高亮和意见框对象跟着变 */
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

$('m-send').onclick = () => {
  const v = $('m-note').value.trim(); if (!v) return window.toast('先写下意见');
  (E.notes[E.sel] = E.notes[E.sel] || []).push({ who: window.me(), text: v, state: '待处理' });
  $('m-note').value = ''; E.render(); window.toast('意见已发送，状态是“待处理”');
};
$('m-note').addEventListener('keydown', e => { if (e.key === 'Enter') $('m-send').click(); });
$('m-vplay').onclick = () => { E.playing = !E.playing; $('m-vplay').textContent = E.playing ? '❚❚' : '▶'; };
$('m-back').onclick = () => window.goBack();
$('m-tlscroll').addEventListener('click', e => {
  if (e.target.closest('button')) return;
  const r = $('m-tlin').getBoundingClientRect(), t = (e.clientX - r.left) / r.width * D;
  if (t < 0 || t > D) return;
  E.seek(t); const s = E.shots.find(x => t >= x.s && t < x.e); if (s) select(s.id, true);
});

window.mTick = () => {
  if (!window.isNarrow() || !E.edit) return;
  $('m-vtime').textContent = E.t.toFixed(1) + ' / ' + D + ' 秒';
  const cur = E.shots.find(s => E.t >= s.s && E.t < s.e);
  document.querySelectorAll('.mc').forEach(c => c.classList.toggle('cur', !!cur && +c.dataset.uid === cur.id));
  if (E.playing) {
    const sc = $('m-tlscroll'), hx = E.t / D * $('m-tlin').offsetWidth;
    if (hx < sc.scrollLeft + 10 || hx > sc.scrollLeft + sc.clientWidth - 30) sc.scrollLeft = Math.max(0, hx - sc.clientWidth * 0.3);
    if (cur && cur.id !== lastCur) { lastCur = cur.id; select(cur.id, true); }
  }
};
})();
