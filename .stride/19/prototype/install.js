/* 安装入口（任务 401）：浏览器可安装时，头像菜单出现「安装应用」；
   iPhone 显示「分享 → 添加到主屏幕」引导；不可安装时菜单里没有这一项。
   点安装用假进度响应，不接后台。应用图标是一枚 SVG（深色底 + 黄色画面框与时间线）。 */
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const ST = window.INSTALL = { mode: 'yes', installed: false };

  function syncMenu() {
    const item = $('mn-install'), mItem = $('m-install');
    const show = ST.mode !== 'no';
    item.hidden = !show; mItem.hidden = !show;
    const label = ST.mode === 'ios' ? '添加到主屏幕' : (ST.installed ? '已安装 · 打开应用' : '安装应用');
    item.textContent = label; mItem.textContent = label;
    document.querySelectorAll('[data-install]').forEach(x => x.classList.toggle('on', x.dataset.install === ST.mode));
  }
  document.querySelectorAll('[data-install]').forEach(b => b.onclick = () => { ST.mode = b.dataset.install; syncMenu(); });

  function openInstall() {
    if (ST.mode === 'ios') { $('ios-mask').hidden = false; return; }
    if (ST.installed) { window.toast('演示：已安装的应用会直接打开，离线也能看已缓存的剪辑'); return; }
    $('install-prog').hidden = true; $('install-go').disabled = false;
    $('install-mask').hidden = false;
  }
  $('mn-install').onclick = () => { $('menu').hidden = true; openInstall(); };
  $('m-install').onclick = () => { $('m-menu').hidden = true; openInstall(); };

  $('install-go').onclick = () => {
    $('install-go').disabled = true; $('install-prog').hidden = false;
    setTimeout(() => {
      $('install-mask').hidden = true; ST.installed = true; syncMenu();
      window.toast('已安装到桌面（演示）：像应用一样打开，更新自动完成');
    }, 900);
  };
  $('install-x').onclick = () => { $('install-mask').hidden = true; };
  $('ios-x').onclick = () => { $('ios-mask').hidden = true; };
  ['install-mask', 'ios-mask'].forEach(id => {
    $(id).addEventListener('click', e => { if (e.target === $(id)) $(id).hidden = true; });
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { $('install-mask').hidden = true; $('ios-mask').hidden = true; }
  });

  syncMenu();
})();