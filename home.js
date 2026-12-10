/* 首页逻辑：轮播、搜索（名字+口播稿全文）、查看全部、新建/改名/置顶/归档。
   轮播卡片、设置菜单、加号、滚轮换用已验收原型的实现；搜索/loadOne/chips/查看全部保留原有行为。 */
(function () {
'use strict';
const $ = id => document.getElementById(id);
const F = window.FAKE;
const API = window.SBW;
const { offline } = API;
const reduce = matchMedia('(prefers-reduced-motion:reduce)').matches;
const STATUS = ['规划中', '待审阅', '返工中', '已通过'];
const DATES = [['all', '全部日期'], ['today', '今天'], ['week', '本周'], ['month', '本月'], ['custom', '自选范围']];
const state = { q: '', status: '', date: 'all', from: '', to: '', layout: 'wall', view: 'home' };
const esc = window.escapeText;
const fmtDur = s => Math.floor(s / 60) + ' 分 ' + Math.round(s % 60) + ' 秒';
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 45% 34%),hsl(' + ((h + 40) % 360) + ' 35% 14%))';
const hueOf = id => { let h = 0; for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) % 360; return h; };

/* ---------- 数据：EDITS 行 + sb-new 新建 + sb-meta 覆盖层 ---------- */
const items = offline ? (window.EDITS || []).map(e => {
  const m = F.metaFor(e.id);
  return {
    id: e.id, title: m.title || e.title, status: m.status || e.status || '', created: e.created || '', updated: e.updated || e.created || '',
    pinned: !!m.pinned, archived: !!m.archived,
    shots: 0, dur: 0, frames: [], lines: [], text: (m.title || e.title || '').toLowerCase(),
    isNew: false, loaded: false, hue: hueOf(e.id), ratioLabel: '16:9', ratioN: 16 / 9
  };
}) : [];
if (offline) F.getNews().forEach(n => {
  const m = F.metaFor(n.id);
  items.unshift({
    id: n.id, title: m.title || n.title, status: m.status || '规划中', created: n.created, updated: n.updated,
    pinned: !!m.pinned, archived: !!m.archived,
    shots: 0, dur: 0, frames: [], lines: [], text: (m.title || n.title).toLowerCase(),
    isNew: true, loaded: true, hue: n.hue, ratioLabel: n.ratio || '16:9', ratioN: F.ratioNum(n.ratio || '16:9')
  });
});
window.H = { edits: items, cur: 0, q: '', fmtDur: fmtDur };

async function readMedia(id, known) {
  const media = { frames: [], lines: [], ratioLabel: '16:9', ratioN: 16 / 9 };
  try {
    const detail = known || await API.getEdit(id);
    if (detail.archived) return null;
    const ed = detail.edit;
    if (!ed) return media;
    const base = API.mediaBase(id);
    media.frames = (ed.shots || []).flatMap(shot => (shot.frames || []).map(frame => API.frame(base, frame[0])));
    media.lines = (ed.subs || []).map(sub => sub[2]).concat((ed.shots || []).map(shot => shot.sub)).filter(line => typeof line === 'string');
    const [w, h] = String(ed.ratio || '').split(':').map(Number);
    if (w > 0 && h > 0 && Number.isFinite(w / h)) {
      media.ratioN = w / h;
      media.ratioLabel = w + ':' + h;
    } else {
      media.probe = true;
    }
  } catch (error) {
    if (error.status === 401) throw error;
    if (error.status === 404) return null;
    media.detailError = true;
  }
  return media;
}

async function loadServerHome(known, reuse = false) {
  const { edits } = await API.listEdits();
  const byId = reuse ? new Map(items.map(it => [it.id, it])) : new Map();
  const rows = await Promise.all(edits.map(async row => {
    const it = byId.get(row.id);
    const cached = it && !it.detailError && it.shots === row.shot_count && it.dur === row.duration;
    const detail = known?.id === row.id && (known.edit?.shots?.length || 0) === row.shot_count &&
      (known.edit?.D ?? null) === row.duration ? known : null;
    return { row, it, media: cached ? undefined : await readMedia(row.id, detail) };
  }));
  // Wait for all reads before changing any object shared by the two views.
  const selectedId = reuse ? filtered()[cur]?.id : null;
  const next = rows.filter(({ media }) => media !== null).map(({ row, it, media }) => {
    const item = it || { hue: hueOf(row.id), loaded: true };
    if (media) {
      const { probe, detailError = false, ...details } = media;
      Object.assign(item, details, { detailError });
      if (probe) probeRatio(item);
    }
    Object.assign(item, row, { shots: row.shot_count, dur: row.duration });
    item.text = (item.title + ' ' + item.lines.join(' ')).toLowerCase();
    return item;
  });
  items.splice(0, items.length, ...next);
  $('empty').textContent = $('m-none').textContent = items.length ? '没有符合的剪辑' : '后台还没有剪辑。';
  return selectedId;
}
window.loadServerHome = loadServerHome;

function loadOne(it) {
  return new Promise(res => {
    delete window.EDIT;
    const s = document.createElement('script');
    s.src = 'edits/' + it.id + '/edit.js';
    s.onload = s.onerror = () => {
      const ED = window.EDIT;
      it.loaded = true;
      if (ED) {
        it.shots = ED.shots.length; it.dur = ED.D;
        it.frames = ED.shots.reduce((a, sh) => a.concat(sh.frames.map(f => 'edits/' + it.id + '/frames/' + f[0] + '.jpg')), []);
        it.lines = ED.subs.map(x => x[2]).concat(ED.shots.map(sh => sh.sub));
        it.text = (it.title + ' ' + it.lines.join(' ')).toLowerCase();
        probeRatio(it);
      }
      s.remove(); res();
    };
    document.head.appendChild(s);
  });
}
/* 画面比例由首帧图片推出（决定 6）：读取失败按 16:9 */
function probeRatio(it) {
  if (!it.frames[0]) return;
  const im = new Image();
  const frame = it.frames[0];
  im.onload = () => {
    if (it.frames[0] !== frame || !im.naturalWidth || !im.naturalHeight) return;
    it.ratioN = im.naturalWidth / im.naturalHeight;
    let w = im.naturalWidth, h = im.naturalHeight;
    while (h) [w, h] = [h, w % h];
    const n = im.naturalWidth / w, d = im.naturalHeight / w;
    it.ratioLabel = d > 20 ? it.ratioN.toFixed(1) + ':1' : n + ':' + d;
    layout();
    if (window.isNarrow() && window.renderMHome) window.renderMHome(false);
    if (state.view === 'all') renderAll();
  };
  im.src = frame;
}

/* ---------- 筛选与排序（决定 9：置顶优先、其余按 updated 降序） ---------- */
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
  const list = items.filter(it => !it.archived && (!q || it.text.includes(q)) && (!state.status || it.status === state.status) && dateOk(it));
  return offline ? list.sort((a, b) => (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0) || (b.updated || '').localeCompare(a.updated || '')) : list;
}
window.HFiltered = filtered;

