(function () {
'use strict';
const P = window.PROTO, D = P.total, MIN = 0.5;
const $ = id => document.getElementById(id);
const app = $('app');
const E = window.E = { edit: null, shots: [], notes: {}, drafts: {}, stack: [], status: '', t: 0, playing: false };
const r1 = x => Math.round(x * 10) / 10;
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const pct = t => (t / D * 100) + '%';
const canEdit = () => window.S.role === 'owner' && !app.classList.contains('narrow');
const copy = o => JSON.parse(JSON.stringify(o));

/* ---------- 改动：每次改之前存一份，供撤销 ---------- */
function snap() { E.stack.push(copy(E.shots)); }
function commit(msg) {
  $('undo').disabled = !E.stack.length;
  $('saved').textContent = msg ? msg + '（已自动保存，还能撤销 ' + E.stack.length + ' 步）' : '改动自动保存，撤销只在打开期间有效';
  E.render();
}
function relay() { let t = 0; E.shots.forEach(s => { const d = s.e - s.s; s.s = r1(t); s.e = r1(t + d); t = s.e; }); }
function total() { return E.shots.length ? E.shots[E.shots.length - 1].e : 0; }
E.boundaryRange = i => [E.shots[i - 1].s + MIN, i < E.shots.length ? E.shots[i].e - MIN : D];
E.setBoundary = (i, t) => {
  const [a, b] = E.boundaryRange(i);
  if (t < a - 1e-6 || t > b + 1e-6 || isNaN(t)) return false;
  snap(); t = r1(t); E.shots[i - 1].e = t; if (i < E.shots.length) E.shots[i].s = t;
  commit('已改时间'); return true;
};
E.move = (i, dir) => {
  const j = i + dir; if (j < 0 || j >= E.shots.length) return;
  snap(); const a = E.shots[i]; E.shots[i] = E.shots[j]; E.shots[j] = a; relay(); commit('已调整顺序');
};
E.reorder = (from, to) => { snap(); E.shots.splice(to, 0, E.shots.splice(from, 1)[0]); relay(); commit('已拖动调整顺序'); };
E.del = i => { if (E.shots.length < 2) return window.toast('至少要留一个镜头'); snap(); E.shots.splice(i, 1); relay(); commit('已删除镜头，后面的镜头自动前移'); };
E.add = after => {
  if (total() + 3 > D + 1e-6) return window.toast('时间线最长 ' + D + ' 秒，请先缩短别的镜头');
  snap(); const uid = Math.max(0, ...E.shots.map(s => s.id)) + 1;
  E.shots.splice(after + 1, 0, { id: uid, title: '新镜头', s: 0, e: 3, form: '口播', pip: false, sub: '（等智能体补上）', why: '（等智能体补上）', hue: 100 + (uid * 37) % 200, mark: '', fresh: true });
  relay(); commit('已新增一个 3 秒的镜头'); E.fresh = uid;
};
E.undo = () => { if (!E.stack.length) return; E.shots = E.stack.pop(); commit('已撤销上一步'); };
$('undo').onclick = E.undo;
$('add-shot').onclick = () => E.add(E.shots.length - 1);
document.addEventListener('keydown', e => { if (window.S.screen === 'edit' && (e.ctrlKey || e.metaKey) && e.key === 'z' && canEdit()) { e.preventDefault(); E.undo(); } });

/* ---------- 时间线 ---------- */
function block(parent, cls, s, e, text, fn) {
  const b = document.createElement(fn ? 'button' : 'div'); b.className = 'blk ' + cls;
  b.style.left = pct(s); b.style.width = pct(e - s); b.textContent = text; b.title = text; if (fn) b.onclick = fn;
  parent.appendChild(b); return b;
}
E.seek = t => { E.t = clamp(t, 0, D - 0.01); };
function drag(el, i) {
  el.addEventListener('pointerdown', ev => {
    if (!canEdit() || ev.target.classList.contains('hdl')) return;
    const W = $('t-shots').getBoundingClientRect().width, x0 = ev.clientX; let moved = false;
    el.setPointerCapture(ev.pointerId);
    const mv = m => { const dx = m.clientX - x0; if (Math.abs(dx) > 4) moved = true; if (moved) { el.classList.add('drag'); el.style.transform = 'translateX(' + dx + 'px)'; } };
    const up = m => {
      el.releasePointerCapture(ev.pointerId); el.removeEventListener('pointermove', mv); el.removeEventListener('pointerup', up);
      el.classList.remove('drag'); el.style.transform = '';
      if (!moved) { E.seek(E.shots[i].s); return; }
      const c = (E.shots[i].s + E.shots[i].e) / 2 + (m.clientX - x0) / W * D;
      let to = 0; E.shots.forEach((s, k) => { if (k !== i && (s.s + s.e) / 2 < c) to++; });
      if (to !== i) E.reorder(i, to);
    };
    el.addEventListener('pointermove', mv); el.addEventListener('pointerup', up);
  });
}
function handle(el, side, bi) {
  const h = document.createElement('i'); h.className = 'hdl ' + side; el.appendChild(h);
  h.addEventListener('pointerdown', ev => {
    if (!canEdit()) return; ev.stopPropagation(); ev.preventDefault();
    const W = $('t-shots').getBoundingClientRect().width, x0 = ev.clientX, [a, b] = E.boundaryRange(bi);
    const t0 = bi < E.shots.length || true ? (E.shots[bi - 1].e) : 0; let t = t0;
    const kids = $('t-shots').querySelectorAll('.blk'), L = kids[bi - 1], R = kids[bi];
    h.setPointerCapture(ev.pointerId);
    const mv = m => {
      t = r1(clamp(t0 + (m.clientX - x0) / W * D, a, b));
      L.style.width = pct(t - E.shots[bi - 1].s); if (R) { R.style.left = pct(t); R.style.width = pct(E.shots[bi].e - t); }
    };
    const up = () => { h.removeEventListener('pointermove', mv); h.removeEventListener('pointerup', up); if (t !== t0) E.setBoundary(bi, t); };
    h.addEventListener('pointermove', mv); h.addEventListener('pointerup', up);
  });
}
function renderTracks() {
  ['ruler', 't-shots', 't-cards', 't-sfx', 't-cuts', 't-subs'].forEach(id => { $(id).innerHTML = ''; });
  for (let t = 0; t <= D; t += 5) { const d = document.createElement('div'); d.className = 'tick'; d.style.left = pct(t); d.textContent = t + 's'; $('ruler').appendChild(d); }
  E.shots.forEach((s, i) => {
    const b = block($('t-shots'), (s.pip ? 'pip' : 'speak') + ' edt' + (s.mark ? ' m-' + s.mark : ''), s.s, s.e, (i + 1) + ' ' + s.title, null);
    b.title = '镜头 ' + (i + 1) + ' · ' + s.s + '–' + s.e + ' 秒' + (s.mark ? ' · ' + s.mark : '');
    if (i > 0) handle(b, 'l', i);
    handle(b, 'r', i + 1);
    drag(b, i);
    b.addEventListener('click', ev => { if (!ev.target.classList.contains('hdl') && !canEdit()) { E.seek(s.s); window.revealShot(s.id); } });
  });
  P.cards.forEach(c => block($('t-cards'), 'card', c.s, c.e, c.t, () => E.seek(c.s)));
  E.shots.forEach(s => block($('t-subs'), 'sub', s.s, s.e, s.sub, () => E.seek(s.s)));
  P.sfx.forEach(x => {
    const b = document.createElement('button'); b.className = 'mk'; b.style.left = pct(x.t); b.textContent = '▶';
    b.title = x.t + ' 秒 · ' + P.sfxName[x.k] + '（点击试听）'; b.onclick = () => window.beep(x.k); $('t-sfx').appendChild(b);
  });
  P.cuts.forEach(c => { const b = document.createElement('div'); b.className = 'cut'; b.style.left = pct(c.t); b.style.width = pct(c.d); b.title = c.t + ' 秒 · 剪点'; $('t-cuts').appendChild(b); });
  ['t-shots', 't-cards', 't-sfx', 't-cuts', 't-subs'].forEach(id => { const h = document.createElement('div'); h.className = 'head'; h.dataset.head = '1'; $(id).appendChild(h); });
}
E.render = () => { renderTracks(); window.renderCards(); };

window.openEditor = e => {
  E.edit = e; E.status = e.status; E.shots = copy(P.shots);
  if (!e.shots) E.shots = [Object.assign(copy(P.shots[0]), { s: 0, e: 6, title: '（等智能体补上）' })];
  E.notes = copy(P.notes); E.drafts = {}; E.stack = []; E.t = 0; E.playing = false; E.fresh = 0;
  $('ed-title').textContent = e.title;
  $('undo').disabled = true; $('saved').textContent = '拖块改起止和顺序；改动自动保存，撤销只在打开期间有效';
  E.render(); window.renderStatus();
  const ed = $('edit'); ed.classList.add('entering'); setTimeout(() => ed.classList.remove('entering'), 520);
  $('shots').scrollTop = 0; ed.scrollTop = 0;
};
document.addEventListener('rolechange', () => { if (E.edit) E.render(); });
})();
