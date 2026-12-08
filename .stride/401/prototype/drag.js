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

/* 时间线按位置拖动（电脑和手机共用）：靠近播放位置线 = 拖播放位置，靠近窗口边缘时可视范围自动跟着走；其他位置 = 平移；点一下 = 跳转。
   触摸的平移走浏览器自带滑动，所以只有播放位置线那一小块（CSS 里 touch-action:none）由这里接管。 */
window.timelineDrag = function (sc, inner, onSeek) {
  const E = window.E, D = window.PROTO.total, HIT = 16, EDGE = 36, SPEED = 22;
  let mode = '', moved = false, x0 = 0, left0 = 0, lx = 0, raf = 0;
  const k = () => window.scaleK();
  const timeAt = x => { const r = inner.getBoundingClientRect(); return Math.max(0, Math.min(D - 0.01, (x - r.left) / r.width * D)); };
  const near = x => { const r = inner.getBoundingClientRect(); return Math.abs(x - (r.left + E.t / D * r.width)) <= HIT * k(); };
  const loop = () => {
    if (mode !== 'head') { raf = 0; return; }
    if (moved) {
      const b = sc.getBoundingClientRect(), edge = EDGE * k();
      if (lx > b.right - edge) sc.scrollLeft += Math.min(1, (lx - (b.right - edge)) / edge) * SPEED;
      else if (lx < b.left + edge) sc.scrollLeft -= Math.min(1, (b.left + edge - lx) / edge) * SPEED;
      onSeek(timeAt(lx));
    }
    raf = requestAnimationFrame(loop);
  };
  sc.addEventListener('pointerdown', e => {
    if (e.button !== 0) return;
    moved = false; x0 = lx = e.clientX; left0 = sc.scrollLeft;
    if (near(e.clientX)) { mode = 'head'; sc.setPointerCapture(e.pointerId); sc.classList.add('scrubbing'); e.preventDefault(); if (!raf) raf = requestAnimationFrame(loop); }
    else if (e.pointerType === 'mouse') mode = 'pan';
  });
  sc.addEventListener('pointermove', e => {
    if (!mode) { if (e.pointerType === 'mouse') sc.classList.toggle('near', near(e.clientX)); return; }
    lx = e.clientX;
    if (mode === 'head') { moved = true; return; }
    const dx = (e.clientX - x0) / k();
    if (!moved && Math.abs(dx) > 4) { moved = true; sc.setPointerCapture(e.pointerId); sc.classList.add('panning'); }
    if (moved) sc.scrollLeft = left0 - dx;
  });
  const end = e => { mode = ''; sc.classList.remove('scrubbing', 'panning'); sc.classList.toggle('near', e.pointerType === 'mouse' && near(e.clientX)); };
  sc.addEventListener('pointerup', end); sc.addEventListener('pointercancel', end);
  sc.addEventListener('pointerleave', () => { if (!mode) sc.classList.remove('near'); });
  sc.addEventListener('click', e => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
};
