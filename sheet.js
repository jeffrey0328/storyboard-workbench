/* 镜头的全屏意见页（原型 sheet.js 移植）：电脑和手机共用，从卡片位置放大铺满，关闭回同一张卡片；
   头图用真实首帧截图，音效按钮用真实音频 */
(function () {
'use strict';
const E = window.E;
if (!E) return;
const $ = id => document.getElementById(id);
const esc = window.escapeText;
const { offline } = window.SBW;
const comments = window.ShotNotes;
const reduce = () => matchMedia('(prefers-reduced-motion:reduce)').matches;
const FULL = 'inset(0px 0px 0px 0px round 0px)';
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 48% 38%),hsl(' + ((h + 40) % 360) + ' 38% 14%))';
const hueOf = id => (id * 47 + 160) % 360;
const host = () => $(window.isNarrow() ? 'm-edit' : 'app');
const cardOf = uid => document.querySelector(window.isNarrow() ? '.mc[data-uid="' + CSS.escape(uid) + '"]' : '#shot' + CSS.escape(uid));
const sfxOf = s => E.sfxList().filter(x => x.t >= s.s && x.t < s.e + 0.2);
const firstFrame = s => s.frames?.length ? E.frame(s.frames[0][0]) : '';
let sheet, renderedShot, renderedNetOff = false, closing;

const frameHtml = (s, i, cls, badge) => {
  const img = firstFrame(s);
  const bg = img ? 'background:url(\'' + img + '\') center/cover' : 'background:' + cover(Number(s.hue ?? hueOf(s.id)));
  return '<div class="' + cls + (img ? ' has-img' : '') + '" style="' + esc(bg) + '"><div class="mc-art' + (s.pip ? ' pip' : '') + '"></div><span class="mc-form' + (s.pip ? ' pip' : '') + '">' + esc(s.form) + '</span><span class="mc-no">' + (i + 1) + '</span>' + (badge || '') + '</div>';
};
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
  if (closing) { closing.cancel(); closing = null; }
  const card = cardOf(uid), clip = card && clipFrom(card);
  E.open = uid;
  renderedShot = null; // 关着时预渲染的内容可能已过时，点开时重新渲染
  comments.markRead(uid);
  render();
  const sh = el(); sh.hidden = false; sh.querySelector('.ms-body').scrollTop = 0;
  if (clip && !reduce()) sh.animate([{ clipPath: clip, opacity: 0.4 }, { clipPath: FULL, opacity: 1 }], { duration: 440, easing: 'cubic-bezier(.22,.8,.3,1)' });
}
function close() {
  comments.flush();
  const card = cardOf(E.open), sh = el();
  E.open = null; renderedShot = null;
  if (!card || reduce()) { sh.hidden = true; return; }
  closing = sh.animate([{ clipPath: FULL, opacity: 1 }, { clipPath: clipFrom(card), opacity: 0.3 }], { duration: 340, easing: 'cubic-bezier(.22,.8,.3,1)', fill: 'forwards' });
  closing.onfinish = () => { closing.cancel(); closing = null; sh.hidden = true; };
}
document.addEventListener('keydown', e => { if (e.key === 'Escape' && E.open !== null) close(); });

function notesHtml(uid) {
  const notes = E.notes[uid] || [];
  if (notes.length) return notes.map(window.noteHtml).join('');
  const text = offline || comments.loaded ? (canWrite() ? '还没有意见，在下面写一条。' : '还没有意见。') :
    comments.loadError ? '意见暂未载入。' : '正在读取意见…';
  return '<p class="ms-empty">' + text + '</p>';
}

/* 级别（任务 438）：主人与可审阅成员能写意见；可查看成员纯只读，意见输入换成一句说明
   （照已验收原型）。后台没有「我的级别」查询接口，edit.js 探测一次；探测完成前受邀者按可查看处理。 */
const canWrite = () => offline || window.S.role === 'owner' || !!(window.memberAccess && window.memberAccess.canReview);

function syncDraft(uid, preserveFocus = false) {
  if (uid !== E.open) return;
  const input = sheet.querySelector('.mc-comp input');
  if (!input) return; // 可查看成员：没有意见输入框
  if (preserveFocus && input === document.activeElement) return;
  const text = E.draft[uid] || '';
  if (input.value !== text) input.value = text;
}

function refreshFeedback() {
  if (offline || E.open === null) return;
  const status = sheet.querySelector('.mc-feedback');
  const send = sheet.querySelector('.mc-send');
  if (!status || !send) return;
  const text = comments.messageOf(E.open) || comments.loadError;
  if (status.textContent !== text) status.textContent = text;
  send.disabled = comments.sending;
}

