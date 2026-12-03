(function () {
'use strict';
const $ = id => document.getElementById(id);
const reduce = matchMedia('(prefers-reduced-motion:reduce)').matches;
const STATUS = ['规划中', '待审阅', '返工中', '已通过'];
const SCLS = { '规划中': 's-plan', '待审阅': 's-review', '返工中': 's-recut', '已通过': 's-done' };
const DATES = [['all', '全部日期'], ['today', '今天'], ['week', '本周'], ['month', '本月'], ['custom', '自选范围']];
const state = { q: '', status: '', date: 'all', from: '', to: '', layout: 'wall', view: 'home' };
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const list = (window.EDITS || []).map(e => ({
  id: e.id, title: e.title, status: e.status || '', created: e.created || '', updated: e.updated || e.created || '',
  shots: 0, dur: 0, frames: [], lines: [], text: e.title.toLowerCase()
}));

function loadOne(it) {
  return new Promise(res => {
    delete window.EDIT;
    const s = document.createElement('script');
    s.src = 'edits/' + it.id + '/edit.js';
    s.onload = s.onerror = () => {
      const E = window.EDIT;
      if (E) {
        it.shots = E.shots.length; it.dur = E.D;
        it.frames = E.shots.reduce((a, sh) => a.concat(sh.frames.map(f => 'edits/' + it.id + '/frames/' + f[0] + '.jpg')), []);
        it.lines = E.subs.map(x => x[2]).concat(E.shots.map(sh => sh.sub));
        it.text = (it.title + ' ' + it.lines.join(' ')).toLowerCase();
      }
      s.remove(); res();
    };
    document.head.appendChild(s);
  });
}

const day = s => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s); return m ? new Date(+m[1], m[2] - 1, +m[3]) : null; };
const today = () => { const n = new Date(); return new Date(n.getFullYear(), n.getMonth(), n.getDate()); };
const weekStart = d => { const w = new Date(d); w.setDate(w.getDate() - ((w.getDay() + 6) % 7)); return w; };
function dateOk(it) {
  if (state.date === 'all') return true;
  const d = day(it.updated); if (!d) return false;
  const t = today();
  if (state.date === 'today') return +d === +t;
  if (state.date === 'week') return d >= weekStart(t);
  if (state.date === 'month') return d.getFullYear() === t.getFullYear() && d.getMonth() === t.getMonth();
  const a = day(state.from), b = day(state.to);
  return (!a || d >= a) && (!b || d <= b);
}
function filtered() {
  const q = state.q.trim().toLowerCase();
  return list.filter(it => (!q || it.text.includes(q)) && (!state.status || it.status === state.status) && dateOk(it))
    .sort((a, b) => (b.updated || '').localeCompare(a.updated || ''));
}
const fmtDur = s => Math.floor(s / 60) + ' 分 ' + Math.round(s % 60) + ' 秒';
function mark(text) {
  const q = state.q.trim();
  if (!q) return esc(text);
  const i = text.toLowerCase().indexOf(q.toLowerCase());
  if (i < 0) return esc(text);
  return esc(text.slice(0, i)) + '<mark>' + esc(text.slice(i, i + q.length)) + '</mark>' + esc(text.slice(i + q.length));
}
function snippet(it) {
  const q = state.q.trim().toLowerCase();
  if (!q || it.title.toLowerCase().includes(q)) return '';
  const l = it.lines.find(x => x.toLowerCase().includes(q));
  return l ? '<p class="hit">“' + mark(l) + '”</p>' : '';
}
function statusTag(it) { return it.status ? '<span class="st ' + (SCLS[it.status] || 's-plan') + '">' + esc(it.status) + '</span>' : ''; }
function openEdit(id) {
  const go = () => { location.href = 'edit.html?edit=' + encodeURIComponent(id); };
  if (reduce) return go();
  document.body.classList.remove('enter'); document.body.classList.add('leave');
  setTimeout(go, 300);
}
window.addEventListener('pageshow', () => { document.body.classList.remove('leave'); });

