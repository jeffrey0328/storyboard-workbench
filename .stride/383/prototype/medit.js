/* 手机竖屏：分镜页。只有看、试听、写意见、标状态；时间线只用来点一下跳转 */
(function () {
'use strict';
const P = window.PROTO, E = window.E, D = P.total;
const $ = id => document.getElementById(id);
const pct = t => (t / D * 100) + '%';
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 45% 34%),hsl(' + ((h + 40) % 360) + ' 35% 14%))';
const MARKS = ['待改', '已改', '通过'];
let lastCur = 0;

window.mStatus = () => {
  if (!E.edit) return;
  $('m-title').textContent = E.edit.title;
  const st = $('m-status'); st.textContent = E.status; st.className = 'st s-' + E.status;
};

function timeline() {
  const t = $('m-tlin'); t.innerHTML = '';
  E.shots.forEach((s, i) => {
    const b = document.createElement('button'); b.className = 'm-blk ' + (s.pip ? 'pip' : 'speak') + (s.mark ? ' m-' + s.mark : '');
    b.style.left = pct(s.s); b.style.width = 'calc(' + pct(s.e - s.s) + ' - 2px)'; b.textContent = i + 1; b.setAttribute('aria-label', '跳到镜头 ' + (i + 1));
    b.onclick = () => { E.seek(s.s); select(s.id, true); };
    t.appendChild(b);
  });
  P.sfx.forEach(x => {
    const b = document.createElement('button'); b.className = 'm-mk'; b.style.left = pct(x.t); b.textContent = '▶'; b.setAttribute('aria-label', '试听' + P.sfxName[x.k]);
    b.onclick = () => window.beep(x.k); t.appendChild(b);
  });
  const h = document.createElement('div'); h.className = 'm-head'; h.dataset.head = '1'; t.appendChild(h);
}

function select(uid, scroll) {
  E.sel = uid;
  document.querySelectorAll('.mc').forEach(c => c.classList.toggle('sel', +c.dataset.uid === uid));
  const i = E.shots.findIndex(s => s.id === uid);
  $('m-target').textContent = '镜头 ' + (i + 1);
  if (scroll) reveal(uid);
}
function reveal(uid) {
  const el = document.querySelector('.mc[data-uid="' + uid + '"]'), box = $('m-list'); if (!el) return;
  box.scrollTo({ top: box.scrollTop + el.getBoundingClientRect().top - box.getBoundingClientRect().top - 4, behavior: 'smooth' });
}

window.renderMEdit = () => {
  window.mStatus(); timeline();
  const box = $('m-list'), top = box.scrollTop; box.innerHTML = '';
  if (!E.shots.some(s => s.id === E.sel)) E.sel = E.shots[0].id;
  E.shots.forEach((s, i) => {
    const sfxHere = P.sfx.filter(x => x.t >= s.s && x.t < s.e + 0.2);
    const el = document.createElement('article'); el.className = 'mc' + (E.fresh === s.id ? ' new' : ''); el.dataset.uid = s.id;
    el.innerHTML = '<div class="mc-h"><span class="mc-n" style="background:' + cover(s.hue) + '">' + (i + 1) + '</span><div><h3>' + s.title + '</h3><span class="sub">' + s.s.toFixed(1) + '–' + s.e.toFixed(1) + ' 秒 · ' + s.form + '</span></div></div>' +
      '<p class="mc-sub">' + s.sub + '</p>' +
      (sfxHere.length ? '<div class="mc-sfx">' + sfxHere.map(x => '<button class="sfx" data-k="' + x.k + '">▶ ' + x.t.toFixed(1) + 's ' + P.sfxName[x.k] + '</button>').join('') + '</div>' : '') +
      '<div class="mc-marks">' + MARKS.map(m => '<button class="' + m + (s.mark === m ? ' on' : '') + '" data-mark="' + m + '">' + m + '</button>').join('') + '</div>' +
      '<div class="notes">' + (E.notes[s.id] || []).map(window.noteHtml).join('') + '</div>';
    el.addEventListener('click', ev => { if (!ev.target.closest('button,input')) select(s.id, false); });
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
  E.fresh = 0; box.scrollTop = top; select(E.sel, false);
};

$('m-send').onclick = () => {
  const v = $('m-note').value.trim(); if (!v) return window.toast('先写下意见');
  (E.notes[E.sel] = E.notes[E.sel] || []).push({ who: window.me(), text: v, state: '待处理' });
  $('m-note').value = ''; E.render(); window.toast('意见已发送，状态是“待处理”');
  const l = $('m-list'); l.scrollTo({ top: l.scrollTop });
};
$('m-note').addEventListener('keydown', e => { if (e.key === 'Enter') $('m-send').click(); });
$('m-vplay').onclick = () => { E.playing = !E.playing; $('m-vplay').textContent = E.playing ? '❚❚' : '▶'; };
$('m-back').onclick = () => window.goBack();
$('m-tl').addEventListener('click', e => {
  if (e.target.closest('button')) return;
  const r = $('m-tlin').getBoundingClientRect(), t = (e.clientX - r.left) / r.width * D;
  if (t >= 0 && t <= D) E.seek(t);
});

window.mTick = () => {
  if (!window.isNarrow() || !E.edit) return;
  $('m-vtime').textContent = E.t.toFixed(1) + ' / ' + D + ' 秒';
  const cur = E.shots.find(s => E.t >= s.s && E.t < s.e);
  document.querySelectorAll('.mc').forEach(c => c.classList.toggle('cur', !!cur && +c.dataset.uid === cur.id));
  if (E.playing) {
    const sc = $('m-tl'), hx = E.t / D * $('m-tlin').offsetWidth;
    if (hx < sc.scrollLeft + 10 || hx > sc.scrollLeft + sc.clientWidth - 30) sc.scrollLeft = Math.max(0, hx - sc.clientWidth * 0.3);
    if (cur && cur.id !== lastCur) { lastCur = cur.id; select(cur.id, true); }
  }
};
})();
