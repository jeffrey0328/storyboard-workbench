(function () {
'use strict';
const P = window.PROTO, D = P.total, MIN = 0.5;
const $ = id => document.getElementById(id);
const app = $('app');
const E = window.E = { edit: null, shots: [], notes: {}, drafts: {}, stack: [], status: '', t: 0, playing: false };
const r1 = x => Math.round(x * 10) / 10;
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const pct = t => (t / D * 100) + '%';
const canEdit = () => E.edit && window.isOwnerOf(E.edit) && !app.classList.contains('narrow');
const copy = o => JSON.parse(JSON.stringify(o));

/* ---------- 改动：每次改之前存一份，供撤销 ---------- */
function snap() { E.stack.push(copy(E.shots)); }
function commit(msg) {
  $('undo').disabled = !E.stack.length;
  $('saved').textContent = msg ? msg + '（已自动保存，还能撤销 ' + E.stack.length + ' 步）' : '改动自动保存，撤销只在打开期间有效';
  E.render();
}
E.boundaryRange = i => [E.shots[i - 1].s + MIN, i < E.shots.length ? E.shots[i].e - MIN : D];
E.setBoundary = (i, t) => {
  if (!window.netGuard()) return false;
  const [a, b] = E.boundaryRange(i);
  if (t < a - 1e-6 || t > b + 1e-6 || isNaN(t)) return false;
  snap(); t = r1(t); E.shots[i - 1].e = t; if (i < E.shots.length) E.shots[i].s = t;
  commit('已改时间'); return true;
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
    const b = block($('t-shots'), (s.pip ? 'pip' : 'speak'), s.s, s.e, (i + 1) + ' ' + s.title, () => { E.seek(s.s); window.revealShot(s.id); });
    b.title = '镜头 ' + (i + 1) + ' · ' + s.s + '–' + s.e + ' 秒' + '（点一下跳到这里）';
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
E.render = () => { if (window.isNarrow()) window.renderMEdit(); else { renderTracks(); window.renderCards(); } window.ShotSheet.render(); };

window.openEditor = e => {
  E.edit = e; E.status = e.status; E.shots = copy(P.shots);
  if (!e.shots) E.shots = [Object.assign(copy(P.shots[0]), { s: 0, e: 6, title: '（等智能体补上）' })];
  E.notes = copy(P.notes); E.stack = []; E.t = 0; E.playing = false;
  /* 被邀请进的剪辑：不是自己的剪辑，主人能力（改时间、整理、成员设置）不在这里 */
  $('edit').classList.toggle('guest', !window.isOwnerOf(e));
  $('ed-title').textContent = e.title; app.style.setProperty('--vr', window.ratioNum(e.ratio));
  $('undo').disabled = true; $('saved').textContent = window.isOffline && window.isOffline() ? '离线中：只能看和试听；改时间、写意见需要联网' : '改起止秒数在下面的卡片里做；改动自动保存，撤销只在打开期间有效';
  E.render(); window.renderStatus(); window.syncSplit(); window.syncMemButtons();
  const ed = $(window.isNarrow() ? 'm-edit' : 'edit'); ed.classList.add('entering'); setTimeout(() => ed.classList.remove('entering'), 520);
  $('shots').scrollTop = 0; $('m-list').scrollLeft = 0; E.sel = E.shots[0].id; E.open = 0; E.draft = {}; document.querySelector('.em').classList.remove('wide');
};
document.addEventListener('rolechange', () => { if (E.edit) { $('edit').classList.toggle('guest', !window.isOwnerOf(E.edit)); E.render(); window.renderStatus(); window.syncMemButtons(); } });
document.addEventListener('layoutchange', () => { if (E.edit) { E.render(); window.renderStatus(); } });
})();