/* ---------- 轮播卡片（原型实现） ---------- */
const stage = $('stage');
const nodes = new Map();
let cur = 0;
let returnEdit;
try {
  returnEdit = sessionStorage.getItem('sb-return-edit');
  sessionStorage.removeItem('sb-return-edit');
} catch (e) { /* 无存储时从第一张开始 */ }
function subText(it) {
  if (it.detailError) return '剪辑详情暂时无法读取';
  if (!it.loaded) return '读取中';
  if (!it.shots) return '还没有镜头 · ' + it.updated;
  return it.shots + ' 镜 · ' + fmtDur(it.dur) + ' · ' + it.updated;
}
function mkCard(it) {
  const b = document.createElement('button'); b.type = 'button'; b.className = 'cv gone';
  b.innerHTML = '<div class="cover"><div class="pic"></div><div class="tags"></div></div><div class="meta"><div class="trow"><h3></h3><span class="gear own" role="button" tabindex="0" aria-label="设置" title="设置"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M19.1 4.9 17 7M7 17l-2.1 2.1"/></svg></span></div><span class="sub"></span><br><span class="st"></span></div>';
  const gear = b.querySelector('.gear');
  gear.addEventListener('pointerdown', ev => ev.stopPropagation());
  gear.addEventListener('pointerup', ev => ev.stopPropagation());
  gear.addEventListener('click', ev => { ev.stopPropagation(); const r = gear.getBoundingClientRect(); openMenu(it, r.left, r.bottom + 4); });
  gear.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); ev.stopPropagation(); const r = gear.getBoundingClientRect(); openMenu(it, r.left, r.bottom + 4); } });
  b.addEventListener('contextmenu', ev => { ev.preventDefault(); if (window.S.role === 'owner') openMenu(it, ev.clientX, ev.clientY); });
  b.onclick = () => { if (dragged) return; const l = filtered(); if (l[cur] === it) openEdit(it); else { const p = l.indexOf(it); if (p >= 0) { cur = p; layout(); } } };
  stage.appendChild(b); nodes.set(it, b); return b;
}
function fillCard(b, it) {
  const pic = b.querySelector('.pic');
  pic.style.backgroundImage = it.frames[0] ? 'url(\'' + it.frames[0] + '\')' : cover(it.hue);
  pic.classList.toggle('has', !!it.frames[0]);
  b.querySelector('.cover').style.setProperty('--r', it.ratioN);
  b.querySelector('.tags').innerHTML = (it.pinned ? '<span class="tag">置顶</span>' : '') + '<span class="tag gray">' + esc(it.ratioLabel) + '</span>' +
    (window.isOfflineNet && window.isOfflineNet() ? '<span class="tag off">离线可看</span>' : '');
  b.querySelector('h3').textContent = it.title;
  b.querySelector('.sub').textContent = subText(it);
  const st = b.querySelector('.st'); st.textContent = it.status; st.className = 'st s-' + (it.status || '规划中');
}
/* 新主人的空首页：一条剪辑都没有时给「新建第一条」引导；有剪辑或被筛空时不显示引导 */
function updateEmpty(count) {
  const empty = $('empty');
  empty.classList.toggle('hide', count > 0);
  const btn = $('empty-create');
  if (btn) btn.style.pointerEvents = count > 0 ? 'none' : 'auto';
  if (window.isOfflineNet && window.isOfflineNet()) {
    /* 离线首页：只列已缓存的剪辑；一条都没有时说明要先联网看过 */
    if (btn) btn.remove();
    empty.textContent = count ? '没有符合的剪辑' : '离线中：没有已缓存的剪辑，联网看过之后才能离线看';
    return;
  }
  if (count > 0 || offline) return;
  const ownerEmpty = window.S.role === 'owner' && !items.length;
  if (ownerEmpty && !btn) {
    empty.innerHTML = '这是你自己的剪辑空间，现在还没有剪辑。<br>新建第一条，镜头稍后由智能体补上。<br><button class="btn" type="button" id="empty-create" style="pointer-events:auto;margin-top:12px">新建第一条</button>';
    $('empty-create').onclick = () => newButton.onclick();
  } else if (!ownerEmpty && btn) {
    empty.textContent = items.length ? '没有符合的剪辑' : '后台还没有剪辑。';
  }
}
function layout() {
  const fl = filtered();
  const visible = new Set(fl);
  const active = new Set(items);
  cur = Math.max(0, Math.min(cur, fl.length - 1));
  nodes.forEach((n, it) => {
    if (!visible.has(it)) {
      n.classList.add('gone');
      n.classList.remove('cur');
      n.tabIndex = -1;
      n.inert = true;
    }
    if (!active.has(it)) {
      nodes.delete(it);
      // Keep the old card in place until its fade has finished.
      Promise.allSettled(n.getAnimations().map(animation => animation.finished)).then(() => n.remove());
    }
  });
  fl.forEach((it, i) => {
    const n = nodes.get(it) || mkCard(it), o = i - cur;
    fillCard(n, it);
    n.classList.toggle('cur', o === 0);
    n.classList.toggle('gone', Math.abs(o) > 2);
    n.inert = Math.abs(o) > 2;
    n.style.zIndex = 10 - Math.abs(o);
    n.style.filter = 'brightness(' + (1 - 0.2 * Math.min(2, Math.abs(o))) + ')';
    n.style.transform = 'translate(-50%,-50%) translateX(' + (o * 128) + '%) translateZ(' + (-Math.abs(o) * 150) + 'px) rotateY(' + (-o * 24) + 'deg) scale(' + (o === 0 ? 1.08 : 0.92) + ')';
    n.tabIndex = o === 0 ? 0 : -1;
  });
  updateEmpty(fl.length);
  $('count').textContent = fl.length ? (cur + 1) + ' / ' + fl.length : '';
  $('prev').disabled = cur <= 0; $('next').disabled = cur >= fl.length - 1;
  closeMenu();
}
function renderHome(reset) {
  const selected = returnEdit;
  if (window.isNarrow() && !window.renderMHome) return;
  returnEdit = null;
  if (window.isNarrow()) return window.renderMHome(reset || !!selected, selected);
  if (reset || selected) cur = filtered().findIndex(it => it.id === selected);
  layout();
}
window.renderHome = renderHome;
window.editSummary = subText;

/* ---------- 卡片设置菜单：改名、置顶、归档 ---------- */
let menuEdit = null;
const menu = $('cmenu');
function closeMenu() { menuEdit = null; menu.hidden = true; }
function openMenu(it, x, y) {
  if (!canManage() || managementBusy || unreadList) return;
  menuEdit = it; menu.querySelector('[data-act=pin]').textContent = it.pinned ? '取消置顶' : '置顶';
  menu.hidden = false;
  const a = $('app').getBoundingClientRect();
  menu.style.left = Math.max(6, Math.min(x - a.left, a.width - menu.offsetWidth - 6)) + 'px';
  menu.style.top = Math.max(6, Math.min(y - a.top, a.height - menu.offsetHeight - 6)) + 'px';
  menu.querySelector('button').focus();
}
menu.addEventListener('click', async ev => {
  const act = ev.target.dataset.act, c = menuEdit; if (!act || !c) return; closeMenu();
  if (!offline) {
    await manage(async () => {
      if (act === 'rename') {
        const title = await window.ask('改个名字', c.title);
        if (title && canManage()) await saveEdit({ title }, c.id, '已改名');
      } else if (act === 'pin') {
        await saveEdit({ pinned: !c.pinned }, c.id, c.pinned ? '已取消置顶' : '已置顶');
      } else if (act === 'archive') {
        await saveEdit({ archived: true }, c.id, '已归档，不再出现在首页');
      }
    });
    return;
  }
  if (act === 'rename') { const v = await window.ask('改个名字', c.title); if (v) { c.title = v; c.text = (v + ' ' + c.lines.join(' ')).toLowerCase(); F.setMeta(c.id, { title: v }); renderHome(); if (state.view === 'all') renderAll(); toast2('已改名'); } }
  else if (act === 'pin') { c.pinned = !c.pinned; F.setMeta(c.id, { pinned: c.pinned }); cur = filtered().indexOf(c); renderHome(); toast2(c.pinned ? '已置顶，排到最前面' : '已取消置顶'); }
  else { c.archived = true; F.setMeta(c.id, { archived: true }); renderHome(); if (state.view === 'all') renderAll(); toast2('已归档，不再出现在轮播里'); }
});
document.addEventListener('pointerdown', ev => { if (!menu.hidden && !menu.contains(ev.target) && !ev.target.closest('.gear')) closeMenu(); });
document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && !menu.hidden) closeMenu(); });
stage.addEventListener('wheel', closeMenu, { passive: true });
const toast2 = msg => window.toast(msg);

