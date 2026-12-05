/* 电脑分镜页：滚轮顺滑滚动 + 时间线拖动（只在分镜页加载，决定 13）。
   首页轮播的滚轮逻辑已并入 home.js。 */
(function () {
'use strict';
if (!window.E) return;
const $ = id => document.getElementById(id);
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));

function smooth(el, axis) {
  let target = null, raf = 0;
  const pos = () => axis === 'x' ? el.scrollLeft : el.scrollTop;
  const set = v => { if (axis === 'x') el.scrollLeft = v; else el.scrollTop = v; };
  const step = () => {
    const c = pos(), n = c + (target - c) * 0.22;
    if (Math.abs(target - n) < 0.6 || Math.abs(n - c) < 0.5) { set(target); raf = 0; return; }
    set(n); raf = requestAnimationFrame(step);
  };
  el.addEventListener('wheel', e => {
    if (e.ctrlKey) return;
    e.preventDefault();
    const unit = e.deltaMode === 1 ? 32 : 1;
    const d = (axis === 'x' && Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY) * unit;
    const max = axis === 'x' ? el.scrollWidth - el.clientWidth : el.scrollHeight - el.clientHeight;
    if (target === null || (!raf && Math.abs(target - pos()) > 2)) target = pos();
    target = clamp(target + d, 0, max);
    if (!raf) raf = requestAnimationFrame(step);
  }, { passive: false });
}
smooth($('tlscroll'), 'x');
smooth($('shots'), 'y');

/* 时间线：靠近播放位置线拖的是播放位置，其他位置按住是平移；时间来自真实视频 */
window.timelineDrag($('tlscroll'), $('tlin'), { D: window.E.D, getT: () => window.tv(), onSeek: t => window.E.seek(t) });
})();
