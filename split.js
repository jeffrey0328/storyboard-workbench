/* 电脑分镜页下半部分（原型 split.js 原样移植）：鼠标在视频这一边，视频栏变宽；
   移到镜头卡片这一边恢复。竖屏剪辑由 player.clientHeight * ratio 封顶，不再变宽。 */
(function () {
'use strict';
if (!window.E) return;
const em = document.querySelector('.em'), GAP = 24, MIN = 320, LIST_MIN = 340, DELAY = 140;
const reduce = () => matchMedia('(prefers-reduced-motion:reduce)').matches;
let timer = 0;
const inner = () => { const cs = getComputedStyle(em), l = parseFloat(cs.paddingLeft); return { l, w: em.clientWidth - l - parseFloat(cs.paddingRight) }; };
const player = em.querySelector('.player');
const ratio = () => (window.E && window.E.edit || {}).ratio || 16 / 9;
const wideW = () => { const w = inner().w - GAP; return Math.round(Math.max(MIN, Math.min(w * 0.56, w - LIST_MIN, player.clientHeight * ratio()))); };
const canWiden = () => wideW() > MIN + 8;
const sync = () => em.style.setProperty('--pw-wide', wideW() + 'px');
window.syncSplit = sync;
new ResizeObserver(sync).observe(em); sync();
let pending = null;
const set = on => { clearTimeout(timer); pending = null; if (em.classList.contains('wide') !== on) em.classList.toggle('wide', on); };
em.addEventListener('pointermove', e => {
  if (e.pointerType !== 'mouse') return;
  const r = em.getBoundingClientRect(), x = e.clientX - r.left - inner().l, wide = em.classList.contains('wide');
  const want = !wide && x >= 0 && x < MIN && canWiden() ? true : wide && x > wideW() + GAP ? false : null;
  if (want === pending) return;
  clearTimeout(timer); pending = want;
  if (want === null) return;
  if (reduce()) return set(want);
  timer = setTimeout(() => set(want), DELAY);
});
})();