const newButton = $('new-edit');
const listNotice = $('list-notice');
const listRetry = $('list-retry');
let managementBusy = false;
let unreadList = null;

function canManage() {
  return window.S.role === 'owner' && !window.isNarrow() && ['home', 'allv'].includes(window.S.screen);
}

function setListNotice(message) {
  $('list-message').textContent = message;
  listNotice.hidden = !message;
}

async function manage(action, retry = false) {
  if (!window.netGuard()) return; // 离线只读：新建/改名/置顶/归档需要联网
  if (managementBusy || (retry ? !unreadList : !canManage() || unreadList)) return;
  managementBusy = true;
  newButton.disabled = listRetry.disabled = true;
  try {
    await action();
  } finally {
    managementBusy = false;
    newButton.disabled = !!unreadList;
    listRetry.disabled = false;
  }
}

function loginAgain() {
  unreadList = null;
  setListNotice('');
  showView('home');
  window.toAuth('login');
  toast2('登录已失效，请重新登录。');
}

function updateHome(createdId, selectedId) {
  const created = items.find(it => it.id === createdId);
  if (created) {
    if (state.q && !created.text.includes(state.q.trim().toLowerCase())) $('q').value = state.q = '';
    if (state.status && state.status !== created.status) state.status = '';
    if (!dateOk(created)) state.date = 'all';
    renderChips();
    selectedId = createdId;
  }
  const position = filtered().findIndex(it => it.id === selectedId);
  if (position >= 0) cur = position;
  layout();
  if (state.view === 'all') renderAll();
  if (window.isNarrow()) window.renderMHome(true, selectedId);
}

async function rereadList(known) {
  const { createdId, message } = unreadList;
  let selectedId;
  try {
    selectedId = await loadServerHome(known, true);
  } catch (error) {
    if (error.status === 401) return loginAgain();
    setListNotice((message ? message + '，但列表读取失败。' : '无法确认操作是否已保存。') + '请重新读取列表。');
    return;
  }
  unreadList = null;
  setListNotice('');
  updateHome(createdId, selectedId);
  toast2(message || '列表已重新读取，请查看操作结果。');
}

async function saveEdit(change, id, message) {
  let saved;
  try {
    saved = id ? await API.updateEdit(id, change) : await API.createEdit(change.title);
  } catch (error) {
    if (error.status === 401) return loginAgain();
    if (error.status >= 400 && error.status < 500) return toast2('保存失败：' + error.message);
    unreadList = {};
    setListNotice('无法确认操作是否已保存。请先重新读取列表。');
    return;
  }
  unreadList = { createdId: id ? null : saved.id, message };
  await rereadList(saved);
}

listRetry.onclick = () => manage(() => rereadList(), true);

/* ---------- 打开剪辑 ---------- */
function openEdit(it) { window.goTo('edit.html?edit=' + encodeURIComponent(it.id)); }
window.openEdit = openEdit;

/* ---------- 新建 ---------- */
newButton.onclick = async () => {
  if (!offline) {
    await manage(async () => {
      const title = await window.ask('新剪辑叫什么？（只需要一个名字）', '');
      if (title && canManage()) await saveEdit({ title }, null, '已新建，状态是“规划中”');
    });
    return;
  }
  const v = await window.ask('新剪辑叫什么？（只需要一个名字）', '');
  if (!v) return;
  const n = F.addNew(v);
  const it = { id: n.id, title: n.title, status: '规划中', created: n.created, updated: n.updated, pinned: false, archived: false,
    shots: 0, dur: 0, frames: [], lines: [], text: n.title.toLowerCase(), isNew: true, loaded: true, hue: n.hue, ratioLabel: '16:9', ratioN: 16 / 9 };
  items.unshift(it); state.q = ''; $('q').value = '';
  cur = filtered().indexOf(it);
  renderHome(); if (state.view === 'all') renderAll();
  toast2('已新建，状态是“规划中”，镜头稍后由智能体补上');
};

/* 手机空首页引导：跟着空态提示的显隐走，只有主人一条剪辑都没有时显示按钮；
   点击打开与加号相同的新建对话框（窄宽度下绕过 canManage，直接走同一个保存流程） */
function updateMEmpty() {
  const show = !offline && !(window.isOfflineNet && window.isOfflineNet()) && !$('m-none').hidden && window.S.role === 'owner' && !items.length;
  $('m-empty-create').hidden = !show;
  if (show) $('m-none').textContent = '这是你自己的剪辑空间，现在还没有剪辑。新建第一条，镜头稍后由智能体补上。';
}
new MutationObserver(updateMEmpty).observe($('m-none'), { attributes: true, attributeFilter: ['hidden'] });
document.addEventListener('rolechange', updateMEmpty);
$('m-empty-create').onclick = async () => {
  if (offline || managementBusy || unreadList || !window.netGuard()) return;
  managementBusy = true;
  newButton.disabled = listRetry.disabled = true;
  try {
    const title = await window.ask('新剪辑叫什么？（只需要一个名字）', '');
    if (title) await saveEdit({ title }, null, '已新建，状态是“规划中”');
  } finally {
    managementBusy = false;
    newButton.disabled = !!unreadList;
    listRetry.disabled = false;
  }
};

