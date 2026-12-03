/* 意见小工具（原型 notes.js 原样移植）：未读数与意见条目渲染 */
(function () {
'use strict';
const E = window.E;
if (!E) return;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function noteHtml(n, k) {
  return '<div class="note"><div class="who">' + esc(n.who) + '<span class="ns ' + n.state + '">' + n.state + '</span></div>' + esc(n.text) +
    (n.state === '需要你回答' ? '<p class="q"><b>智能体问：</b>' + esc(n.q) + '</p><div class="reply"><input aria-label="回答" placeholder="写下你的回答"><button data-k="' + k + '">回答</button></div>' : '') +
    (n.reply ? '<p class="q" style="border-color:var(--teal)"><b>你的回答：</b>' + esc(n.reply) + '</p>' : '') + '</div>';
}

window.noteHtml = noteHtml;
window.unreadOf = uid => (E.notes[uid] || []).filter(n => n.unread).length;
window.unreadHtml = uid => { const n = window.unreadOf(uid); return n ? '<i class="ub" aria-label="' + n + ' 条未读新意见">' + n + '</i>' : ''; };
})();
