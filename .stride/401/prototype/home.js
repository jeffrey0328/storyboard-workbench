(function () {
'use strict';
const P = window.PROTO;
const $ = id => document.getElementById(id);
const H = window.H = { edits: P.edits.map(e => Object.assign({}, e)), cur: 0, q: '' };
const nodes = new Map();
const reduce = () => matchMedia('(prefers-reduced-motion:reduce)').matches;
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 45% 34%),hsl(' + ((h + 40) % 360) + ' 35% 14%))';

function visible() {
  const q = H.q.trim().toLowerCase();
  const off = window.isOffline && window.isOffline();
  return H.edits.filter(e => !e.archived && window.editVisible(e) && (!off || window.isCached(e.id)) && (!q || e.title.toLowerCase().includes(q)))
    .sort((a, b) => (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0));
}
function mkCard(e) {
  const b = document.createElement('button'); b.type = 'button'; b.className = 'cv gone';
  b.innerHTML = '<div class="cover"><div class="pic"></div><div class="tags"></div></div><div class="meta"><div class="trow"><h3></h3><span class="gear own" role="button" tabindex="0" aria-label="设置" title="设置"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M19.1 4.9 17 7M7 17l-2.1 2.1"/></svg></span></div><span class="sub"></span><br><span class="st"></span></div>';
  const gear = b.querySelector('.gear');
  gear.addEventListener('pointerdown', ev => ev.stopPropagation());
  gear.addEventListener('pointerup', ev => ev.stopPropagation());
  gear.addEventListener('click', ev => { ev.stopPropagation(); const r = gear.getBoundingClientRect(); openMenu(e, r.left, r.bottom + 4); });
  gear.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); ev.stopPropagation(); const r = gear.getBoundingClientRect(); openMenu(e, r.left, r.bottom + 4); } });
  b.addEventListener('contextmenu', ev => { ev.preventDefault(); if (e.owner === window.S.role) openMenu(e, ev.clientX, ev.clientY); });
  b.onclick = () => { const l = visible(); if (l[H.cur] === e) openEdit(e); else { H.cur = l.indexOf(e); renderHome(); } };
  $('stage').appendChild(b); nodes.set(e.id, b); return b;
}
let menuEdit = null;
const menu = $('cmenu');
function closeMenu() { menuEdit = null; menu.hidden = true; }
function openMenu(e, x, y) {
  menuEdit = e; menu.querySelector('[data-act=pin]').textContent = e.pinned ? '取消置顶' : '置顶';
  menu.hidden = false;
  const a = $('app').getBoundingClientRect();
  menu.style.left = Math.max(6, Math.min(x - a.left, a.width - menu.offsetWidth - 6)) + 'px';
  menu.style.top = Math.max(6, Math.min(y - a.top, a.height - menu.offsetHeight - 6)) + 'px';
  menu.querySelector('button').focus();
}
menu.addEventListener('click', async ev => {
  const act = ev.target.dataset.act, c = menuEdit; if (!act || !c) return; closeMenu();
  if (!window.netGuard()) return;
  if (act === 'rename') { const v = await window.ask('改个名字', c.title); if (v) { c.title = v; renderHome(); toast('已改名'); } }
  else if (act === 'pin') { c.pinned = !c.pinned; H.cur = visible().indexOf(c); renderHome(); toast(c.pinned ? '已置顶，排到最前面' : '已取消置顶'); }
  else { c.archived = true; renderHome(); toast('已归档，不再出现在轮播里'); }
});
document.addEventListener('pointerdown', ev => { if (!menu.hidden && !menu.contains(ev.target) && !ev.target.closest('.gear')) closeMenu(); });
document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && !menu.hidden) closeMenu(); });
$('stage').addEventListener('wheel', closeMenu, { passive: true });
function renderHome(reset) {
  if (window.isNarrow()) return window.renderMHome && window.renderMHome(reset);
  const l = visible();
  if (reset) H.cur = 0;
  H.cur = Math.max(0, Math.min(H.cur, l.length - 1));
  const keep = new Set(l.map(e => e.id));
  nodes.forEach((n, id) => { if (!keep.has(id)) { n.classList.add('gone'); n.classList.remove('cur'); } });
  l.forEach((e, i) => {
    const n = nodes.get(e.id) || mkCard(e), o = i - H.cur;
    const pic = n.querySelector('.pic'); pic.style.background = cover(e.hue); n.querySelector('.cover').style.setProperty('--r', window.ratioNum(e.ratio));
    /* 来源小标记：自己的剪辑不加标；被邀请进的标「受邀 · 谁」 */
    const src = e.owner !== window.S.role ? '<span class="tag inv">受邀 · ' + window.ownerNameOf(e) + '</span>' : '';
    n.querySelector('.tags').innerHTML = (e.pinned ? '<span class="tag">置顶</span>' : '') + '<span class="tag gray">' + e.ratio + '</span>' + src + (window.isOffline && window.isOffline() ? '<span class="tag off">离线可看</span>' : '');
    n.querySelector('.gear').hidden = e.owner !== window.S.role; /* 只能整理自己的剪辑 */
    n.querySelector('h3').textContent = e.title;
    n.querySelector('.sub').textContent = e.shots ? e.shots + ' 镜 · ' + e.dur + ' · ' + e.updated : '还没有镜头 · ' + e.updated;
    const st = n.querySelector('.st'); st.textContent = e.status; st.className = 'st s-' + e.status;
    n.classList.toggle('cur', o === 0);
    n.classList.toggle('gone', Math.abs(o) > 2);
    n.style.zIndex = 10 - Math.abs(o);
    n.style.filter = 'brightness(' + (1 - 0.2 * Math.min(2, Math.abs(o))) + ')';
    n.style.transform = 'translate(-50%,-50%) translateX(' + (o * 128) + '%) translateZ(' + (-Math.abs(o) * 150) + 'px) rotateY(' + (-o * 24) + 'deg) scale(' + (o === 0 ? 1.08 : 0.92) + ')';
    n.tabIndex = o === 0 ? 0 : -1;
  });
  $('empty').classList.toggle('hide', l.length > 0);
  if (!l.length) {
    const a = window.accountOf();
    const isOwner = window.S.role === 'owner' || window.S.role === 'registered';
    const noMine = !window.ownEdits().length && !(a && (a.grants || []).length);
    if (window.isOffline && window.isOffline()) {
      $('empty').textContent = '离线中：没有已缓存的剪辑，联网看过之后才能离线看';
    } else if (isOwner && noMine) {
      /* 注册即主人：空首页给新建引导，能直接新建第一条 */
      $('empty').innerHTML = '这是你自己的剪辑空间，现在还没有剪辑。<br>新建第一条，镜头稍后由智能体补上。<br><button class="btn" type="button" id="empty-new">新建第一条剪辑</button>';
      $('empty-new').onclick = createEdit;
    } else if (!isOwner && !(a && (a.grants || []).length)) {
      $('empty').textContent = '还没有可见的剪辑：等邀请你的主人勾选给你，这里就会出现';
    } else {
      $('empty').textContent = '没有符合的剪辑';
    }
  }
  $('count').textContent = l.length ? (H.cur + 1) + ' / ' + l.length : '';
  closeMenu();
}
window.renderHome = renderHome;