/* ---------- 翻页、搜索、拖动、滚轮 ---------- */
$('prev').onclick = () => { cur--; layout(); };
$('next').onclick = () => { cur++; layout(); };
$('q').addEventListener('input', () => { state.q = $('q').value; refresh(); });
let dragged = false;
(function () {
  let x0 = null, id = null;
  stage.addEventListener('pointerdown', e => { x0 = e.clientX; id = e.pointerId; dragged = false; });
  stage.addEventListener('pointermove', e => {
    if (x0 === null || e.pointerId !== id) return;
    if (Math.abs(e.clientX - x0) > 8) dragged = true;
  });
  const end = e => {
    if (x0 === null) return;
    const dx = e.clientX - x0; x0 = null;
    if (dragged && Math.abs(dx) > 50) { cur += dx < 0 ? 1 : -1; layout(); }
    setTimeout(() => { dragged = false; }, 0);
  };
  stage.addEventListener('pointerup', end); stage.addEventListener('pointercancel', end);
})();
/* 首页轮播滚轮（原型 wheel.js 的 acc/lock 段并入本文件，决定 13） */
let acc = 0, lock = 0;
stage.addEventListener('wheel', e => {
  if (state.view !== 'home' || window.isNarrow()) return;
  e.preventDefault();
  const now = performance.now();
  if (now < lock) { acc = 0; return; }
  acc += Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
  if (Math.abs(acc) < 40) return;
  cur += acc > 0 ? 1 : -1; layout(); acc = 0; lock = now + 380;
}, { passive: false });
document.addEventListener('keydown', e => {
  if (state.view !== 'home' || window.S.screen !== 'home' || window.isNarrow()) return;
  if (/INPUT|TEXTAREA/.test((document.activeElement || {}).tagName || '')) return;
  if (e.key === 'ArrowLeft') { cur--; layout(); }
  else if (e.key === 'ArrowRight') { cur++; layout(); }
  else if (e.key === 'Enter' && e.target.tagName !== 'BUTTON') { const it = filtered()[cur]; if (it) openEdit(it); }
});
document.addEventListener('rolechange', () => renderHome(false));
document.addEventListener('layoutchange', () => renderHome(false));
window.addEventListener('resize', () => layout());
/* 网络状态变化（任务 410）：断网时列表换成已缓存的剪辑并挂离线标记，
   恢复联网时重新读真实列表。读取失败就保持现状，只刷新标记与空态文案。 */
document.addEventListener('netchange', () => {
  if (offline || !['home', 'allv'].includes(window.S.screen)) return;
  const rerender = () => { renderHome(false); if (state.view === 'all') renderAll(); };
  loadServerHome(null, true).then(rerender).catch(rerender);
});

/* ---------- 查看全部（原有实现保留） ---------- */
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
function statusTag(it) { return it.status ? '<span class="st s-' + esc(it.status) + '">' + esc(it.status) + '</span>' : ''; }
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

function showView(v) {
  state.view = v;
  const tools = document.querySelector('.tools');
  if (v === 'all') {
    /* 原有行为：搜索框在两个视图共用。查看全部时把它移到本页顶部，返回时移回轮播下方 */
    if (tools.parentElement !== $('allv')) $('allv').prepend(tools);
    $('home').classList.add('off'); $('allv').classList.remove('off'); window.S.screen = 'allv';
    renderAll();
  } else {
    if (tools.parentElement !== $('home')) $('home').insertBefore(tools, $('cmenu'));
    window.show('home'); layout();
  }
}
$('open-all').onclick = () => showView('all');
$('back-home').onclick = () => showView('home');

function tile(it, i) {
  const t = document.createElement('button'); t.type = 'button'; t.className = 'tile';
  t.style.animationDelay = Math.min(i, 12) * 35 + 'ms';
  t.innerHTML = '<div class="cover"></div>' +
    '<div class="meta"><h3>' + mark(it.title) + '</h3><div class="sub"></div>' + statusTag(it) + snippet(it) + '</div>';
  const coverEl = t.firstChild; let timer = null, k = 0;
  if (it.frames[0]) coverEl.style.backgroundImage = 'url(\'' + it.frames[0] + '\')';
  t.querySelector('.sub').textContent = offline
    ? (it.shots ? fmtDur(it.dur) + ' · ' + it.shots + ' 镜' : (it.isNew ? '' : '读取中')) + (it.updated ? ' · ' + it.updated : '')
    : subText(it);
  t.onmouseenter = () => {
    if (it.frames.length < 2 || reduce) return;
    timer = setInterval(() => {
      if (!t.isConnected) return clearInterval(timer);
      k = (k + 1) % it.frames.length;
      coverEl.style.backgroundImage = 'url(\'' + it.frames[k] + '\')';
    }, 700);
  };
  t.onmouseleave = () => { clearInterval(timer); k = 0; if (it.frames[0]) coverEl.style.backgroundImage = 'url(\'' + it.frames[0] + '\')'; };
  t.onclick = () => openEdit(it);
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
    const its = fl.filter(it => !g || groupName(it) === g); if (!its.length) return;
    if (g) { const h = document.createElement('div'); h.className = 'grp'; h.textContent = g + '（' + its.length + '）'; box.appendChild(h); }
    const wall = document.createElement('div'); wall.className = 'wall';
    its.forEach(it => wall.appendChild(tile(it, n++))); box.appendChild(wall);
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
  if (window.renderMHome) window.renderMHome(true);
}

/* ---------- 设置页账号自助（任务 407）：改显示名、改密码，真实接后台。
   空名字本地先拦「请填显示名」；重名、旧密码不对、密码太短等由后台返回中文错误，写进错误提示。
   电脑与手机两套控件（'' 与 'm-' 前缀）同一套逻辑。缓存管理与受邀者/Agent 专区由后续任务加入。 ---------- */
let settingsBusy = false;

async function saveAccountName(prefix) {
  if (settingsBusy || !window.netGuard()) return;
  const err = $(prefix + 'st-name-err');
  const value = $(prefix + 'st-name').value.trim();
  if (!value) { err.textContent = '请填显示名'; return; }
  settingsBusy = true;
  try {
    const { user: renamed } = await API.rename(value);
    err.textContent = '';
    const who = $(prefix + 'st-who');
    if (who) who.textContent = '当前身份：' + renamed.name;
    if (window.renameUser) window.renameUser(renamed.name);
  } catch (error) {
    err.textContent = error.message;
  } finally {
    settingsBusy = false;
  }
}

async function saveAccountPassword(prefix) {
  if (settingsBusy || !window.netGuard()) return;
  const err = $(prefix + 'st-pw-err');
  const oldPassword = $(prefix + 'st-pw-old').value;
  const newPassword = $(prefix + 'st-pw-new').value;
  settingsBusy = true;
  try {
    await API.changePassword(oldPassword, newPassword);
    err.textContent = '';
    $(prefix + 'st-pw-old').value = '';
    $(prefix + 'st-pw-new').value = '';
    toast2('密码已更新');
  } catch (error) {
    err.textContent = error.message;
  } finally {
    settingsBusy = false;
  }
}

if ($('st-name')) {
  ['', 'm-'].forEach(prefix => {
    $(prefix + 'st-name-save').onclick = () => saveAccountName(prefix);
    $(prefix + 'st-pw-save').onclick = () => saveAccountPassword(prefix);
  });
}

/* ---------- 成员管理（任务 439）：设置页把「受邀者」（任务 408）与「Agent 成员」（任务 438）
   合并成一个成员管理区，真实接后台。一个列表同时列人类受邀者与 Agent 成员：
   人类行 data-member="u<uid>"、Agent 行 data-member="a<id>"，各带「权限管理」按钮；
   详情人类＝可见剪辑勾选＋级别＋移除，Agent＝可见剪辑勾选＋回调地址/密钥＋删除。
   一个「添加成员」入口（#member-add）开选择窗（#add-mask）：邀请人（#add-human，复用邀请勾选窗）
   或添加 Agent（#add-agent，开 #ag-form）。这里的移除都是整体移除：人类走移除受邀者接口、
   Agent 走删除成员接口，移除后对方无法再访问我的主页；级别来自各剪辑的成员列表（editMembers）。 ---------- */
let invitees = [];
let agents = [];
let openMemberId = null; // 展开详情的成员："u<uid>" 或 "a<id>"
let memberLevels = {}; // { [editId]: { [uid]: level } }

const ownEdits = () => items.filter(it => !it.archived);

