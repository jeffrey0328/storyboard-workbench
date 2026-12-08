/* 手机竖屏：登录页、注册页与设密码页的交互（和电脑页共用同一套账号逻辑，页面结构不同） */
(function () {
  'use strict';
  const $ = id => document.getElementById(id);

  $('m-login').onsubmit = e => {
    e.preventDefault();
    if (!$('m-lg-user').value.trim() || !$('m-lg-pass').value) { $('m-lg-err').textContent = '账号和密码都要填。'; return; }
    if (window.NET && !window.NET.online) window.toast('离线中：进入这台设备上已缓存的内容');
    window.enter('owner');
  };
  $('m-pw-1').addEventListener('input', () => { $('m-pw-meter').className = 'meter' + window.meterOf($('m-pw-1').value); });
  $('m-setpw').onsubmit = e => {
    e.preventDefault();
    const name = $('m-pw-name').value.trim(), p1 = $('m-pw-1').value, p2 = $('m-pw-2').value, er = $('m-pw-err');
    if (!name) { er.textContent = '请填一个显示名，意见上会标出是谁写的。'; return; }
    if (p1.length < 8) { er.textContent = '密码至少 8 位。'; return; }
    if (p1 !== p2) { er.textContent = '两次输入的密码不一样。'; return; }
    const a = window.accountOf('invited'); a.base = name; a.name = name + '（受邀者）';
    window.PROTO.me.invited.name = a.name;
    window.enter('invited');
  };

  /* 注册入口与注册表单（手机版） */
  $('m-to-register').onclick = () => window.setMode('register');
  $('m-rg-back').onclick = () => window.setMode('login');
  $('m-rg-1').addEventListener('input', () => { $('m-rg-meter').className = 'meter' + window.meterOf($('m-rg-1').value); });
  $('m-register').onsubmit = e => {
    e.preventDefault();
    if (!window.netGuard()) return;
    const er = $('m-rg-err'), err = window.registerAccount($('m-rg-name').value.trim(), $('m-rg-1').value);
    if (err) { er.textContent = err; return; }
    er.textContent = '';
    window.enter('registered');
    window.toast('注册成功：主人给你授权后，这里就会出现剪辑');
  };
})();