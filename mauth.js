/* Bind both login layouts to the same validation and session flow. */
(function () {
'use strict';
const $ = id => document.getElementById(id);
const prefixes = ['', 'm-'];
const submitButtons = document.querySelectorAll('#auth button[type=submit], #m-auth button[type=submit]');
let submitting = false;

async function submit(mode, name, password, error) {
  if (submitting || window.S.busy) return;
  submitting = true;
  submitButtons.forEach(button => { button.disabled = true; });
  error.textContent = '';
  try {
    await window.authenticate(mode, name, password);
  } catch (failure) {
    error.textContent = failure.message;
  } finally {
    submitting = false;
    submitButtons.forEach(button => { button.disabled = false; });
  }
}

for (const p of prefixes) {
  $(p ? 'm-login-form' : 'login-form').onsubmit = event => {
    event.preventDefault();
    const name = $(p + 'lg-user').value.trim(), password = $(p + 'lg-pass').value;
    const error = $(p + 'lg-err');
    if (!name || !password) { error.textContent = '账号和密码都要填。'; return; }
    submit('login', name, password, error);
  };
  $(p + 'pw-1').addEventListener('input', () => {
    const password = $(p + 'pw-1').value;
    const strength = [password.length >= 8, /[a-z]/.test(password) && /[A-Z]/.test(password),
      /\d/.test(password), /[^\w]/.test(password)].filter(Boolean).length;
    $(p + 'pw-meter').className = 'meter' + (password ? ' l' + Math.max(1, strength) : '');
  });
  $(p ? 'm-setpw' : 'setpw-form').onsubmit = event => {
    event.preventDefault();
    const name = $(p + 'pw-name').value.trim(), password = $(p + 'pw-1').value;
    const error = $(p + 'pw-err');
    if (!name) { error.textContent = '请填一个显示名，意见上会标出是谁写的。'; return; }
    if (password.length < 8) { error.textContent = '密码至少 8 位。'; return; }
    if (password !== $(p + 'pw-2').value) { error.textContent = '两次输入的密码不一样。'; return; }
    submit('setpw', name, password, error);
  };
  $(p ? 'm-register-form' : 'register-form').onsubmit = event => {
    event.preventDefault();
    const name = $(p + 'rg-name').value.trim(), password = $(p + 'rg-1').value;
    const error = $(p + 'rg-err');
    if (!name) { error.textContent = '请填一个名字，意见上会标出是谁写的。'; return; }
    if (password.length < 8) { error.textContent = '密码至少 8 位。'; return; }
    submit('register', name, password, error);
  };
  $(p + 'rg-1').addEventListener('input', () => {
    const password = $(p + 'rg-1').value;
    const strength = [password.length >= 8, /[a-z]/.test(password) && /[A-Z]/.test(password),
      /\d/.test(password), /[^\w]/.test(password)].filter(Boolean).length;
    $(p + 'rg-meter').className = 'meter' + (password ? ' l' + Math.max(1, strength) : '');
  });
}
})();
