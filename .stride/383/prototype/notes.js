(function () {
'use strict';
const E = window.E;
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const draftCount = () => Object.values(E.drafts).filter(v => v && v.trim()).length;
const label = () => draftCount() ? '发送意见（' + draftCount() + ' 条草稿）' : '发送意见';

function noteHtml(n, k) {
  return '<div class="note"><div class="who">' + esc(n.who) + '<span class="ns ' + n.state + '">' + n.state + '</span></div>' + esc(n.text) +
    (n.state === '需要你回答' ? '<p class="q"><b>智能体问：</b>' + esc(n.q) + '</p><div class="reply"><input aria-label="回答" placeholder="写下你的回答"><button data-k="' + k + '">回答</button></div>' : '') +
    (n.reply ? '<p class="q" style="border-color:var(--teal)"><b>你的回答：</b>' + esc(n.reply) + '</p>' : '') + '</div>';
}

window.noteHtml = noteHtml;
window.fillNotes = (el, s) => {
  el.querySelectorAll('[data-mark]').forEach(b => b.onclick = () => {
    s.mark = s.mark === b.dataset.mark ? '' : b.dataset.mark; E.render();
    window.toast(s.mark ? '镜头状态标为“' + s.mark + '”，所有登录的人都看得到' : '已取消镜头状态标记');
  });
  const list = E.notes[s.id] || [], box = el.querySelector('.notes');
  box.innerHTML = list.map(noteHtml).join('');
  box.querySelectorAll('.reply button').forEach(b => b.onclick = () => {
    const inp = b.previousElementSibling, v = inp.value.trim();
    if (!v) return window.toast('先写下回答');
    const n = list[+b.dataset.k]; n.reply = v; n.state = '待处理'; E.render();
    window.toast('已回答，这条意见变回“待处理”，等智能体接着改');
  });
  const ta = el.querySelector('textarea');
  ta.value = E.drafts[s.id] || '';
  ta.addEventListener('input', () => { E.drafts[s.id] = ta.value; const sb = $('send'); if (sb) sb.textContent = label(); });
};

window.addSendBar = wrap => {
  const bar = document.createElement('div'); bar.className = 'sendbar';
  bar.innerHTML = '<button class="btn" id="send">' + label() + '</button><span class="sub">发出后智能体马上能读到；每条意见旁会显示处理状态：待处理、已处理、需要你回答</span>';
  wrap.appendChild(bar);
  $('send').onclick = () => {
    let n = 0;
    E.shots.forEach(s => {
      const v = (E.drafts[s.id] || '').trim(); if (!v) return;
      (E.notes[s.id] = E.notes[s.id] || []).push({ who: window.me(), text: v, state: '待处理' }); E.drafts[s.id] = ''; n++;
    });
    if (!n) return window.toast('还没有写意见');
    E.render(); window.toast('已发送 ' + n + ' 条意见，状态是“待处理”');
  };
};
})();
