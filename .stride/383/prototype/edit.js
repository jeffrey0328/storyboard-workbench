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
E.del = i => { if (E.shots.length < 2) return window.toast('至少要留一个镜头'); snap(); E.shots.splice(i, 1); relay(); commit('已删除镜头，后面的镜头自动前移'); };
E.add = after => {
  if (total() + 3 > D + 1e-6) return window.toast('时间线最长 ' + D + ' 秒，请先缩短别的镜头');
  snap(); const uid = Math.max(0, ...E.shots.map(s => s.id)) + 1;
  E.shots.splice(after + 1, 0, { id: uid, title: '新镜头', s: 0, e: 3, form: '口播', pip: false, sub: '（等智能体补上）', why: '（等智能体补上）', hue: 100 + (uid * 37) % 200, mark: '', fresh: true });
  relay(); commit('已新增一个 3 秒的镜头'); E.fresh = uid;
};
E.undo = () => { if (!E.stack.length) return; E.shots = E.stack.pop(); commit('已撤销上一步'); };
$('undo').onclick = E.undo;
document.addEventListener('keydown', e => { if (window.S.screen === 'edit' && (e.ctrlKey || e.metaKey) && e.key === 'z' && canEdit()) { e.preventDefault(); E.undo(); } });

/* ---------- 时间线 ---------- */
function block(parent, cls, s, e, text, fn) {
  const b = document.createElement(fn ? 'button' : 'div'); b.className = 'blk ' + cls;
  b.style.left = pct(s); b.style.width = pct(e - s); b.textContent = text; b.title = text; if (fn) b.onclick = fn;
  parent.appendChild(b); return b;
}
E.seek = t => { E.t = clamp(t, 0, D - 0.01); };
function renderTracks() {
  ['ruler', 't-shots', 't-cards', 't-sfx', 't-cuts', 't-subs'].forEach(id => { $(id).innerHTML = ''; });
  for (let t = 0; t <= D; t += 5) { const d = document.createElement('div'); d.className = 'tick'; d.style.left = pct(t); d.textContent = t + 's'; $('ruler').appendChild(d); }
  E.shots.forEach((s, i) => {
    const b = block($('t-shots'), (s.pip ? 'pip' : 'speak') + (s.mark ? ' m-' + s.mark : ''), s.s, s.e, (i + 1) + ' ' + s.title, () => { E.seek(s.s); window.revealShot(s.id); });
    b.title = '镜头 ' + (i + 1) + ' · ' + s.s + '–' + s.e + ' 秒' + (s.mark ? ' · ' + s.mark : '') + '（点一下跳到这里）';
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
E.render = () => { if (window.isNarrow()) return window.renderMEdit(); renderTracks(); window.renderCards(); };

window.openEditor = e => {
  E.edit = e; E.status = e.status; E.shots = copy(P.shots);
  if (!e.shots) E.shots = [Object.assign(copy(P.shots[0]), { s: 0, e: 6, title: '（等智能体补上）' })];
  E.notes = copy(P.notes); E.drafts = {}; E.stack = []; E.t = 0; E.playing = false; E.fresh = 0;
  $('ed-title').textContent = e.title;
  $('undo').disabled = true; $('saved').textContent = '改起止、换顺序、删除、新增都在下面的卡片里做；改动自动保存，撤销只在打开期间有效';
  E.render(); window.renderStatus();
  const ed = $(window.isNarrow() ? 'm-edit' : 'edit'); ed.classList.add('entering'); setTimeout(() => ed.classList.remove('entering'), 520);
  $('shots').scrollTop = 0; $('m-list').scrollLeft = 0; E.sel = E.shots[0].id; E.mOpen = 0; E.mDraft = {};
};
document.addEventListener('rolechange', () => { if (E.edit) E.render(); });
document.addEventListener('layoutchange', () => { if (E.edit) { E.render(); window.renderStatus(); } });
})();