/* 级别胶囊：可查看 / 可审阅；off 为真时整体置灰不可点（未勾选这条剪辑或旧式受邀账号） */
function levelSeg(uid, level, editId, off) {
  const btn = (lvl, text) => '<button type="button" data-level="' + lvl + '" data-uid="' + esc(uid) + '" data-edit="' + esc(editId) + '"' +
    (level === lvl ? ' class="on"' : '') + ' aria-pressed="' + (level === lvl) + '">' + text + '</button>';
  return '<span class="seg"' + (off ? ' data-off="1"' : '') + '>' + btn('view', '可查看') + btn('review', '可审阅') + '</span>';
}

async function loadMemberLevels() {
  memberLevels = {};
  if (offline || window.S.role !== 'owner') return;
  await Promise.all(ownEdits().map(async it => {
    try {
      const { members } = await API.editMembers(it.id);
      const map = {};
      (members || []).forEach(m => { if (m.kind === 'human') map[String(m.id)] = m.level; });
      memberLevels[it.id] = map;
    } catch (error) { /* 这条剪辑的级别读不到就不标，不影响勾选 */ }
  }));
}

/* 人类成员行：头像（设置过显示图片，否则名字首字）、名字、ID 与「权限管理」按钮；
   详情＝可见剪辑勾选＋级别胶囊＋移除（整体移除，先确认） */
function memberRowHuman(inv) {
  const open = openMemberId === 'u' + inv.id;
  const face = inv.avatar
    ? '<img src="' + API.avatarUrl(inv.id, window.avatarStamp ? window.avatarStamp() : '') + '" alt="">'
    : esc((inv.name || '?')[0]);
  let html = '<div class="mrow' + (open ? ' open' : '') + '" data-member="u' + esc(inv.id) + '"><div class="mtop">' +
    '<span class="uav" aria-hidden="true">' + face + '</span>' +
    '<div class="minfo"><b>' + esc(inv.name) + '</b><span class="sub">ID ' + esc(inv.id) + '</span></div>' +
    '<button type="button" class="ghost mtoggle" data-act="toggle" data-id="' + esc(inv.id) + '" aria-expanded="' + open + '">' + (open ? '收起' : '权限管理') + '</button></div>';
  if (!open) return html + '</div>';
  const visible = new Set((inv.edits || []).map(e => e.id));
  const mine = ownEdits();
  const legacy = inv.access === 'all'; // 旧式受邀账号全权可审阅，不落授予，不逐条设级别
  html += '<div class="mdetail"><h4>可见剪辑（勾上才能看，取消勾选立即收回；级别决定能做什么）</h4>' +
    (mine.length ? mine.map(it => {
      const checked = visible.has(it.id);
      const level = (memberLevels[it.id] || {})[String(inv.id)] || 'view';
      const seg = legacy ? '' : levelSeg(inv.id, level, it.id, !checked);
      return '<div class="grow"><label class="gck"><input type="checkbox" data-uid="' + esc(inv.id) + '" data-edit="' + esc(it.id) + '"' +
        (checked ? ' checked' : '') + ' aria-label="让 ' + esc(inv.name) + ' 看 ' + esc(it.title) + '"><span>' + esc(it.title) + '</span></label>' + seg + '</div>';
    }).join('') : '<p class="cempty">你还没有自己的剪辑，先新建一条再勾选。</p>') +
    (legacy ? '<p class="sub">旧式受邀账号：全部剪辑可审阅，不需要逐条设级别。</p>'
           : '<p class="sub">可查看：只能看，不能写意见。可审阅：能写意见，也能通过或要求修改。</p>') +
    '<button type="button" class="mdanger" data-act="remove" data-id="' + esc(inv.id) + '">移除这位受邀者</button></div></div>';
  return html;
}

/* Agent 成员行：机器人图标、名字＋Agent 标记、「权限管理」按钮；
   详情＝回调地址/密钥（可复制、密钥可显隐）＋处理的剪辑勾选＋删除（整体移除，先确认） */
const BOT_SVG = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="8" width="16" height="11" rx="3"/><path d="M12 4.5V8"/><circle cx="12" cy="3.5" r="1.3"/><circle cx="9" cy="13.5" r="1.1" fill="currentColor" stroke="none"/><circle cx="15" cy="13.5" r="1.1" fill="currentColor" stroke="none"/><path d="M9.5 16.5h5"/></svg>';
const agShown = {}; // 密钥是否显示：{ [agentId]: true }

function memberRowAgent(ag) {
  const open = openMemberId === 'a' + ag.id;
  let html = '<div class="mrow' + (open ? ' open' : '') + '" data-member="a' + esc(ag.id) + '"><div class="mtop">' +
    '<span class="uav agent" aria-hidden="true">' + BOT_SVG + '</span>' +
    '<div class="minfo"><b>' + esc(ag.name) + '<span class="src">Agent</span></b><span class="sub">写意见、标记处理状态；不能通过或要求修改</span></div>' +
    '<button type="button" class="ghost mtoggle" data-act="toggle" data-id="' + esc(ag.id) + '" aria-expanded="' + open + '">' + (open ? '收起' : '权限管理') + '</button></div>';
  if (!open) return html + '</div>';
  const shown = !!agShown[ag.id];
  const visible = new Set((ag.edits || []).map(e => e.id));
  const mine = ownEdits();
  html += '<div class="mdetail">' +
    '<div class="kv"><span>回调</span><code>' + esc(ag.callback_url) + '</code>' +
    '<button type="button" class="ghost" data-act="copy-agent" data-id="' + esc(ag.id) + '" data-k="url">复制</button></div>' +
    '<div class="kv"><span>密钥</span><code>' + (shown ? esc(ag.secret) : '••••••••••••••••••••') + '</code><span class="kvbtns">' +
    '<button type="button" class="ghost" data-act="toggle-key" data-id="' + esc(ag.id) + '">' + (shown ? '隐藏' : '显示') + '</button>' +
    '<button type="button" class="ghost" data-act="copy-agent" data-id="' + esc(ag.id) + '" data-k="key">复制</button></span></div>' +
    '<h4>处理的剪辑（勾上才会回调它，取消勾选立即收回）</h4>' +
    (mine.length ? mine.map(it =>
      '<label class="gck"><input type="checkbox" data-agent="' + esc(ag.id) + '" data-edit="' + esc(it.id) + '"' +
      (visible.has(it.id) ? ' checked' : '') + ' aria-label="让 Agent 处理 ' + esc(it.title) + '"><span>' + esc(it.title) + '</span></label>'
    ).join('') : '<p class="cempty">你还没有自己的剪辑，先新建一条再勾选。</p>') +
    '<p class="sub">新意见会回调叫醒 Agent，每个 Agent 相互隔离：各用各的地址和密钥，只收到自己剪辑上的意见。</p>' +
    '<button type="button" class="mdanger" data-act="remove-agent" data-id="' + esc(ag.id) + '">移除这个 Agent</button></div></div>';
  return html;
}

/* 电脑与手机各有一个容器（#member-list / #m-member-list）；只渲染当前版面的那个，
   另一个清空，选择器保持唯一 */
