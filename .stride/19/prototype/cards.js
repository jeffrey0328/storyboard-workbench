(function () {
'use strict';
const P = window.PROTO, E = window.E;
const $ = id => document.getElementById(id);
const app = $('app');
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 45% 34%),hsl(' + ((h + 40) % 360) + ' 35% 14%))';

window.revealShot = uid => {
  const el = $('shot' + uid); if (!el) return;
  const box = app.classList.contains('narrow') ? $('edit') : $('shots');
  const b = box.getBoundingClientRect(), r = el.getBoundingClientRect();
  if (r.top >= b.top && r.bottom <= b.bottom) return;
  box.scrollTo({ top: box.scrollTop + (r.top - b.top), behavior: 'smooth' });
};

const NOTE_BTN = (uid, i) => '<button class="nbtn" data-open="' + uid + '" aria-label="查看镜头 ' + (i + 1) + ' 的意见' + (window.unreadOf(uid) ? '（' + window.unreadOf(uid) + ' 条未读）' : '') + '" title="查看意见"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z"/></svg>' + window.unreadHtml(uid) + '</button>';

function cardHtml(s, i) {
  const sfxHere = P.sfx.filter(x => x.t >= s.s && x.t < s.e + 0.2);
  const sfxBtns = sfxHere.length ? sfxHere.map(x => '<button class="sfx" data-k="' + x.k + '">▶ ' + x.t.toFixed(1) + 's ' + P.sfxName[x.k] + '</button>').join('') : '无';
  return '<div class="frame" style="background:' + cover(s.hue) + '">' + (i + 1) + '</div>' +
    '<div class="info"><h2>镜头 ' + (i + 1) + ' · ' + s.title + '<span class="badge ' + (s.pip ? 'pip' : '') + '">' + s.form + '</span>' + NOTE_BTN(s.id, i) + '</h2>' +
    '<div class="time"><span class="ro">' + s.s.toFixed(1) + '–' + s.e.toFixed(1) + ' 秒</span>' +
    '<span class="own">起 <input data-f="s" aria-label="镜头' + (i + 1) + '起始秒" value="' + s.s.toFixed(1) + '"' + (i === 0 ? ' disabled' : '') + '> 止 <input data-f="e" aria-label="镜头' + (i + 1) + '结束秒" value="' + s.e.toFixed(1) + '"> 秒</span></div>' +
    '<div class="cells"><div class="cell"><b>字幕</b>' + s.sub + '</div><div class="cell"><b>音效</b>' + sfxBtns + '</div><div class="cell"><b>用意</b>' + s.why + '</div></div>' +
    '</div>';
}

window.renderCards = () => {
  const wrap = $('shots'), top = wrap.scrollTop;
  wrap.innerHTML = '';
  E.shots.forEach((s, i) => {
    const el = document.createElement('section'); el.className = 'shot'; el.id = 'shot' + s.id;
    el.innerHTML = cardHtml(s, i);
    wrap.appendChild(el);
    el.querySelectorAll('.time input').forEach(inp => {
      if (window.isOffline && window.isOffline()) inp.disabled = true; /* 离线只读 */
      inp.onchange = () => {
        if (!window.netGuard()) { inp.value = (inp.dataset.f === 's' ? s.s : s.e).toFixed(1); return; }
        const v = parseFloat(inp.value.replace(',', '.'));
        if (!E.setBoundary(inp.dataset.f === 's' ? i : i + 1, v)) {
          inp.classList.add('bad'); window.toast('每镜至少 0.5 秒，不能越过相邻镜头，最长 60 秒');
          setTimeout(() => { inp.classList.remove('bad'); inp.value = (inp.dataset.f === 's' ? s.s : s.e).toFixed(1); }, 900);
        }
      };
    });
    el.addEventListener('click', ev => { if (!ev.target.closest('input,.sfx')) window.ShotSheet.open(s.id); });
  });
  wrap.scrollTop = top;
};

document.addEventListener('click', e => {
  const b = e.target.closest('.sfx'); if (b) window.beep(b.dataset.k);
});
})();
