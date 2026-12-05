/* 手机竖屏：登录页与设密码页（和电脑页共用同一套假会话逻辑，页面结构不同） */
(function () {
'use strict';
const $ = id => document.getElementById(id);
if (!$('m-login')) return;
const F = window.FAKE;

$('m-login').onsubmit = e => {
  e.preventDefault();
  if (!$('m-lg-user').value.trim() || !$('m-lg-pass').value) { $('m-lg-err').textContent = '账号和密码都要填。'; return; }
  window.enter('owner');
};
$('m-pw-1').addEventListener('input', () => {
  const v = $('m-pw-1').value; let n = 0;
  if (v.length >= 8) n++; if (/[a-z]/.test(v) && /[A-Z]/.test(v)) n++; if (/\d/.test(v)) n++; if (/[^\w]/.test(v)) n++;
  $('m-pw-meter').className = 'meter' + (v ? ' l' + Math.max(1, n) : '');
});
$('m-setpw').onsubmit = e => {
  e.preventDefault();
  const name = $('m-pw-name').value.trim(), p1 = $('m-pw-1').value, p2 = $('m-pw-2').value, er = $('m-pw-err');
  if (!name) { er.textContent = '请填一个显示名，意见上会标出是谁写的。'; return; }
  if (p1.length < 8) { er.textContent = '密码至少 8 位。'; return; }
  if (p1 !== p2) { er.textContent = '两次输入的密码不一样。'; return; }
  F.setSession({ role: 'invited', name: name + '（受邀者）' });
  window.enter('invited');
};
})();