function refreshNotes() {
  if (E.open === null) return;
  const notes = sheet.querySelector('.notes');
  const html = notesHtml(E.open);
  if (notes.renderedHtml !== html) {
    const body = sheet.querySelector('.ms-body'), top = body.scrollTop;
    notes.innerHTML = notes.renderedHtml = html;
    body.scrollTop = top;
  }
  syncDraft(E.open, true);
  refreshFeedback();
}

function render() {
  const sh = el();
  /* 意见页关着时也把当前镜头的内容预渲染好（保持隐藏）：意见输入框在页面里就绪，
     点开镜头才铺满；可查看成员预渲染里同样没有意见输入框（任务 438） */
  const s = E.shots.find(x => x.id === E.open) || (E.open === null ? E.shots.find(x => x.id === E.sel) : null);
  if (!s) { sh.hidden = true; E.open = null; renderedShot = null; return; }
  const netOff = !!(window.isOfflineNet && window.isOfflineNet());
  if (!offline && renderedShot === s && renderedNetOff === netOff) return;
  renderedNetOff = netOff;
  const i = E.shots.indexOf(s), old = sh.querySelector('.ms-body'), top = old ? old.scrollTop : 0, sf = sfxOf(s);
  renderedShot = s;
  sh.hidden = E.open === null;
  sh.innerHTML = '<header class="ms-top"><button class="m-back" id="ms-close" aria-label="关闭，回到镜头卡片" title="关闭"><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button><h2>' + esc(s.title) + '</h2></header>' +
    '<div class="ms-body">' + frameHtml(s, i, 'ms-frame') + '<div class="ms-meta"><span class="mc-time">' + E.timeRange(s) + '</span></div>' +
    (sf.length ? '<div class="mc-sfx">' + sf.map(x => '<button class="sfx" data-k="' + esc(x.k) + '">▶ ' + x.t.toFixed(1) + 's ' + esc(E.SFX[x.k] || x.k) + '</button>').join('') + '</div>' : '') +
    '<p class="mc-sub">' + esc(s.sub) + '</p>' +
    '<h4>意见</h4><div class="notes">' + notesHtml(s.id) + '</div>' +
    (canWrite()
      ? '<div class="mc-comp"><input aria-label="给镜头 ' + (i + 1) + ' 写意见" placeholder="给这一镜写意见"><button class="btn mc-send">' +
        (offline ? '发送' : comments.panel ? '保存并发送' : '发送意见') + '</button></div>' +
        (offline ? '' : '<p class="mc-feedback" role="status"></p>')
      : '<p class="sub ro-hint">你是可查看成员：只能看意见，不能写。</p>') + '</div>';
  sh.querySelector('#ms-close').onclick = close;
  const body = sh.querySelector('.ms-body');
  body.scrollTop = top;
  syncDraft(s.id);
  const inp = sh.querySelector('.mc-comp input');
  const button = sh.querySelector('.mc-send');
  if (!inp) return; /* 可查看成员：没有意见输入框，无需绑定写操作 */
  if (!offline) {
    sh.querySelector('.notes').renderedHtml = notesHtml(s.id);
    refreshFeedback();
    if (window.isOfflineNet && window.isOfflineNet()) {
      /* 离线只读（任务 410）：意见能看不能写，输入框禁用并说明原因 */
      inp.disabled = true;
      inp.placeholder = '离线中：恢复联网后才能写意见';
      button.onclick = () => window.netGuard();
      return;
    }
    inp.addEventListener('input', () => comments.input(s.id, inp.value));
    inp.addEventListener('blur', () => { comments.flush(); syncDraft(s.id); });
    button.onclick = () => comments.send(s.id);
    inp.addEventListener('keydown', e => {
      if (comments.panel && e.key === 'Enter' && !e.isComposing && e.keyCode !== 229) comments.send(s.id);
    });
    return;
  }
  const notes = E.notes[s.id] || [];
  sh.querySelectorAll('.reply button').forEach(b => b.onclick = () => {
    const v = b.previousElementSibling.value.trim(); if (!v) return window.toast('先写下回答');
    const n = notes[+b.dataset.k]; n.reply = v; n.state = '待处理'; E.render(); window.toast('已回答，变回“待处理”');
  });
  inp.addEventListener('input', () => { E.draft[s.id] = inp.value; });
  const send = () => {
    const v = inp.value.trim(); if (!v) return window.toast('先写下意见');
    (E.notes[s.id] = E.notes[s.id] || []).push({ who: window.me(), text: v, state: '待处理' }); E.draft[s.id] = '';
    E.render(); const b = el().querySelector('.ms-body'); b.scrollTop = b.scrollHeight; window.toast('意见已发送，状态是“待处理”');
  };
  button.onclick = send;
  inp.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });
}
window.ShotSheet = { open, close, render, frameHtml, refreshNotes, refreshFeedback, syncDraft, invalidate: () => { renderedShot = null; } };
})();
