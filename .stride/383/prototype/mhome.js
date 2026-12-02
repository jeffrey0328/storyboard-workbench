/* 手机竖屏：首页。只看和打开，没有新建、改名、置顶、归档 */
(function () {
'use strict';
const $ = id => document.getElementById(id);
const CHIPS = ['全部', '待审阅', '返工中', '已通过', '规划中'];
const M = { chip: '全部', q: '' };
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 45% 34%),hsl(' + ((h + 40) % 360) + ' 35% 14%))';

function list() {
  const q = M.q.trim().toLowerCase();
  return window.H.edits
    .filter(e => !e.archived && (M.chip === '全部' || e.status === M.chip) && (!q || e.title.toLowerCase().includes(q)))
    .sort((a, b) => (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0));
}
window.renderMHome = reset => {
  const chips = $('m-chips');
  chips.innerHTML = CHIPS.map(c => '<button class="' + (c === M.chip ? 'on' : '') + '" aria-pressed="' + (c === M.chip) + '">' + c + '</button>').join('');
  chips.querySelectorAll('button').forEach((b, i) => b.onclick = () => { M.chip = CHIPS[i]; window.renderMHome(true); });
  const feed = $('m-feed'), l = list();
  feed.innerHTML = '';
  l.forEach(e => {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'm-card' + (e.pinned ? ' pin' : '');
    b.innerHTML = '<div class="cover" style="background:' + cover(e.hue) + '"><div class="tags">' + (e.pinned ? '<span class="tag">置顶</span>' : '') + '</div></div>' +
      '<div class="info"><h3></h3><span class="sub"></span><span class="st s-' + e.status + '">' + e.status + '</span></div>';
    b.querySelector('h3').textContent = e.title;
    b.querySelector('.sub').textContent = e.shots ? e.shots + ' 镜 · ' + e.dur + ' · ' + e.updated : '还没有镜头 · ' + e.updated;
    b.onclick = () => window.openEdit(e);
    feed.appendChild(b);
  });
  $('m-none').hidden = l.length > 0;
  if (reset) feed.scrollLeft = 0;
};
window.dragCarousel($('m-feed'), '.m-card');
$('m-q').addEventListener('input', () => { M.q = $('m-q').value; window.renderMHome(true); });
$('m-avatar').onclick = () => { $('m-menu').hidden = false; };
$('m-menu-x').onclick = () => { $('m-menu').hidden = true; };
$('m-menu').addEventListener('click', e => { if (e.target === $('m-menu')) $('m-menu').hidden = true; });
$('m-logout').onclick = () => { $('m-menu').hidden = true; window.toAuth('login'); };
})();