function renderMembers() {
  const narrow = window.isNarrow();
  const active = $(narrow ? 'm-member-list' : 'member-list');
  const other = $(narrow ? 'member-list' : 'm-member-list');
  if (other) other.innerHTML = '';
  if (!active) return;
  if (!invitees.length && !agents.length) {
    active.innerHTML = offline
      ? '<p class="cempty">离线演示不连接后台，成员管理要在联网的工作台里用。</p>'
      : '<p class="cempty">还没有成员。点「添加成员」邀请人来看片，或添加 Agent 替你处理意见。</p>';
    return;
  }
  active.innerHTML = invitees.map(memberRowHuman).join('') + agents.map(memberRowAgent).join('');
}

async function loadMembers() {
  if (offline || window.S.role !== 'owner') { invitees = []; agents = []; memberLevels = {}; renderMembers(); return; }
  try {
    const [{ invitees: list }, { agents: alist }] = await Promise.all([API.invitees(), API.agents()]);
    invitees = list || [];
    agents = alist || [];
  } catch (error) {
    if (error.status === 401) return loginAgain();
    return toast2('成员列表读取失败：' + error.message);
  }
  await loadMemberLevels();
  renderMembers();
}

/* 设置页两个容器同一套委托：人类勾选追加/收回、Agent 勾选调整、展开收起详情、移除（先确认） */
document.querySelectorAll('.setbody,.m-setbody').forEach(box => {
  box.addEventListener('change', async e => {
    const ck = e.target.closest('input[data-uid],input[data-agent]'); if (!ck || settingsBusy) return;
    if (!window.netGuard()) { ck.checked = !ck.checked; return; }
    const row = ck.closest('.mrow');
    if (ck.dataset.agent) {
      /* Agent 详情里的剪辑勾选：整体替换这个 Agent 处理的剪辑 */
      const ag = agents.find(x => String(x.id) === ck.dataset.agent); if (!ag) return;
      const aTitle = (ownEdits().find(it => it.id === ck.dataset.edit) || {}).title || ck.dataset.edit;
      const aIds = Array.from(row.querySelectorAll('input[data-agent]')).filter(i => i.checked).map(i => i.dataset.edit);
      settingsBusy = true;
      try {
        await API.setAgentEdits(ag.id, aIds);
        await loadMembers();
        toast2(ck.checked ? 'Agent「' + ag.name + '」会处理「' + aTitle + '」了' : '已收回：「' + aTitle + '」不再回调「' + ag.name + '」');
      } catch (error) {
        if (error.status === 401) return loginAgain();
        ck.checked = !ck.checked;
        toast2('保存失败：' + error.message);
      } finally {
        settingsBusy = false;
      }
      return;
    }
    const uid = ck.dataset.uid, eid = ck.dataset.edit;
    const title = (ownEdits().find(it => it.id === eid) || {}).title || eid;
    const ids = Array.from(row.querySelectorAll('input[data-uid]')).filter(i => i.checked).map(i => i.dataset.edit);
    settingsBusy = true;
    try {
      await API.setInviteeEdits(uid, ids);
      await loadMembers();
      toast2(ck.checked ? '已追加：「' + title + '」对他可见了' : '已收回：「' + title + '」对他不再可见');
    } catch (error) {
      if (error.status === 401) return loginAgain();
      ck.checked = !ck.checked;
      toast2('保存失败：' + error.message);
    } finally {
      settingsBusy = false;
    }
  });
  box.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b || !box.contains(b)) return;
    /* 成员详情里的级别胶囊（任务 438）：可查看 / 可审阅，改完立即生效 */
    if (b.dataset.level) {
      if (settingsBusy || !window.netGuard()) return;
      const uid = b.dataset.uid, eid = b.dataset.edit, level = b.dataset.level;
      const inv = invitees.find(x => String(x.id) === uid); if (!inv) return;
      const title = (ownEdits().find(it => it.id === eid) || {}).title || eid;
      settingsBusy = true;
      try {
        await API.setMemberLevel(eid, uid, level);
        await loadMembers();
        toast2('已把「' + inv.name + '」在「' + title + '」上改为' + (level === 'review' ? '可审阅' : '可查看'));
      } catch (error) {
        if (error.status === 401) return loginAgain();
        toast2('改级别失败：' + error.message);
      } finally {
        settingsBusy = false;
      }
      return;
    }
    const act = b.dataset.act; if (!act) return;
    if ((act === 'remove' || act === 'remove-agent') && !window.netGuard()) return;
    if (act === 'toggle') {
      const row = b.closest('.mrow');
      const key = row ? row.dataset.member : null;
      openMemberId = openMemberId === key ? null : key;
      renderMembers();
    } else if (act === 'remove') {
      /* 设置页的移除＝整体移除：账号删除、会话失效，对方再也无法访问我的主页 */
      const inv = invitees.find(x => String(x.id) === b.dataset.id); if (!inv) return;
      openConfirm('移除受邀者', '移除「' + inv.name + '」后，他立即不能再登录，也无法再访问你的主页和你邀请他看的剪辑；他写过的意见会保留。只想收回某一条剪辑的话，到那条剪辑的成员面板里操作。', async () => {
        try {
          await API.removeInvitee(inv.id);
          if (openMemberId === 'u' + inv.id) openMemberId = null;
          await loadMembers();
          toast2('已移除「' + inv.name + '」');
        } catch (error) {
          if (error.status === 401) return loginAgain();
          toast2('移除失败：' + error.message);
        }
      });
    } else if (act === 'remove-agent') {
      const ag = agents.find(x => String(x.id) === b.dataset.id); if (!ag) return;
      openConfirm('移除 Agent', '移除「' + ag.name + '」后，它的回调地址和密钥立即失效，剪辑上的新意见不再回调它；它写过的意见会保留。只想收回某一条剪辑的话，到那条剪辑的成员面板里操作。', async () => {
        try {
          await API.removeAgent(ag.id);
          if (openMemberId === 'a' + ag.id) openMemberId = null;
          await loadMembers();
          toast2('已移除 Agent「' + ag.name + '」');
        } catch (error) {
          if (error.status === 401) return loginAgain();
          toast2('移除失败：' + error.message);
        }
      });
    } else if (act === 'copy-agent') {
      const ag = agents.find(x => String(x.id) === b.dataset.id); if (!ag) return;
      const text = b.dataset.k === 'key' ? ag.secret : ag.callback_url;
      const label = b.dataset.k === 'key' ? '密钥' : '回调地址';
      try {
        await navigator.clipboard.writeText(text);
        toast2('已复制' + label);
      } catch (err) {
        toast2('无法自动复制，请手动复制' + label);
      }
    } else if (act === 'toggle-key') {
      agShown[b.dataset.id] = !agShown[b.dataset.id];
      renderMembers();
    } else if (act === 'keep') {
      await cacheKeep(b.dataset.id);
    } else if (act === 'clear') {
      await cacheClearOne(b.dataset.id);
    }
  });
});

/* ---------- 添加成员（任务 439）：「添加成员」入口开选择窗（#add-mask）——
   邀请人（#add-human）走邀请勾选窗（#pick-mask，可预勾一条剪辑）；
   添加 Agent（#add-agent）开 #ag-form 弹窗（名字＋回调地址＋勾选剪辑，凭据自动生成）。 ---------- */
function openAddChooser() {
  if (window.S.role !== 'owner') return;
  $('add-mask').hidden = false;
  $('add-x').focus();
}
function closeAddChooser() { $('add-mask').hidden = true; }
$('member-add').onclick = openAddChooser;
$('m-member-add').onclick = openAddChooser;
$('add-x').onclick = closeAddChooser;
$('add-mask').addEventListener('click', e => { if (e.target === $('add-mask')) closeAddChooser(); });
$('add-human').onclick = () => { closeAddChooser(); openInvitePicker(); };
$('add-agent').onclick = () => { closeAddChooser(); openAgentForm(); };

