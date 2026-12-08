(function () {
'use strict';
const E = window.E;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

/* 一条意见；canWrite 为假（可查看成员）时不显示「智能体问」的回答框 */
function noteHtml(n, k, canWrite) {
  return '<div class="note"><div class="who">' + esc(n.who) + '<span class="ns ' + n.state + '">' + n.state + '</span></div>' + esc(n.text) +
    (n.state === '需要你回答' && canWrite ? '<p class="q"><b>智能体问：</b>' + esc(n.q) + '</p><div class="reply"><input aria-label="回答" placeholder="写下你的回答"><button data-k="' + k + '">回答</button></div>' : '') +
    (n.state === '需要你回答' && !canWrite ? '<p class="q"><b>智能体问：</b>' + esc(n.q) + '</p>' : '') +
    (n.reply ? '<p class="q" style="border-color:var(--teal)"><b>你的回答：</b>' + esc(n.reply) + '</p>' : '') + '</div>';
}

window.noteHtml = noteHtml;
window.unreadOf = uid => (E.notes[uid] || []).filter(n => n.unread).length;
window.unreadHtml = uid => { const n = window.unreadOf(uid); return n ? '<i class="ub" aria-label="' + n + ' 条未读新意见">' + n + '</i>' : ''; };
})();
