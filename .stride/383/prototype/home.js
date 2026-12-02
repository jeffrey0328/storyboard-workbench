(function () {
'use strict';
const P = window.PROTO;
const $ = id => document.getElementById(id);
const H = window.H = { edits: P.edits.map(e => Object.assign({}, e)), cur: 0, arch: false, q: '' };
const nodes = new Map();
const reduce = () => matchMedia('(prefers-reduced-motion:reduce)').matches;
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 45% 34%),hsl(' + ((h + 40) % 360) + ' 35% 14%))';

function visible() {
  const q = H.q.trim().toLowerCase();
  return H.edits.filter(e => (H.arch || !e.archived) && (!q || e.title.toLowerCase().includes(q)))
    .sort((a, b) => (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0));
}
function mkCard(e) {
  const b = document.createElement('button'); b.type = 'button'; b.className = 'cv gone';
  b.innerHTML = '<div class="cover"><div class="tags"></div></div><div class="meta"><h3></h3><span class="sub"></span><br><span class="st"></span></div>';
  b.onclick = () => { const l = visible(); if (l[H.cur] === e) openEdit(e); else { H.cur = l.indexOf(e); renderHome(); } };
  $('stage').appendChild(b); nodes.set(e.id, b); return b;
}
function renderHome(reset) {
  if (window.isNarrow()) return window.renderMHome(reset);
  const l = visible();
  if (reset) H.cur = 0;
  H.cur = Math.max(0, Math.min(H.cur, l.length - 1));
  const keep = new Set(l.map(e => e.id));
  nodes.forEach((n, id) => { if (!keep.has(id)) { n.classList.add('gone'); } });
  l.forEach((e, i) => {
    const n = nodes.get(e.id) || mkCard(e), o = i - H.cur;
    n.querySelector('.cover').style.background = cover(e.hue);
    n.querySelector('.tags').innerHTML = (e.pinned ? '<span class="tag">置顶</span>' : '') + (e.archived ? '<span class="tag gray">已归档</span>' : '');
    n.querySelector('h3').textContent = e.title;
    n.querySelector('.sub').textContent = e.shots ? e.shots + ' 镜 · ' + e.dur + ' · ' + e.updated : '还没有镜头 · ' + e.updated;
    const st = n.querySelector('.st'); st.textContent = e.status; st.className = 'st s-' + e.status;
    n.classList.toggle('arch', !!e.archived);
    n.classList.toggle('cur', o === 0);
    n.classList.toggle('gone', Math.abs(o) > 2);
    n.style.zIndex = 10 - Math.abs(o);
    n.style.filter = 'brightness(' + (1 - 0.2 * Math.min(2, Math.abs(o))) + ')';
    n.style.transform = 'translate(-50%,-50%) translateX(' + (o * 128) + '%) translateZ(' + (-Math.abs(o) * 150) + 'px) rotateY(' + (-o * 24) + 'deg) scale(' + (o === 0 ? 1.08 : 0.92) + ')';
    n.tabIndex = o === 0 ? 0 : -1;
  });
  $('empty').classList.toggle('hide', l.length > 0);
  $('count').textContent = l.length ? (H.cur + 1) + ' / ' + l.length : '';
  const c = l[H.cur], a = $('acts'); a.innerHTML = '';
  if (c) {
    const add = (t, cls, fn) => { const b = document.createElement('button'); b.className = 'ghost ' + cls; b.textContent = t; b.onclick = fn; a.appendChild(b); };
    add('打开「' + c.title + '」', '', () => openEdit(c));
    add('改名', 'own', async () => { const v = await window.ask('改个名字', c.title); if (v) { c.title = v; renderHome(); toast('已改名'); } });
    add(c.pinned ? '取消置顶' : '置顶', 'own', () => { c.pinned = !c.pinned; H.cur = visible().indexOf(c); renderHome(); toast(c.pinned ? '已置顶，排到最前面' : '已取消置顶'); });
    add(c.archived ? '取消归档' : '归档', 'own', () => { c.archived = !c.archived; renderHome(); toast(c.archived ? '已归档，点“显示已归档”可以找回' : '已取消归档'); });
  }
}
window.renderHome = renderHome;

window.openEdit = openEdit;
function openEdit(e) {
  const go = () => { window.show('edit'); window.openEditor(e); };
  const h = $(window.isNarrow() ? 'm-home' : 'home');
  if (reduce()) return go();
  h.style.transition = 'opacity .3s,transform .3s'; h.style.opacity = 0; h.style.transform = 'translateX(-56px)';
  setTimeout(() => { go(); h.style.opacity = ''; h.style.transform = ''; h.style.transition = ''; }, 300);
}

$('prev').onclick = () => { H.cur--; renderHome(); };
$('next').onclick = () => { H.cur++; renderHome(); };
$('q').addEventListener('input', () => { H.q = $('q').value; H.cur = 0; renderHome(); });
$('tg-arch').onclick = () => {
  H.arch = !H.arch; $('tg-arch').classList.toggle('on', H.arch); $('tg-arch').setAttribute('aria-pressed', H.arch);
  $('tg-arch').textContent = H.arch ? '隐藏已归档' : '显示已归档'; renderHome();
};
$('new-edit').onclick = async () => {
  const v = await window.ask('新剪辑叫什么？（只需要一个名字）', '');
  if (!v) return;
  const e = { id: 'n' + Date.now(), title: v, status: '规划中', shots: 0, dur: '—', pinned: false, archived: false, hue: Math.floor(Math.random() * 360), updated: '刚刚' };
  H.edits.unshift(e); H.q = ''; $('q').value = '';
  H.cur = visible().indexOf(e); renderHome(); toast('已新建，状态是“规划中”，镜头稍后由智能体补上');
};
let sx = null;
$('stage').addEventListener('pointerdown', e => { sx = e.clientX; });
$('stage').addEventListener('pointerup', e => { if (sx !== null && Math.abs(e.clientX - sx) > 50) { H.cur += e.clientX < sx ? 1 : -1; renderHome(); } sx = null; });
document.addEventListener('keydown', e => {
  if (window.S.screen !== 'home' || /INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
  if (e.key === 'ArrowLeft') { H.cur--; renderHome(); } else if (e.key === 'ArrowRight') { H.cur++; renderHome(); }
});
document.addEventListener('rolechange', () => renderHome());

function goBack() {
  const m = window.isNarrow(), h = $(m ? 'm-home' : 'home'), ed = $(m ? 'm-edit' : 'edit');
  const go = () => { window.show('home'); h.classList.add('entering'); setTimeout(() => h.classList.remove('entering'), 520); renderHome(); };
  if (reduce()) return go();
  ed.style.transition = 'opacity .3s,transform .3s'; ed.style.opacity = 0; ed.style.transform = 'translateX(56px)';
  setTimeout(() => { go(); ed.style.opacity = ''; ed.style.transform = ''; ed.style.transition = ''; }, 300);
}
window.goBack = goBack;
$('back').onclick = goBack;
document.addEventListener('layoutchange', () => renderHome());
renderHome(true);
})();