function openAgentForm(pre) {
  if (window.S.role !== 'owner') return;
  $('ag-name').value = '';
  $('ag-url').value = '';
  $('ag-err').textContent = '';
  const mine = ownEdits();
  $('ag-edits').innerHTML = mine.length
    ? mine.map(it =>
        '<label class="gck"><input type="checkbox" data-edit="' + esc(it.id) + '"' + (it.id === pre ? ' checked' : '') +
        ' aria-label="让 Agent 处理 ' + esc(it.title) + '"><span>' + esc(it.title) + '</span></label>').join('')
    : '<p class="cempty">你还没有自己的剪辑，先新建一条再来。</p>';
  $('ag-mask').hidden = false;
  $('ag-name').focus();
}
function closeAgentForm() { $('ag-mask').hidden = true; }
$('ag-x').onclick = closeAgentForm;
$('ag-mask').addEventListener('click', e => { if (e.target === $('ag-mask')) closeAgentForm(); });
$('ag-save').onclick = async () => {
  if (settingsBusy || !window.netGuard()) return;
  const err = $('ag-err');
  const name = $('ag-name').value.trim();
  const url = $('ag-url').value.trim();
  const ids = Array.from(document.querySelectorAll('#ag-edits input:checked')).map(i => i.dataset.edit);
  if (!name) { err.textContent = '请给 Agent 起一个名字。'; return; }
  if (!/^https?:\/\/[^\s]+$/.test(url)) { err.textContent = '回调地址要以 http:// 或 https:// 开头。'; return; }
  if (!ids.length) { err.textContent = '至少勾选一条剪辑，Agent 才知道处理什么。'; return; }
  settingsBusy = true;
  try {
    await API.addAgent(name, url, ids);
    closeAgentForm();
    await loadMembers();
    toast2('已添加 Agent 成员「' + name + '」，回调地址和密钥已自动生成');
  } catch (error) {
    if (error.status === 401) return loginAgain();
    err.textContent = error.message;
  } finally {
    settingsBusy = false;
  }
};

/* ---------- 账号头像（任务 439）：设置页账号区上传/更换头像，存服务器数据目录，
   全局头像、成员列表与这里的预览都显示它，刷新保留；没设置时显示名字首字。
   电脑与手机两套控件（'' 与 'm-' 前缀）同一套逻辑。 ---------- */
function renderAccountAvatar() {
  const u = window.userRef ? window.userRef() : null;
  const has = !offline && u && u.avatar && u.user_id != null;
  const src = has ? API.avatarUrl(u.user_id, window.avatarStamp ? window.avatarStamp() : '') : '';
  ['', 'm-'].forEach(prefix => {
    const box = $(prefix + 'st-avatar');
    if (box) box.innerHTML = has ? '<img src="' + src + '" alt="我的头像">' : esc((window.me() || '主')[0]);
    const file = $(prefix + 'st-avatar-file');
    if (file) file.disabled = offline;
  });
}

async function uploadAvatar(fileInput, prefix) {
  const f = fileInput.files && fileInput.files[0];
  fileInput.value = ''; /* 清掉选择，允许再传同一张 */
  if (!f) return;
  const err = $(prefix + 'st-avatar-err');
  if (err) err.textContent = '';
  if (!/^image\/(png|jpeg|webp)$/.test(f.type)) {
    if (err) err.textContent = '头像只支持 PNG、JPEG 或 WebP 图片。';
    return;
  }
  if (f.size > 2 * 1024 * 1024) {
    if (err) err.textContent = '头像图片要在 2 MB 以内。';
    return;
  }
  if (!window.netGuard()) return;
  let data;
  try {
    data = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(new Error('读取图片失败，请换一张再试。'));
      reader.readAsDataURL(f);
    });
  } catch (error) {
    if (err) err.textContent = error.message;
    return;
  }
  try {
    const res = await API.setAvatar(data);
    if (window.bumpAvatar) window.bumpAvatar(res && res.avatar);
    renderAccountAvatar();
    toast2('头像已更新');
  } catch (error) {
    if (error.status === 401) return loginAgain();
    if (err) err.textContent = error.message || '头像上传失败，请重试。';
  }
}
['', 'm-'].forEach(prefix => {
  const file = $(prefix + 'st-avatar-file');
  if (file) file.onchange = () => uploadAvatar(file, prefix);
});

/* ---------- 缓存管理（任务 411）：设置页缓存区，接 #28 暴露的 service worker 账本接口
   （API.cache.list/pin/clear/clearAll）。列已缓存剪辑的名字、占用与缓存时间，可标记保留、
   单条清理、全部清理；总占用与上限来自同一份账本。都是本机操作，离线也能用。
   电脑与手机各有一个容器（#cache-list / #m-cache-list），只渲染当前版面的那个，
   与受邀者区同一套做法；视觉照已验收原型的 settings.css 缓存区。 ---------- */
let cacheData = null; /* { user, cap, used, edits:[{id,title,size,pinned,cachedAt,...}] } */

const fmtBytes = n => {
  const g = 1024 * 1024 * 1024, m = 1024 * 1024;
  if (n >= g) return (n / g).toFixed(2) + ' GB';
  if (n >= m) return Math.round(n / m) + ' MB';
  if (n >= 1024) return Math.round(n / 1024) + ' KB';
  return n + ' B';
};
const fmtCacheAt = ts => {
  const d = new Date(ts || 0);
  return (d.getMonth() + 1) + '月' + d.getDate() + '日 ' +
    String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
};

function cacheRow(c) {
  return '<div class="crow" data-cache-id="' + esc(c.id) + '">' +
    '<span class="cthumb" style="background:' + cover(hueOf(c.id)) + '"></span>' +
    '<div class="cinfo"><b>' + esc(c.title || c.id) + '</b>' +
    '<span class="sub">' + fmtBytes(c.size) + ' · 缓存于 ' + fmtCacheAt(c.cachedAt) + '</span></div>' +
    '<div class="cbtns">' +
    '<button type="button" class="ghost keep' + (c.pinned ? ' on' : '') + '" data-act="keep" data-id="' + esc(c.id) + '" aria-pressed="' + !!c.pinned + '">' + (c.pinned ? '已保留' : '保留') + '</button>' +
    '<button type="button" class="ghost danger" data-act="clear" data-id="' + esc(c.id) + '">清理</button>' +
    '</div></div>';
}

function renderCache() {
  if (!cacheData) return;
  const narrow = window.isNarrow(), p = narrow ? 'm-' : '', other = narrow ? '' : 'm-';
  $(p + 'cache-used').textContent = '已用 ' + fmtBytes(cacheData.used);
  $(p + 'cache-cap').textContent = '上限 ' + fmtBytes(cacheData.cap) + ' · 看过的剪辑自动缓存，离线也能看';
  const fill = $(narrow ? 'm-settings' : 'settings').querySelector('.cap-fill');
  if (fill) {
    const pct = cacheData.cap ? Math.min(100, cacheData.used / cacheData.cap * 100) : 0;
    fill.style.width = pct + '%';
    fill.classList.toggle('hot', pct > 85);
  }
  const active = $(p + 'cache-list'), idle = $(other + 'cache-list');
  if (idle) idle.innerHTML = '';
  if (!active) return;
  active.innerHTML = cacheData.edits.length
    ? cacheData.edits.map(cacheRow).join('')
    : '<p class="cempty">还没有缓存的剪辑。联网时打开一个剪辑，就会自动缓存到这里。</p>';
}

