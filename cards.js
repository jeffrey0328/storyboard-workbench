/* 电脑镜头卡片（原型 cards.js 移植）：左图换真实首帧截图（帧图可点击跳时间），音效按钮用真实音频 */
(function () {
'use strict';
if (!window.E) return;
const E = window.E;
const $ = id => document.getElementById(id);
const app = $('app');
const esc = window.escapeText;
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 45% 34%),hsl(' + ((h + 40) % 360) + ' 35% 14%))';

window.revealShot = uid => {
  const el = $('shot' + uid); if (!el) return;
  const box = app.classList.contains('narrow') ? $('edit') : $('shots');
  const b = box.getBoundingClientRect(), r = el.getBoundingClientRect();
  if (r.top >= b.top && r.bottom <= b.bottom) return;
  box.scrollTo({ top: box.scrollTop + (r.top - b.top), behavior: 'smooth' });
};

const NOTE_BTN = (uid, i) => '<button class="nbtn" data-open="' + esc(uid) + '" aria-label="查看镜头 ' + (i + 1) + ' 的意见' + (window.unreadOf(uid) ? '（' + window.unreadOf(uid) + ' 条未读）' : '') + '" title="查看意见"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z"/></svg>' + window.unreadHtml(uid) + '</button>';

function soundButtons(s) {
  const sfxHere = E.sfxList().filter(x => x.t >= s.s && x.t < s.e + 0.2);
  return sfxHere.length ? sfxHere.map(x => '<button class="sfx" data-k="' + esc(x.k) + '">▶ ' + x.t.toFixed(1) + 's ' + esc(E.SFX[x.k] || x.k) + '</button>').join('') : '无';
}

function cardHtml(s, i) {
  const frames = (s.frames || []).map(f => '<figure><img src="' + esc(E.frame(f[0])) + '" alt="镜头' + esc(s.id) + ' ' + esc(f[2]) + '" data-t="' + esc(f[1]) + '"><figcaption>' + esc(f[2]) + '</figcaption></figure>').join('');
  return (frames ? '<div class="frames">' + frames + '</div>' : '<div class="frame" style="background:' + cover(Number(s.hue ?? (s.id * 47 + 158) % 360)) + '">' + (i + 1) + '</div>') +
    '<div class="info"><h2>镜头 ' + (i + 1) + ' · ' + esc(s.title) + '<span class="badge ' + (s.pip ? 'pip' : '') + '">' + esc(s.form) + '</span>' + NOTE_BTN(s.id, i) + '</h2>' +
    '<div class="time"><span class="ro">' + E.shotTime(s) + '</span>' +
    '<span class="own">起 <input data-f="s" aria-label="镜头' + (i + 1) + '起始秒" value="' + E.formatShotTime(s.s) + '"' + (i === 0 ? ' disabled' : '') + '> 止 <input data-f="e" aria-label="镜头' + (i + 1) + '结束秒" value="' + E.formatShotTime(s.e) + '"> 秒</span></div>' +
    '<div class="cells"><div class="cell"><b>字幕</b>' + esc(s.sub) + '</div><div class="cell shot-sfx"><b>音效</b>' + soundButtons(s) + '</div><div class="cell"><b>用意</b>' + esc(s.why) + '</div>' +
    (s.on ? '<div class="cell"><b>画面</b>' + esc(s.on) + (s.items ? '<br>' + esc(s.items) : '') + '</div>' : '') + '</div>' +
    '</div>';
}

window.updateShotCard = s => {
  const el = $('shot' + s.id);
  if (!el) return;
  const wrap = $('shots'), top = wrap.scrollTop;
  el.querySelector('.time .ro').textContent = E.shotTime(s);
  el.querySelectorAll('.time input').forEach(inp => { inp.value = E.formatShotTime(s[inp.dataset.f]); });
  el.querySelector('.shot-sfx').innerHTML = '<b>音效</b>' + soundButtons(s);
  wrap.scrollTop = top;
};

window.renderCards = () => {
  if (!E.shots.length) return;
  const wrap = $('shots'), top = wrap.scrollTop;
  wrap.innerHTML = '';
  E.shots.forEach((s, i) => {
    const el = document.createElement('section'); el.className = 'shot'; el.id = 'shot' + s.id;
    el.innerHTML = cardHtml(s, i);
    wrap.appendChild(el);
    el.querySelectorAll('.time input').forEach(inp => {
      if (window.SBW.offline) {
        inp.onchange = () => {
          const v = parseFloat(inp.value.replace(',', '.'));
          if (!E.setBoundary(inp.dataset.f === 's' ? i : i + 1, v)) {
            inp.classList.add('bad'); window.toast('每镜至少 0.5 秒，不能越过相邻镜头，最长 ' + Math.round(E.D) + ' 秒');
            setTimeout(() => { inp.classList.remove('bad'); inp.value = E.formatShotTime(s[inp.dataset.f]); }, 900);
          }
        };
        return;
      }
      inp.inputMode = 'decimal';
      inp.readOnly = E.shotWriteLocked();
      inp.onblur = () => E.saveShotTime(i, inp);
      inp.onkeydown = e => {
        if (e.key !== 'Enter' || e.isComposing || e.keyCode === 229) return;
        e.preventDefault();
        inp.blur();
      };
    });
    el.addEventListener('click', ev => { if (!ev.target.closest('input,.sfx,.frames')) window.ShotSheet.open(s.id); });
  });
  wrap.scrollTop = top;
};
})();