const stage = $('stage');
let cur = 0;
const cards = new Map();
function buildCards() {
  list.forEach(it => {
    const b = document.createElement('button'); b.className = 'cv gone'; b.type = 'button';
    b.innerHTML = '<div class="cover"' + (it.frames[0] ? ' style="background-image:url(\'' + it.frames[0] + '\')"' : '') + '></div>' +
      '<div class="meta"><h3></h3><div class="sub">' + (it.dur ? fmtDur(it.dur) + ' · ' + it.shots + ' 镜' : '读取中') + '</div>' + statusTag(it) + '</div>';
    b.querySelector('h3').textContent = it.title;
    b.onclick = () => {
      if (dragged) return;
      const p = filtered().indexOf(it);
      if (p === cur) openEdit(it.id); else if (p >= 0) { cur = p; layout(); }
    };
    cards.set(it, b); stage.appendChild(b);
  });
}
function layout() {
  const fl = filtered();
  cur = Math.max(0, Math.min(cur, fl.length - 1));
  const step = Math.min(190, stage.clientWidth * 0.3);
  cards.forEach((b, it) => {
    const p = fl.indexOf(it), d = p - cur;
    if (p < 0 || Math.abs(d) > 3) {
      b.classList.add('gone'); b.classList.remove('cur'); b.tabIndex = -1;
      b.style.transform = 'translate(-50%,-50%) translateX(' + (p < 0 ? 0 : Math.sign(d) * step * 3.4) + 'px) scale(.55)';
      return;
    }
    const a = Math.abs(d);
    b.classList.remove('gone'); b.classList.toggle('cur', d === 0); b.tabIndex = d === 0 ? 0 : -1;
    b.style.zIndex = 10 - a;
    b.style.opacity = d === 0 ? 1 : 1 - a * 0.2;
    b.style.transform = 'translate(-50%,-50%) translateX(' + d * step + 'px) translateZ(' + (-a * 140) + 'px) rotateY(' + Math.max(-55, Math.min(55, -d * 38)) + 'deg) scale(' + (1 - Math.min(a, 3) * 0.06) + ')';
  });
  $('empty').classList.toggle('hide', fl.length > 0);
  $('count').textContent = fl.length ? (cur + 1) + ' / ' + fl.length : '';
  $('prev').disabled = cur <= 0; $('next').disabled = cur >= fl.length - 1;
}
function move(n) { cur += n; layout(); }
let dragged = false;
(function () {
  let x0 = null, id = null;
  stage.addEventListener('pointerdown', e => { x0 = e.clientX; id = e.pointerId; dragged = false; });
  stage.addEventListener('pointermove', e => {
    if (x0 === null || e.pointerId !== id) return;
    if (Math.abs(e.clientX - x0) > 8) { dragged = true; stage.classList.add('drag'); }
  });
  const end = e => {
    if (x0 === null) return;
    const dx = e.clientX - x0; x0 = null; stage.classList.remove('drag');
    if (dragged && Math.abs(dx) > 40) move(dx < 0 ? 1 : -1);
    setTimeout(() => { dragged = false; }, 0);
  };
  stage.addEventListener('pointerup', end); stage.addEventListener('pointercancel', end);
  let wheelAt = 0;
  stage.addEventListener('wheel', e => {
    const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
    if (Math.abs(d) < 8 || Date.now() - wheelAt < 280) return;
    wheelAt = Date.now(); move(d > 0 ? 1 : -1); e.preventDefault();
  }, { passive: false });
})();
$('prev').onclick = () => move(-1); $('next').onclick = () => move(1);
document.addEventListener('keydown', e => {
  if (state.view !== 'home' || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
  if (e.key === 'ArrowLeft') move(-1);
  else if (e.key === 'ArrowRight') move(1);
  else if (e.key === 'Enter' && e.target.tagName !== 'BUTTON') { const it = filtered()[cur]; if (it) openEdit(it.id); }
});
window.addEventListener('resize', layout);
const dateSel = $('date');
DATES.forEach(d => dateSel.add(new Option(d[1], d[0])));
const range = document.createElement('span'); range.hidden = true;
range.innerHTML = '<input type="date" id="d-from" aria-label="开始日期"> – <input type="date" id="d-to" aria-label="结束日期">';
dateSel.after(range);
range.querySelectorAll('input').forEach(i => { i.style.cssText = 'background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:999px;padding:3px 10px;color-scheme:dark'; });
const stBtns = $('st-btns');
[''].concat(STATUS).forEach(s => {
  const b = document.createElement('button'); b.className = 'ghost'; b.textContent = s || '全部状态'; b.dataset.s = s;
  b.onclick = () => { state.status = s; refresh(); };
  stBtns.appendChild(b);
});
dateSel.onchange = () => { state.date = dateSel.value; refresh(); };
$('d-from').onchange = e => { state.from = e.target.value; refresh(); };
$('d-to').onchange = e => { state.to = e.target.value; refresh(); };
$('lay-wall').onclick = () => { state.layout = 'wall'; refresh(); };
$('lay-date').onclick = () => { state.layout = 'date'; refresh(); };
$('q').oninput = e => { state.q = e.target.value; refresh(); };

function showView(v) {
  state.view = v;
  $('home').classList.toggle('off', v !== 'home'); $('allv').classList.toggle('off', v !== 'all');
  if (v === 'all') renderAll(); else layout();
}
$('open-all').onclick = () => showView('all');
$('back-home').onclick = () => showView('home');

function tile(it, i) {
  const t = document.createElement('button'); t.type = 'button'; t.className = 'tile';
  t.style.animationDelay = Math.min(i, 12) * 35 + 'ms';
  t.innerHTML = '<div class="cover" style="' + (it.frames[0] ? 'background-image:url(\'' + it.frames[0] + '\')' : '') + '"></div>' +
    '<div class="meta"><h3>' + mark(it.title) + '</h3><div class="sub">' + (it.dur ? fmtDur(it.dur) + ' · ' + it.shots + ' 镜' : '') +
    (it.updated ? ' · ' + it.updated : '') + '</div>' + statusTag(it) + snippet(it) + '</div>';
  const cover = t.firstChild; let timer = null, k = 0;
  t.onmouseenter = () => {
    if (it.frames.length < 2 || reduce) return;
    timer = setInterval(() => { k = (k + 1) % it.frames.length; cover.style.backgroundImage = 'url(\'' + it.frames[k] + '\')'; }, 700);
  };
  t.onmouseleave = () => { clearInterval(timer); k = 0; if (it.frames[0]) cover.style.backgroundImage = 'url(\'' + it.frames[0] + '\')'; };
  t.onclick = () => openEdit(it.id);
  return t;
}
function groupName(it) {
  const d = day(it.updated); if (!d) return '未记录日期';
  const w = weekStart(today()), pw = new Date(w); pw.setDate(pw.getDate() - 7);
  return d >= w ? '本周' : d >= pw ? '上周' : '更早';
}
function renderAll() {
  stBtns.querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.s === state.status));
  $('lay-wall').classList.toggle('on', state.layout === 'wall'); $('lay-date').classList.toggle('on', state.layout === 'date');
  dateSel.value = state.date; range.hidden = state.date !== 'custom';
  const box = $('results'), fl = filtered(); box.textContent = '';
  if (!fl.length) { box.innerHTML = '<p class="none">没有符合的剪辑，试试换个关键字或去掉筛选</p>'; return; }
  const groups = state.layout === 'date' ? ['本周', '上周', '更早', '未记录日期'] : [''];
  let n = 0;
  groups.forEach(g => {
    const items = fl.filter(it => !g || groupName(it) === g); if (!items.length) return;
    if (g) { const h = document.createElement('div'); h.className = 'grp'; h.textContent = g + '（' + items.length + '）'; box.appendChild(h); }
    const wall = document.createElement('div'); wall.className = 'wall';
    items.forEach(it => wall.appendChild(tile(it, n++))); box.appendChild(wall);
  });
}

