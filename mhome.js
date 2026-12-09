/* 手机竖屏：首页。只看和打开，没有新建、改名、置顶、归档（管理控件在窄宽度由 .own 隐藏） */
(function () {
'use strict';
const $ = id => document.getElementById(id);
if (!$('m-chips')) return;
const CHIPS = ['全部', '待审阅', '返工中', '已通过', '规划中'];
const M = { chip: '全部', q: '' };
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 45% 34%),hsl(' + ((h + 40) % 360) + ' 35% 14%))';

function list() {
  const q = M.q.trim().toLowerCase();
  const offline = window.SBW.offline;
  const edits = window.H.edits.filter(e => !e.archived && (M.chip === '全部' || e.status === M.chip) &&
    (!q || (offline ? e.title.toLowerCase() : e.text).includes(q)));
  return offline ? edits.sort((a, b) => (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0) || (b.updated || '').localeCompare(a.updated || '')) : edits;
}
/* 纵深轮播：当前卡片居中最大，两侧更小、后退并倾斜；手指或鼠标按住拖动时跟着走，松手吸附到最近一张 */
const STEP = 190;
let cards = [], pos = 0, cur = 0, drag = null, blockClick = false;
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const k = () => window.scaleK();
function place(p) {
  cards.forEach((n, i) => {
    const o = i - p, a = Math.abs(o);
    n.style.transform = 'translate(-50%,-50%) translateX(' + (o * 84) + '%) translateZ(' + (-Math.min(a, 2.5) * 130) + 'px) rotateY(' + (-clamp(o, -1.6, 1.6) * 30) + 'deg) scale(' + (a < 1 ? 1 - a * 0.16 : 0.84) + ')';
    n.style.zIndex = 10 - Math.round(a);
    n.style.opacity = a > 2.2 ? 0 : 1;
    n.style.filter = 'brightness(' + (1 - 0.22 * Math.min(1, a)) + ')';
    n.style.pointerEvents = a > 2.2 ? 'none' : '';
    n.classList.toggle('cur', Math.round(p) === i);
  });
}
window.renderMHome = (reset, selected) => {
  if (!window.isNarrow()) return;
  const chips = $('m-chips');
  chips.innerHTML = CHIPS.map(c => '<button class="' + (c === M.chip ? 'on' : '') + '" aria-pressed="' + (c === M.chip) + '">' + c + '</button>').join('');
  chips.querySelectorAll('button').forEach((b, i) => b.onclick = () => { M.chip = CHIPS[i]; window.renderMHome(true); });
  const feed = $('m-feed'), l = list();
  if (reset) cur = l.findIndex(it => it.id === selected);
  feed.innerHTML = ''; cur = clamp(cur, 0, Math.max(0, l.length - 1)); pos = cur;
  cards = l.map((e, i) => {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'm-card' + (e.pinned ? ' pin' : '');
    b.innerHTML = '<div class="cover"><div class="pic"></div><div class="tags">' + (e.pinned ? '<span class="tag">置顶</span>' : '') + '<span class="tag gray"></span>' +
      (window.isOfflineNet && window.isOfflineNet() ? '<span class="tag off">离线可看</span>' : '') + '</div></div>' +
      '<div class="info"><h3></h3><span class="sub"></span><span class="st"></span></div>';
    const pic = b.querySelector('.pic'), status = b.querySelector('.st');
    b.querySelector('.cover').style.setProperty('--r', e.ratioN);
    b.querySelector('.tag.gray').textContent = e.ratioLabel;
    pic.classList.toggle('has', !!e.frames[0]);
    pic.style.backgroundImage = e.frames[0] ? 'url(\'' + e.frames[0] + '\')' : cover(e.hue);
    status.className = 'st s-' + e.status;
    status.textContent = e.status;
    b.querySelector('h3').textContent = e.title;
    b.querySelector('.sub').textContent = window.editSummary(e);
    b.onclick = () => { if (blockClick) return; if (i === cur) window.openEdit(e); else { cur = i; pos = i; place(i); } };
    feed.appendChild(b); return b;
  });
  place(pos);
  $('m-none').hidden = l.length > 0;
  if (!l.length && window.isOfflineNet && window.isOfflineNet()) $('m-none').textContent = '离线中：没有已缓存的剪辑';
};
(function () {
  const feed = $('m-feed');
  feed.addEventListener('pointerdown', e => { if (e.button === 0 && cards.length) drag = { x: e.clientX, p: cur, moved: false, dx: 0 }; });
  feed.addEventListener('pointermove', e => {
    if (!drag) return;
    drag.dx = (e.clientX - drag.x) / k();
    if (!drag.moved && Math.abs(drag.dx) > 6) { drag.moved = true; feed.setPointerCapture(e.pointerId); feed.classList.add('dragging'); }
    if (drag.moved) { pos = clamp(drag.p - drag.dx / STEP, 0, cards.length - 1); place(pos); }
  });
  const end = () => {
    if (!drag) return; const d = drag; drag = null; feed.classList.remove('dragging');
    if (!d.moved) return;
    blockClick = true; setTimeout(() => { blockClick = false; }, 60);
    let t = Math.round(pos); if (t === d.p && Math.abs(d.dx) > 40) t = clamp(d.p + (d.dx < 0 ? 1 : -1), 0, cards.length - 1);
    cur = t; pos = t; place(t);
  };
  feed.addEventListener('pointerup', end); feed.addEventListener('pointercancel', end);
})();
if (window.isNarrow() && window.S.screen === 'home') window.renderHome(true);
$('m-q').addEventListener('input', () => { M.q = $('m-q').value; window.renderMHome(true); });
$('m-avatar').onclick = () => { $('m-menu').hidden = false; };
$('m-menu-x').onclick = () => { $('m-menu').hidden = true; };
$('m-menu').addEventListener('click', e => { if (e.target === $('m-menu')) $('m-menu').hidden = true; });
})();