async function loadCache() {
  if (!API.cache) return; /* file:// 离线演示没有缓存服务，缓存区保持空态 */
  try {
    cacheData = await API.cache.list();
  } catch (error) {
    return toast2('缓存信息读取失败：' + error.message);
  }
  renderCache();
}

async function cacheKeep(id) {
  const c = cacheData && cacheData.edits.find(x => x.id === id);
  if (!c || !API.cache) return;
  try {
    await API.cache.pin(id, !c.pinned);
    c.pinned = !c.pinned;
    renderCache();
    toast2(c.pinned ? '已标记保留：空间不够时也不会自动清掉它' : '已去掉保留标记');
  } catch (error) {
    toast2('操作失败：' + error.message);
  }
}

async function cacheClearOne(id) {
  const c = cacheData && cacheData.edits.find(x => x.id === id);
  if (!c || !API.cache) return;
  try {
    await API.cache.clear(id);
    await loadCache();
    toast2('已清理「' + (c.title || id) + '」，腾出 ' + fmtBytes(c.size));
  } catch (error) {
    toast2('清理失败：' + error.message);
  }
}

async function cacheClearAll() {
  if (!API.cache) return;
  try {
    cacheData = await API.cache.list(); /* 以账本最新状态为准 */
    if (!cacheData.edits.length) { renderCache(); return toast2('没有可清理的缓存'); }
    await API.cache.clearAll();
    cacheData = await API.cache.list();
    renderCache();
    toast2('缓存已全部清理');
  } catch (error) {
    toast2('清理失败：' + error.message);
  }
}

$('cache-clear-all').onclick = cacheClearAll;
$('m-cache-clear-all').onclick = cacheClearAll;

/* 移除确认窗（#cf-mask，电脑与手机共用） */
let cfAction = null;
function openConfirm(title, text, onOk) {
  $('cf-t').textContent = title;
  $('cf-text').textContent = text;
  cfAction = onOk;
  $('cf-mask').hidden = false;
  $('cf-ok').focus();
}
function closeConfirm() { $('cf-mask').hidden = true; cfAction = null; }
$('cf-ok').onclick = async () => { const run = cfAction; closeConfirm(); if (run) await run(); };
$('cf-x').onclick = closeConfirm;

/* ---------- 邀请勾选窗（任务 408）：生成邀请链接前先勾对方能看我的哪些剪辑，电脑与手机共用。
   只列我自己的剪辑，至少勾一条；成功后把 token 写进 #invite.dataset.token（电脑与手机都写，
   检查靠它读 token），电脑显示 #inv-link 链接，手机 toast。这里接管 #mk-invite 的点击，
   替换 ui.js 里「点开即生成」的旧行为。 ---------- */
let inviteBusy = false;
function openInvitePicker(pre) {
  if (window.S.role !== 'owner') return;
  $('menu').hidden = true; $('m-menu').hidden = true; $('invite').hidden = true;
  const list = $('pick-list');
  $('pick-err').textContent = '';
  const mine = ownEdits();
  if (!mine.length) {
    list.innerHTML = '<p class="cempty">你还没有自己的剪辑。先新建一条，再邀请人来看。</p>';
    $('pick-go').disabled = true;
  } else {
    $('pick-go').disabled = false;
    /* pre 为剪辑编号时预勾它（任务 439：分镜页添加成员预勾当前剪辑） */
    list.innerHTML = mine.map(it =>
      '<label class="gck"><input type="checkbox" data-edit="' + esc(it.id) + '"' + (it.id === pre ? ' checked' : '') +
      ' aria-label="让对方看 ' + esc(it.title) + '"><span>' + esc(it.title) + '</span></label>'
    ).join('');
  }
  $('pick-mask').hidden = false;
}
function closeInvitePicker() { $('pick-mask').hidden = true; $('pick-list').innerHTML = ''; }
$('mk-invite').onclick = () => openInvitePicker();
$('m-mk-invite').onclick = () => { $('m-menu').hidden = true; openInvitePicker(); };
$('pick-x').onclick = closeInvitePicker;
$('pick-mask').addEventListener('click', e => { if (e.target === $('pick-mask')) closeInvitePicker(); });
$('pick-list').addEventListener('change', () => { $('pick-err').textContent = ''; });
document.addEventListener('keydown', e => {
  if (e.key !== 'Escape') return;
  if (!$('add-mask').hidden) { closeAddChooser(); return; }
  if (!$('ag-mask').hidden) { closeAgentForm(); return; }
  if (!$('pick-mask').hidden) closeInvitePicker();
});
$('pick-go').onclick = async () => {
  if (inviteBusy || !window.netGuard()) return;
  const ids = Array.from($('pick-list').querySelectorAll('input:checked')).map(i => i.dataset.edit);
  if (!ids.length) { $('pick-err').textContent = '至少勾选一条剪辑，对方才知道能看什么。'; return; }
  inviteBusy = true; $('pick-go').disabled = true;
  try {
    let token;
    if (offline) {
      token = Array.from({ length: 12 }, () => 'abcdefghjkmnpqrstuvwxyz23456789'[Math.floor(Math.random() * 31)]).join('');
    } else {
      ({ token } = await API.createInvite(ids));
    }
    document.getElementById('invite').dataset.token = token;
    closeInvitePicker();
    let url;
    if (offline) url = 'https://workbench.example.com/invite/' + token;
    else { const u = new URL('/index.html', location.origin); u.searchParams.set('invite', token); url = u.href; }
    if (window.isNarrow()) {
      try { await navigator.clipboard.writeText(url); } catch (e) { /* 剪贴板不可用时只提示 */ }
      toast2('邀请链接已生成并复制：对方能看你勾选的 ' + ids.length + ' 条剪辑，默认可查看');
    } else {
      $('inv-link').textContent = url;
      $('invite').hidden = false;
    }
  } catch (error) {
    if (error.status === 401) return loginAgain();
    $('pick-err').textContent = error.message || '生成邀请链接失败，请重试。';
  } finally {
    inviteBusy = false; $('pick-go').disabled = false;
  }
};

/* 进设置页时读成员、缓存账本并渲染账号头像；切换电脑/手机宽度时按新版面重渲染 */
$('mn-settings').addEventListener('click', () => { renderAccountAvatar(); loadMembers(); loadCache(); });
$('m-mn-settings').addEventListener('click', () => { renderAccountAvatar(); loadMembers(); loadCache(); });
document.addEventListener('layoutchange', () => { renderMembers(); loadCache(); });

/* ---------- 启动 ---------- */
if (offline) {
  if (!items.length) $('empty').textContent = '还没有剪辑。把剪辑文件夹放进 edits/ 并登记到 edits/index.js，格式见 edits/README.md。';
  if (window.S.screen === 'home') renderHome(true);
  items.filter(it => !it.isNew).reduce((p, it) => p.then(() => loadOne(it)), Promise.resolve()).then(() => {
    renderHome(false);
    if (state.view === 'all') renderAll();
  });
}
renderChips();
})();
