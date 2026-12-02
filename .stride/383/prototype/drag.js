/* 窄屏预览里用鼠标按住拖动横向轮播（手指触摸走浏览器自带的滑动）；松手后吸附到最近一张 */
window.dragCarousel = function (el, itemSel) {
  let down = false, moved = false, x0 = 0, left0 = 0, snapTimer = 0;
  el.addEventListener('pointerdown', e => {
    if (e.pointerType !== 'mouse' || e.button !== 0 || e.target.closest('input,textarea')) return;
    down = true; moved = false; x0 = e.clientX; left0 = el.scrollLeft;
  });
  el.addEventListener('pointermove', e => {
    if (!down) return;
    const dx = (e.clientX - x0) / window.scaleK();
    if (!moved && Math.abs(dx) > 4) { moved = true; clearTimeout(snapTimer); el.style.scrollSnapType = 'none'; el.setPointerCapture(e.pointerId); el.classList.add('dragging'); }
    if (moved) el.scrollLeft = left0 - dx;
  });
  const end = () => {
    if (!down) return; down = false; el.classList.remove('dragging');
    if (!moved) return;
    const b = el.getBoundingClientRect(), mid = b.left + b.width / 2; let best = null, bd = 1e9;
    el.querySelectorAll(itemSel).forEach(c => { const r = c.getBoundingClientRect(), d = Math.abs(r.left + r.width / 2 - mid); if (d < bd) { bd = d; best = c; } });
    if (best) { const r = best.getBoundingClientRect(); el.scrollTo({ left: el.scrollLeft + (r.left + r.width / 2 - mid) / window.scaleK(), behavior: 'smooth' }); }
    snapTimer = setTimeout(() => { el.style.scrollSnapType = ''; }, 500);
  };
  el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end);
  el.addEventListener('click', e => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
};
