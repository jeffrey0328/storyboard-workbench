/* 电脑宽度：鼠标滚轮和触摸板滑动，带顺滑过渡 */
(function () {
'use strict';
const $ = id => document.getElementById(id);
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));

/* 轮播：滚一下切一个，切完有短暂冷却，不会一下跳很多个 */
let acc = 0, lock = 0;
$('stage').addEventListener('wheel', e => {
  e.preventDefault();
  const now = performance.now();
  if (now < lock) { acc = 0; return; }
  acc += Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
  if (Math.abs(acc) < 40) return;
  window.H.cur += acc > 0 ? 1 : -1; window.renderHome(); acc = 0; lock = now + 380;
}, { passive: false });

/* 时间线左右平移、镜头列表上下滚动：目标位置每帧靠近 22%，滚得顺滑 */
function smooth(el, axis) {
  let target = null, raf = 0;
  const pos = () => axis === 'x' ? el.scrollLeft : el.scrollTop;
  const set = v => { if (axis === 'x') el.scrollLeft = v; else el.scrollTop = v; };
  const step = () => {
    const c = pos(), n = c + (target - c) * 0.22;
    if (Math.abs(target - n) < 0.6) { set(target); raf = 0; return; }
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

/* 时间线：按住鼠标拖动平移（抓手）。移动超过 4 像素算拖动，不触发点击跳转，也不改任何镜头 */
(function () {
  const sc = $('tlscroll'); let x0 = 0, left0 = 0, down = false, moved = false;
  sc.addEventListener('pointerdown', e => {
    if (e.pointerType !== 'mouse' || e.button !== 0) return;
    down = true; moved = false; x0 = e.clientX; left0 = sc.scrollLeft;
  });
  sc.addEventListener('pointermove', e => {
    if (!down) return;
    const dx = e.clientX - x0;
    if (!moved && Math.abs(dx) > 4) { moved = true; sc.classList.add('panning'); sc.setPointerCapture(e.pointerId); }
    if (moved) sc.scrollLeft = left0 - dx;
  });
  const end = () => { down = false; sc.classList.remove('panning'); };
  sc.addEventListener('pointerup', end); sc.addEventListener('pointercancel', end);
  sc.addEventListener('click', e => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
})();
smooth($('shots'), 'y');
})();
