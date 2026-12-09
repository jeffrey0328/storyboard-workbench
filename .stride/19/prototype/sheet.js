/* 镜头的全屏意见页：电脑和手机共用这一份，从卡片位置放大铺满，关闭后回到同一张卡片 */
(function () {
'use strict';
const P = window.PROTO, E = window.E;
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const reduce = () => matchMedia('(prefers-reduced-motion:reduce)').matches;
const FULL = 'inset(0px 0px 0px 0px round 0px)';
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 48% 38%),hsl(' + ((h + 40) % 360) + ' 38% 14%))';
const host = () => $(window.isNarrow() ? 'm-edit' : 'app');
const cardOf = uid => document.querySelector(window.isNarrow() ? '.mc[data-uid="' + uid + '"]' : '#shot' + uid);
const sfxOf = s => P.sfx.filter(x => x.t >= s.s && x.t < s.e + 0.2);
let sheet;
E.open = 0; E.draft = {};

const frameHtml = (s, i, cls, badge) => '<div class="' + cls + '" style="background:' + cover(s.hue) + '"><div class="mc-art' + (s.pip ? ' pip' : '') + '"></div><span class="mc-form' + (s.pip ? ' pip' : '') + '">' + s.form + '</span><span class="mc-no">' + (i + 1) + '</span>' + (badge || '') + '</div>';
const el = () => {
  if (!sheet) { sheet = document.createElement('section'); sheet.className = 'm-full'; sheet.id = 'm-full'; sheet.hidden = true; }
  const h = host(); if (sheet.parentNode !== h) h.appendChild(sheet);
  return sheet;
};
function clipFrom(card) {
  const a = host().getBoundingClientRect(), r = card.getBoundingClientRect(), k = window.scaleK();
  return 'inset(' + (r.top - a.top) / k + 'px ' + (a.right - r.right) / k + 'px ' + (a.bottom - r.bottom) / k + 'px ' + (r.left - a.left) / k + 'px round 18px)';
}

function open(uid) {
  const card = cardOf(uid), clip = card && clipFrom(card);
  E.open = uid; (E.notes[uid] || []).forEach(n => { n.unread = false; });
  E.render();
  const sh = el(); sh.hidden = false; sh.querySelector('.ms-body').scrollTop = 0;
  if (clip && !reduce()) sh.animate([{ clipPath: clip, opacity: 0.4 }, { clipPath: FULL, opacity: 1 }], { duration: 440, easing: 'cubic-bezier(.22,.8,.3,1)' });
}
function close() {
  const card = cardOf(E.open), sh = el(); E.open = 0;
  if (!card || reduce()) { sh.hidden = true; return; }
  const a = sh.animate([{ clipPath: FULL, opacity: 1 }, { clipPath: clipFrom(card), opacity: 0.3 }], { duration: 340, easing: 'cubic-bezier(.22,.8,.3,1)', fill: 'forwards' });
  a.onfinish = () => { a.cancel(); sh.hidden = true; };
}
document.addEventListener('keydown', e => { if (e.key === 'Escape' && E.open) close(); });

function render() {
  const sh = el(), s = E.shots.find(x => x.id === E.open);
  if (!s) { sh.hidden = true; E.open = 0; return; }
  /* 级别：主人与可审阅成员能写意见；可查看成员纯只读，没有意见输入框 */
  const canWrite = !!(E.edit && window.canReview(E.edit));
  const i = E.shots.indexOf(s), old = sh.querySelector('.ms-body'), top = old ? old.scrollTop : 0, notes = E.notes[s.id] || [], sf = sfxOf(s);
  sh.hidden = false;
  sh.innerHTML = '<header class="ms-top"><button class="m-back" id="ms-close" aria-label="关闭，回到镜头卡片" title="关闭"><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button><h2>' + s.title + '</h2></header>' +
    '<div class="ms-body">' + frameHtml(s, i, 'ms-frame') + '<div class="ms-meta"><span class="mc-time">' + s.s.toFixed(1) + '–' + s.e.toFixed(1) + ' 秒</span></div>' +
    (sf.length ? '<div class="mc-sfx">' + sf.map(x => '<button class="sfx" data-k="' + x.k + '">▶ ' + x.t.toFixed(1) + 's ' + P.sfxName[x.k] + '</button>').join('') + '</div>' : '') +
    '<p class="mc-sub">' + s.sub + '</p>' +
    '<h4>意见</h4><div class="notes">' + (notes.length ? notes.map((n, k) => window.noteHtml(n, k, canWrite)).join('') : (canWrite ? '<p class="ms-empty">还没有意见，在下面写一条。</p>' : '<p class="ms-empty">还没有意见。</p>')) + '</div>' +
    (canWrite ? '<div class="mc-comp"><input aria-label="给镜头 ' + (i + 1) + ' 写意见" placeholder="给这一镜写意见" value="' + esc(E.draft[s.id] || '') + '"><button class="btn mc-send">发送</button></div>'
      : '<p class="sub ro-hint">你是可查看成员：只能看意见，不能写。</p>') + '</div>';
  sh.querySelector('#ms-close').onclick = close;
  sh.querySelectorAll('.reply button').forEach(b => b.onclick = () => {
    if (!window.netGuard()) return;
    const v = b.previousElementSibling.value.trim(); if (!v) return window.toast('先写下回答');
    const n = notes[+b.dataset.k]; n.reply = v; n.state = '待处理'; E.render(); window.toast('已回答，变回“待处理”');
  });
  const inp = sh.querySelector('.mc-comp input'), body = sh.querySelector('.ms-body');
  if (inp) {
    if (window.isOffline && window.isOffline()) { inp.disabled = true; inp.placeholder = '离线中：恢复联网后才能写意见'; }
    inp.addEventListener('input', () => { E.draft[s.id] = inp.value; });
  }
  const send = () => {
    if (!window.netGuard()) return;
    const v = inp.value.trim(); if (!v) return window.toast('先写下意见');
    (E.notes[s.id] = E.notes[s.id] || []).push({ who: window.me(), text: v, state: '待处理' }); E.draft[s.id] = '';
    /* 这条剪辑上有 Agent 成员时，新意见会回调叫醒它（界面演示，不发请求） */
    const woken = window.agentNotify ? window.agentNotify(E.edit, s.id) : [];
    E.render(); const b = el().querySelector('.ms-body'); b.scrollTop = b.scrollHeight;
    window.toast('意见已发送，状态是“待处理”' + (woken.length ? '；已回调叫醒「' + woken.map(a => a.name).join('、') + '」' : ''));
  };
  if (inp) {
    sh.querySelector('.mc-send').onclick = send;
    inp.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });
  }
  body.scrollTop = top;
}
window.ShotSheet = { open, close, render, frameHtml };
})();