function renderChips() {
  const c = $('chips'); c.textContent = '';
  const add = (text, clear) => { const b = document.createElement('button'); b.className = 'chip'; b.textContent = text + ' ×'; b.onclick = () => { clear(); refresh(); }; c.appendChild(b); };
  if (state.q.trim()) add('搜：' + state.q.trim(), () => { state.q = ''; $('q').value = ''; });
  if (state.status) add('状态：' + state.status, () => { state.status = ''; });
  if (state.date !== 'all') add('日期：' + DATES.find(d => d[0] === state.date)[1], () => { state.date = 'all'; });
}
function refresh() {
  cur = 0; renderChips();
  if (state.view === 'all') renderAll();
  layout();
}
buildCards();
if (!list.length) $('empty').textContent = '还没有剪辑。把剪辑文件夹放进 edits/ 并登记到 edits/index.js，格式见 edits/README.md。';
layout();
list.reduce((p, it) => p.then(() => loadOne(it)), Promise.resolve()).then(() => {
  cards.forEach((b, it) => {
    b.querySelector('.cover').style.backgroundImage = it.frames[0] ? 'url(\'' + it.frames[0] + '\')' : '';
    b.querySelector('.sub').textContent = it.dur ? fmtDur(it.dur) + ' · ' + it.shots + ' 镜' : '读取失败';
  });
  layout();
});
})();
