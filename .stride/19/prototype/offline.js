/* 离线样子（任务 401）：断网后首页只列已缓存的剪辑并带离线标记，
   分镜页能播放、看时间线和意见（只读），写操作一律提示需要联网。
   网络状态由原型控制条切换；真实产品里由浏览器在线状态决定。 */
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const NET = window.NET = { online: true };
  const SCREENS = ['auth', 'home', 'edit', 'settings', 'm-auth', 'm-home', 'm-edit', 'm-settings'];
  const ICON = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 8.8a15 15 0 0 1 20 0"/><path d="M5 12.5a10 10 0 0 1 14 0"/><path d="M8.5 16a5 5 0 0 1 7 0"/><path d="M12 19.5h.01"/><path d="M3 3l18 18"/></svg>';

  /* 每个页面顶部一条离线提示；页面本身不滚动，提示条不占滚动区 */
  SCREENS.forEach(id => {
    const bar = document.createElement('div');
    bar.className = 'netbar'; bar.hidden = true; bar.setAttribute('role', 'status');
    bar.innerHTML = ICON + '<span>离线中：只能看已缓存的剪辑，写意见、改账号这些操作需要联网。</span>';
    $(id).insertAdjacentElement('afterbegin', bar);
  });

  /* 写操作的统一拦截：离线时提示需要联网，返回 false */
  window.netGuard = () => {
    if (NET.online) return true;
    window.toast('离线中：这一步需要联网，恢复网络后再试');
    return false;
  };
  window.isOffline = () => !NET.online;

  function apply() {
    document.querySelectorAll('.netbar').forEach(b => { b.hidden = NET.online; });
    document.querySelectorAll('[data-net]').forEach(x => x.classList.toggle('on', (x.dataset.net === 'online') === NET.online));
    window.renderHome && window.renderHome(true);
    if (window.E && window.E.edit) { window.E.render(); window.renderStatus && window.renderStatus(); }
    window.renderSettings && window.renderSettings();
  }
  document.querySelectorAll('[data-net]').forEach(b => b.onclick = () => {
    const online = b.dataset.net === 'online';
    if (online === NET.online) return;
    NET.online = online;
    apply();
    window.toast(online ? '已恢复联网' : '已断网：进入离线样子，只列已缓存的剪辑');
  });
  window.netApply = apply;
})();