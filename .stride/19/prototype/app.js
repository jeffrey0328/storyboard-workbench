(function () {
'use strict';
const P = window.PROTO;
const $ = id => document.getElementById(id);
const app = $('app');
const S = window.S = { role: 'owner', loginLayout: 1, pwLayout: 1, mode: 'login', screen: 'auth', busy: false };
const reduce = () => matchMedia('(prefers-reduced-motion:reduce)').matches;
const fire = n => document.dispatchEvent(new Event(n));
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

/* ---------- 小工具：提示、输入框、确认框、试听音 ---------- */
let tt;
window.toast = msg => { const t = $('toast'); t.textContent = msg; t.classList.add('show'); clearTimeout(tt); tt = setTimeout(() => t.classList.remove('show'), 2600); };
window.ask = (title, value) => new Promise(res => {
  const m = $('mask'), i = $('dlg-in'); $('dlg-t').textContent = title; i.value = value || ''; i.hidden = false; m.hidden = false; i.focus(); i.select();
  const done = v => { m.hidden = true; $('dlg').onsubmit = null; $('dlg-x').onclick = null; res(v); };
  $('dlg').onsubmit = e => { e.preventDefault(); const v = i.value.trim(); done(v || null); };
  $('dlg-x').onclick = () => done(null);
});
/* 确认框（移除成员、全部清理这类不可逆操作用）：复用同一个弹窗，藏起输入框 */
window.confirmDlg = (title, text, okText) => new Promise(res => {
  const m = $('mask'), i = $('dlg-in'), dlg = $('dlg');
  $('dlg-t').textContent = title; i.hidden = true;
  let p = dlg.querySelector('.dlg-text');
  if (!p) { p = document.createElement('p'); p.className = 'sub dlg-text'; p.style.margin = '0'; i.insertAdjacentElement('afterend', p); }
  p.textContent = text; p.hidden = false;
  const ok = dlg.querySelector('button[type=submit]'); ok.textContent = okText || '确定';
  m.hidden = false; ok.focus();
  const done = v => { m.hidden = true; p.hidden = true; ok.textContent = '确定'; dlg.onsubmit = null; $('dlg-x').onclick = null; res(v); };
  dlg.onsubmit = e => { e.preventDefault(); done(true); };
  $('dlg-x').onclick = () => done(false);
});
/* 复制到剪贴板（原型里只做界面演示，剪贴板不可用时也提示已复制） */
window.copyText = (text, what) => {
  const done = () => window.toast('已复制' + (what ? what : ''));
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, done); else done();
};
let ac;
window.beep = k => {
  try {
    ac = ac || new (window.AudioContext || window.webkitAudioContext)();
    const t0 = ac.currentTime, g = ac.createGain(); g.connect(ac.destination);
    const tone = (f, d, at) => { const o = ac.createOscillator(); o.frequency.value = f; o.connect(g); o.start(t0 + at); o.stop(t0 + at + d); };
    const noise = d => { const b = ac.createBuffer(1, ac.sampleRate * d, ac.sampleRate), a = b.getChannelData(0); for (let i = 0; i < a.length; i++) a[i] = (Math.random() * 2 - 1) * (1 - i / a.length); const s = ac.createBufferSource(); s.buffer = b; const f = ac.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = 1500; s.connect(f); s.connect(g); s.start(t0); };
    g.gain.setValueAtTime(.15, t0); g.gain.exponentialRampToValueAtTime(.001, t0 + .5);
    if (k === 'tick') tone(1200, .06, 0); else if (k === 'whoosh') noise(.4); else { noise(.2); tone(1568, .3, .18); }
  } catch (e) { /* 没有音频设备也不影响原型 */ }
};

/* ---------- 宽度：窗口窄或点了“手机”都算手机宽度 ---------- */
const isNarrow = () => app.classList.contains('narrow');
window.isNarrow = isNarrow;
new ResizeObserver(() => {
  const n = app.clientWidth < 700;
  if (n === isNarrow()) return;
  app.classList.toggle('narrow', n);
  show(S.screen); fire('layoutchange');
}).observe(app);
/* 打开时的宽度先定下来（与真实页面一致）：手机宽度一打开就走手机首页 */
app.classList.toggle('narrow', app.clientWidth < 700);
const phoneBox = $('phone'), frame = $('frame');
const fit = () => {
  const framed = document.body.classList.contains('phone') && innerWidth >= 500;
  const k = framed ? Math.min(1, (frame.clientWidth - 56) / 390, (frame.clientHeight - 56) / 844) : 1;
  phoneBox.style.setProperty('--k', k.toFixed(4));
};
window.scaleK = () => app.offsetWidth ? app.getBoundingClientRect().width / app.offsetWidth : 1;
new ResizeObserver(fit).observe(frame);
document.querySelectorAll('[data-width]').forEach(b => b.onclick = () => {
  document.body.classList.toggle('phone', b.dataset.width === 'phone'); fit();
  document.querySelectorAll('[data-width]').forEach(x => x.classList.toggle('on', x === b));
});
$('proto-t').onclick = () => { const o = $('proto').classList.toggle('open'); $('proto-t').setAttribute('aria-expanded', o); };

/* ---------- 身份：主人 / 每位受邀者（按级别）/ 新注册的主人（注册即主人） ---------- */
const isOwnerRole = r => r === 'owner' || r === 'registered';
function roleText(r, m) {
  if (r === 'owner') return '主人：能新建、整理、审阅自己的剪辑';
  if (r === 'registered') return '新注册的主人：这是你自己的剪辑空间';
  const a = window.accountOf(r), hasReview = !!(a && Object.keys(a.grants || {}).some(k => a.grants[k] === 'review'));
  if (m) return hasReview ? '受邀者：在可审阅的剪辑上能写意见；可查看的只能看' : '受邀者：只能查看，不能写意见';
  return hasReview ? '受邀者：可审阅的剪辑能写意见、通过或要求修改；可查看的只能看' : '受邀者：只能查看，不能写意见';
}
function renderRoles() {
  const box = $('roles'); if (!box) return;
  const owner = P.accounts.find(x => x.map === 'owner');
  const list = [{ map: 'owner', label: '主人' }]
    .concat(P.accounts.filter(a => a.kind !== 'agent' && a.inviter === owner.id).map(a => ({ map: a.map, label: a.base })))
    .concat([{ map: 'registered', label: '新主人' }]);
  box.innerHTML = list.map(x => '<button class="pb' + (x.map === S.role ? ' on' : '') + '" data-role="' + x.map + '">' + esc(x.label) + '</button>').join('');
}
function setRole(r) {
  if (!P.me[r]) return;
  S.role = r;
  const isOwner = isOwnerRole(r);
  app.classList.toggle('role-owner', isOwner); app.classList.toggle('role-invited', !isOwner);
  const name = P.me[r].name;
  $('av-ch').textContent = name[0]; $('mn-name').textContent = name; $('m-av-ch').textContent = name[0]; $('m-mn-name').textContent = name;
  $('mn-role').textContent = roleText(r, false); $('m-mn-role').textContent = isOwner ? '主人（在手机上只看、试听、写意见）' : roleText(r, true);
  renderRoles();
  fire('rolechange');
}
$('roles').addEventListener('click', e => { const b = e.target.closest('[data-role]'); if (b && b.dataset.role !== S.role) setRole(b.dataset.role); });
window.me = () => P.me[S.role].name;
window.setRole = setRole;
window.renderRoles = renderRoles;
document.addEventListener('accountschange', renderRoles);

/* ---------- 页面切换 ---------- */
function show(name) {
  S.screen = name;
  const n = isNarrow();
  ['auth', 'home', 'edit', 'settings'].forEach(id => { $(id).classList.toggle('off', n || id !== name); $('m-' + id).classList.toggle('off', !n || id !== name); });
}
window.show = show;

/* ---------- 登录页 / 注册页 / 设密码页 ---------- */
function setMode(m) {
  S.mode = m;
  const a = $('auth');
  a.dataset.mode = m; a.dataset.layout = m === 'setpw' ? S.pwLayout : S.loginLayout;
  $('login-form').hidden = m !== 'login'; $('register-form').hidden = m !== 'register'; $('setpw-form').hidden = m !== 'setpw';
  const ma = $('m-auth'); ma.dataset.mode = m; ma.dataset.layout = a.dataset.layout;
  $('m-login').hidden = m !== 'login'; $('m-register').hidden = m !== 'register'; $('m-setpw').hidden = m !== 'setpw';
  document.querySelectorAll('[data-l]').forEach(b => b.classList.toggle('on', +b.dataset.l === +a.dataset.layout));
}
window.setMode = setMode;
document.querySelectorAll('[data-l]').forEach(b => b.onclick = () => {
  if (S.mode === 'setpw') S.pwLayout = +b.dataset.l; else S.loginLayout = +b.dataset.l;
  setMode(S.mode);
});
function toAuth(m) {
  document.body.classList.remove('enter'); /* 回到登录页时去掉首页的进入动效标记（与真实页面一致） */
  $('menu').hidden = true; $('invite').hidden = true;
  const a = $('auth'); a.classList.remove('leaving'); $('authcard').style.visibility = '';
  $('authcard').classList.remove('shrinking');
  ['login-form', 'register-form', 'setpw-form', 'm-login', 'm-register', 'm-setpw'].forEach(id => $(id).reset());
  ['pw-meter', 'rg-meter', 'm-pw-meter', 'm-rg-meter'].forEach(id => { $(id).className = 'meter'; });
  ['lg-err', 'pw-err', 'rg-err', 'm-lg-err', 'm-pw-err', 'm-rg-err'].forEach(id => { $(id).textContent = ''; });
  $('m-auth').classList.remove('leaving'); $('m-card').style.visibility = ''; $('m-auth').style.zIndex = '';
  setMode(m); show('auth');
}
window.toAuth = toAuth;
$('go-login').onclick = () => toAuth('login');
$('go-register').onclick = () => toAuth('register');
$('go-setpw').onclick = () => toAuth('setpw');
$('logout').onclick = () => toAuth('login');
$('to-register').onclick = () => setMode('register');
$('rg-back').onclick = () => setMode('login');

/* 密码强度条（设密码页与注册页共用同一套算法） */
function meterOf(v) { let n = 0; if (v.length >= 8) n++; if (/[a-z]/.test(v) && /[A-Z]/.test(v)) n++; if (/\d/.test(v)) n++; if (/[^\w]/.test(v)) n++; return v ? ' l' + Math.max(1, n) : ''; }
window.meterOf = meterOf;
$('pw-1').addEventListener('input', () => { $('pw-meter').className = 'meter' + meterOf($('pw-1').value); });
$('rg-1').addEventListener('input', () => { $('rg-meter').className = 'meter' + meterOf($('rg-1').value); });

$('login-form').onsubmit = e => {
  e.preventDefault();
  if (!$('lg-user').value.trim() || !$('lg-pass').value) { $('lg-err').textContent = '账号和密码都要填。'; return; }
  if (window.NET && !window.NET.online) window.toast('离线中：进入这台设备上已缓存的内容');
  enter('owner');
};
$('setpw-form').onsubmit = e => {
  e.preventDefault();
  const name = $('pw-name').value.trim(), p1 = $('pw-1').value, p2 = $('pw-2').value, er = $('pw-err');
  if (!name) { er.textContent = '请填一个显示名，意见上会标出是谁写的。'; return; }
  if (p1.length < 8) { er.textContent = '密码至少 8 位。'; return; }
  if (p1 !== p2) { er.textContent = '两次输入的密码不一样。'; return; }
  const err = window.redeemInvite(name);
  if (err) { er.textContent = err; return; }
  er.textContent = '';
  enter('invited');
};
/* 注册：只填名字和密码；名字不能和已有账号重名；注册即成为主人，有自己的剪辑空间 */
window.registerAccount = (name, p1) => {
  if (!name) return '请填一个名字，意见上会标出是谁写的。';
  if (P.accounts.some(a => a.base === name)) return '这个名字已经有人用了，换一个。';
  if (p1.length < 8) return '密码至少 8 位。';
  const a = window.accountOf('registered');
  a.base = name; a.name = name + '（新主人）'; a.role = 'owner'; a.origin = 'register'; a.grants = {};
  P.me.registered.name = a.name; P.pw.registered = p1;
  return null;
};
$('register-form').onsubmit = e => {
  e.preventDefault();
  if (!window.netGuard()) return;
  const er = $('rg-err'), err = window.registerAccount($('rg-name').value.trim(), $('rg-1').value);
  if (err) { er.textContent = err; return; }
  er.textContent = '';
  enter('registered');
  window.toast('注册成功：你就是主人，这是你自己的剪辑空间');
};

/* ---------- 登录后：登录框缩成右上角头像，内容弹起 ---------- */
function enter(role) {
  if (S.busy) return;
  const m = isNarrow(), p = m ? 'm-' : '';
  const home = $(p + 'home'), auth = $(p + 'auth'), card = m ? $('m-card') : $('authcard'), av = $(p + 'avatar');
  setRole(role);
  window.renderHome(true);
  if (reduce()) { show('home'); home.classList.remove('pre', 'in'); return; }
  S.busy = true;
  const r = card.getBoundingClientRect();
  const clone = card.cloneNode(true); clone.removeAttribute('id'); clone.classList.add('shrink', 'shrinking');
  clone.querySelectorAll('[id]').forEach(n => n.removeAttribute('id'));
  const k = window.scaleK();
  Object.assign(clone.style, { left: r.left + 'px', top: r.top + 'px', width: r.width / k + 'px', height: r.height / k + 'px', borderRadius: '22px', transformOrigin: '0 0', transform: 'scale(' + k + ')' });
  document.body.appendChild(clone);
  card.style.visibility = 'hidden';
  auth.style.zIndex = 10;
  home.classList.remove('in'); home.classList.add('pre');
  show('home'); auth.classList.remove('off'); auth.classList.add('leaving');
  const t = av.getBoundingClientRect();
  const anim = clone.animate([
    { left: r.left + 'px', top: r.top + 'px', width: r.width / k + 'px', height: r.height / k + 'px', borderRadius: '22px' },
    { left: t.left + 'px', top: t.top + 'px', width: t.width / k + 'px', height: t.height / k + 'px', borderRadius: '50%' }
  ], { duration: 650, easing: 'cubic-bezier(.34,1.25,.5,1)', fill: 'forwards' });
  anim.onfinish = () => {
    clone.remove();
    home.classList.remove('pre'); home.classList.add('in'); av.classList.remove('pop'); void av.offsetWidth; av.classList.add('pop');
    auth.classList.add('off'); auth.classList.remove('leaving'); auth.style.zIndex = ''; card.style.visibility = '';
    S.busy = false;
  };
}
window.enter = enter;

/* ---------- 头像菜单与邀请链接（生成时勾选对方能看哪些剪辑，默认可查看） ---------- */
$('avatar').onclick = e => { e.stopPropagation(); $('invite').hidden = true; $('menu').hidden = !$('menu').hidden; };
document.addEventListener('click', e => { if (!e.target.closest('.avwrap') && !e.target.closest('.mask')) { $('menu').hidden = true; $('invite').hidden = true; } });
$('mn-settings').onclick = () => { $('menu').hidden = true; window.openSettings && window.openSettings(); };

/* 邀请勾选弹窗：电脑与手机共用；只列我自己的剪辑；pre 是预先勾上的剪辑（从成员面板进来时用） */
window.openInvitePicker = pre => {
  if (!window.netGuard()) return;
  $('menu').hidden = true; $('m-menu').hidden = true; $('invite').hidden = true;
  const mine = window.ownEdits(), list = $('pick-list');
  $('pick-err').textContent = '';
  if (!mine.length) {
    list.innerHTML = '<p class="cempty">你还没有自己的剪辑。先新建一条，再邀请人来看。</p>';
    $('pick-go').disabled = true;
  } else {
    $('pick-go').disabled = false;
    list.innerHTML = mine.map(e => '<label class="gck"><input type="checkbox" data-edit="' + e.id + '"' + (e.id === pre ? ' checked' : '') + ' aria-label="让对方看 ' + esc(e.title) + '"><span>' + esc(e.title) + '</span></label>').join('');
  }
  $('pick-mask').hidden = false;
};
function closePicker() { $('pick-mask').hidden = true; }
$('pick-x').onclick = closePicker;
$('pick-list').addEventListener('change', () => { $('pick-err').textContent = ''; });
$('pick-mask').addEventListener('click', e => { if (e.target === $('pick-mask')) closePicker(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') closePicker(); });
$('pick-go').onclick = () => {
  const ids = Array.from($('pick-list').querySelectorAll('input:checked')).map(i => i.dataset.edit);
  if (!ids.length) { $('pick-err').textContent = '至少勾选一条剪辑，对方才知道能看什么。'; return; }
  const id = Array.from({ length: 12 }, () => 'abcdefghjkmnpqrstuvwxyz23456789'[Math.floor(Math.random() * 31)]).join('');
  const me = window.accountOf();
  P.invites.unshift({ token: id, created: '刚刚', days: 7, used: false, inviter: me ? me.id : 'u1', edits: ids });
  closePicker();
  const url = 'https://workbench.example.com/invite/' + id;
  if (window.isNarrow()) {
    try { navigator.clipboard.writeText(url); } catch (e) { /* 原型不强求 */ }
    window.toast('邀请链接已生成并复制：对方能看你勾选的 ' + ids.length + ' 条剪辑，默认可查看');
  } else {
    $('inv-link').textContent = url;
    $('inv-scope').textContent = '对方能看：勾选的 ' + ids.length + ' 条剪辑，级别是可查看。之后可在设置的受邀者里调整级别。';
    $('invite').dataset.token = id;
    $('invite').hidden = false;
  }
};
$('mk-invite').onclick = () => window.openInvitePicker();
$('inv-copy').onclick = () => window.copyText($('inv-link').textContent, '邀请链接');
$('inv-close').onclick = () => { $('invite').hidden = true; };
$('inv-open').onclick = () => {
  window.pendingInvite = $('invite').dataset.token || null;
  const v = P.invites.find(x => x.token === window.pendingInvite);
  if (v) {
    const t = '主人邀请你一起看分镜：勾选的 ' + v.edits.length + ' 条剪辑，你可以查看。链接只能用一次，还剩 ' + v.days + ' 天有效。';
    document.querySelectorAll('#setpw-form .sub,#m-setpw .sub').forEach(x => { x.textContent = t; });
  }
  toAuth('setpw');
};
/* 兑换邀请：受邀者拿到的正是链接里勾选的那几条剪辑，级别是可查看（主人之后可调成可审阅） */
window.redeemInvite = name => {
  const v = P.invites.find(x => x.token === window.pendingInvite) || P.invites.find(x => !x.used);
  window.pendingInvite = null;
  if (!v || v.used) return '这个邀请链接已经用过、自动作废了，请让主人重新生成一个。';
  v.used = true; v.by = name;
  const grants = {}; (v.edits || []).forEach(id => { grants[id] = 'view'; });
  const old = P.accounts.find(x => x.map === 'invited');
  if (old) P.accounts.splice(P.accounts.indexOf(old), 1);
  window.makeAccount('invited', name, v.inviter, grants);
  fire('grantschange');
  return null;
};

/* 打开即进入「主人（你）」的首页，带着演示剪辑，不再先落在登录页；
   登录、注册、设密码仍可从控制条「跳到」或「退出登录」进入。
   做法参照真实离线页有会话时的初始化：定身份 → 渲染首页 → 显示首页 → 页面加进入动效；手机宽度走手机首页。 */
setRole('owner');
setMode('login');
show('home');
window.renderHome && window.renderHome(true);
document.body.classList.add('enter');
})();
