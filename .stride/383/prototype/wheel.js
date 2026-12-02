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

/* 时间线：靠近播放位置线（左右约 10 像素）时线高亮，按住拖的是播放位置；其他位置按住拖是平移；点一下是跳转 */
(function () {
  const sc = $('tlscroll'), E = window.E, D = window.PROTO.total, HIT = 10;
  let mode = '', x0 = 0, left0 = 0, moved = false;
  const headX = () => sc.getBoundingClientRect().left - sc.scrollLeft + E.t / D * $('tlin').offsetWidth;
  const near = x => Math.abs(x - headX()) <= HIT;
  const timeAt = x => Math.max(0, Math.min(D - 0.01, (x - ($('tlin').getBoundingClientRect().left)) / $('tlin').offsetWidth * D));
  sc.addEventListener('pointerdown', e => {
    if (e.pointerType !== 'mouse' || e.button !== 0) return;
    mode = near(e.clientX) ? 'head' : 'pan'; moved = false; x0 = e.clientX; left0 = sc.scrollLeft;
  });
  sc.addEventListener('pointermove', e => {
    if (!mode) { sc.classList.toggle('near', near(e.clientX)); return; }
    const dx = e.clientX - x0;
    if (!moved && Math.abs(dx) > 4) { moved = true; sc.classList.add(mode === 'head' ? 'scrubbing' : 'panning'); sc.setPointerCapture(e.pointerId); }
    if (!moved) return;
    if (mode === 'head') E.seek(timeAt(e.clientX)); else sc.scrollLeft = left0 - dx;
  });
  sc.addEventListener('pointerleave', () => { if (!mode) sc.classList.remove('near'); });
  const end = e => { mode = ''; sc.classList.remove('panning', 'scrubbing'); sc.classList.toggle('near', e && e.clientX !== undefined ? near(e.clientX) : false); };
  sc.addEventListener('pointerup', end); sc.addEventListener('pointercancel', end);
  sc.addEventListener('click', e => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
})();

smooth($('shots'), 'y');
})();