window.openEdit = openEdit;
function openEdit(e) {
  window.cacheAdd(e); /* 联网时看过即缓存（离线样子靠它） */
  const go = () => { window.show('edit'); window.openEditor(e); };
  const h = $(window.isNarrow() ? 'm-home' : 'home');
  if (reduce()) return go();
  h.style.transition = 'opacity .3s,transform .3s'; h.style.opacity = 0; h.style.transform = 'translateX(-56px)';
  setTimeout(() => { go(); h.style.opacity = ''; h.style.transform = ''; h.style.transition = ''; }, 300);
}

$('prev').onclick = () => { H.cur--; renderHome(); };
$('next').onclick = () => { H.cur++; renderHome(); };
$('q').addEventListener('input', () => { H.q = $('q').value; H.cur = 0; renderHome(); });
/* 新建剪辑：归当前主人自己（注册者注册后就是主人，能新建自己的第一条） */
async function createEdit() {
  if (!window.netGuard()) return;
  const v = await window.ask('新剪辑叫什么？（只需要一个名字）', '');
  if (!v) return;
  const e = { id: 'n' + Date.now(), ratio: '16:9', title: v, status: '规划中', shots: 0, dur: '—', pinned: false, archived: false, hue: Math.floor(Math.random() * 360), updated: '刚刚', owner: window.S.role };
  P.edits.unshift(e); H.edits.unshift(e); H.q = ''; $('q').value = '';
  H.cur = visible().indexOf(e); renderHome(); toast('已新建，状态是“规划中”，镜头稍后由智能体补上');
  document.dispatchEvent(new Event('editschange'));
}
window.createEdit = createEdit;
$('new-edit').onclick = createEdit;
let sx = null;
$('stage').addEventListener('pointerdown', e => { sx = e.clientX; });
$('stage').addEventListener('pointerup', e => { if (sx !== null && Math.abs(e.clientX - sx) > 50) { H.cur += e.clientX < sx ? 1 : -1; renderHome(); } sx = null; });
document.addEventListener('keydown', e => {
  if (window.S.screen !== 'home' || /INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
  if (e.key === 'ArrowLeft') { H.cur--; renderHome(); } else if (e.key === 'ArrowRight') { H.cur++; renderHome(); }
});
document.addEventListener('rolechange', () => renderHome());
document.addEventListener('grantschange', () => renderHome());
document.addEventListener('cachechange', () => renderHome());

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
