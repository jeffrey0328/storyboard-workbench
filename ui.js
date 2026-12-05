/* 外壳与共用界面逻辑（移植自原型 app.js）：控制条、宽度与手机框、会话与身份、
   页面分支 show()、登录进场动画、头像菜单与邀请、toast 与 ask。只还原界面，假数据响应。 */
(function () {
'use strict';
const $ = id => document.getElementById(id);
const app = $('app');
const F = window.FAKE;
const PAGE = document.body.dataset.page; // 'index' | 'edit'
const DEFAULT_NAME = { owner: '主人（你）', invited: '阿青（受邀者）' };
const S = window.S = { role: 'owner', loginLayout: 1, pwLayout: 1, mode: 'login', screen: 'auth', busy: false };
const reduce = () => matchMedia('(prefers-reduced-motion:reduce)').matches;
const fire = n => document.dispatchEvent(new Event(n));

/* ---------- 小工具：提示、输入框 ---------- */
let tt;
window.toast = msg => { const t = $('toast'); t.textContent = msg; t.classList.add('show'); clearTimeout(tt); tt = setTimeout(() => t.classList.remove('show'), 1800); };
window.ask = (title, value) => new Promise(res => {
  const m = $('mask');
  if (!m) return res(null); // 分镜页没有对话框，ask 只在首页用
  const i = $('dlg-in'); $('dlg-t').textContent = title; i.value = value || ''; m.hidden = false; i.focus(); i.select();
  const done = v => { m.hidden = true; $('dlg').onsubmit = null; $('dlg-x').onclick = null; res(v); };
  $('dlg').onsubmit = e => { e.preventDefault(); const v = i.value.trim(); done(v || null); };
  $('dlg-x').onclick = () => done(null);
});

/* ---------- 宽度：窗口窄或点了“手机”都算手机宽度 ---------- */
const isNarrow = () => app.classList.contains('narrow');
window.isNarrow = isNarrow;
new ResizeObserver(() => {
  const n = app.clientWidth < 700;
  if (n === isNarrow()) return;
  app.classList.toggle('narrow', n);
  show(S.screen); fire('layoutchange');
}).observe(app);
const phoneBox = $('phone'), frame = $('frame');
const widthKey = 'sb-preview-width';
function setWidth(width) {
  document.body.classList.toggle('phone', width === 'phone');
  document.querySelectorAll('[data-width]').forEach(x => x.classList.toggle('on', x.dataset.width === width));
}
const fit = () => {
  const framed = document.body.classList.contains('phone') && innerWidth >= 500;
  const k = framed ? Math.min(1, (frame.clientWidth - 56) / 390, (frame.clientHeight - 56) / 844) : 1;
  phoneBox.style.setProperty('--k', k.toFixed(4));
};
window.scaleK = () => app.offsetWidth ? app.getBoundingClientRect().width / app.offsetWidth : 1;
new ResizeObserver(fit).observe(frame);
document.querySelectorAll('[data-width]').forEach(b => b.onclick = () => {
  setWidth(b.dataset.width); fit();
  try { sessionStorage.setItem(widthKey, b.dataset.width); } catch (e) { /* 存储不可用时只切换当前页 */ }
});
try { if (sessionStorage.getItem(widthKey) === 'phone') setWidth('phone'); } catch (e) { /* 默认跟随窗口宽度 */ }
app.classList.toggle('narrow', app.clientWidth < 700);
$('proto-t').onclick = () => { const o = $('proto').classList.toggle('open'); $('proto-t').setAttribute('aria-expanded', o); };

/* ---------- 会话与身份 ---------- */
const names = { ...DEFAULT_NAME };
function sessName(role) {
  const s = F.getSession();
  if (s && s.role === role && s.name) names[role] = s.name;
  return names[role];
}
function setRole(r, persist) {
  S.role = r;
  app.classList.toggle('role-owner', r === 'owner'); app.classList.toggle('role-invited', r === 'invited');
  const name = sessName(r);
  if (persist !== false) F.setSession({ role: r, name: name });
  const set = (id, v) => { const el = $(id); if (el) el.textContent = v; };
  set('av-ch', name[0]); set('mn-name', name); set('m-av-ch', name[0]); set('m-mn-name', name);
  const rt = r === 'owner' ? '主人：能新建、改起止秒数、归档' : '受邀者：只能看、试听、写意见';
  set('mn-role', rt); set('m-mn-role', r === 'owner' ? '主人（在手机上只看、试听、写意见）' : rt);
  document.querySelectorAll('[data-role]').forEach(x => x.classList.toggle('on', x.dataset.role === r));
  fire('rolechange');
}
window.setRole = setRole;
document.querySelectorAll('[data-role]').forEach(b => b.onclick = () => setRole(b.dataset.role));
window.me = () => sessName(S.role);

/* ---------- 页面切换（按页面分支） ---------- */
function off(id, v) { const el = $(id); if (el) el.classList.toggle('off', v); }
function show(name) {
  S.screen = name;
  const n = isNarrow();
  if (PAGE === 'index') {
    if (n) {
      const mn = name === 'auth' ? 'auth' : 'home'; // 手机没有查看全部页
      off('auth', true); off('home', true); off('allv', true);
      off('m-auth', mn !== 'auth'); off('m-home', mn !== 'home');
    } else {
      off('m-auth', true); off('m-home', true);
      off('auth', name !== 'auth'); off('home', name !== 'home'); off('allv', name !== 'allv');
    }
  } else {
    off('edit', n); off('m-edit', !n);
  }
}
window.show = show;

/* 双页 URL 保留：退出动效结束后才换页。 */
window.goTo = href => {
  if (reduce()) { location.href = href; return; }
  if (document.body.classList.contains('leave')) return;
  document.body.classList.remove('enter');
  document.body.classList.add('leave');
  setTimeout(() => { location.href = href; }, 300);
};
window.addEventListener('pageshow', () => { document.body.classList.remove('leave'); });

/* ---------- 登录页 / 设密码页（假会话） ---------- */
function setMode(m) {
  S.mode = m;
  const a = $('auth');
  if (!a) return;
  a.dataset.mode = m; a.dataset.layout = m === 'login' ? S.loginLayout : S.pwLayout;
  $('login-form').hidden = m !== 'login'; $('setpw-form').hidden = m !== 'setpw';
  const ma = $('m-auth'); ma.dataset.mode = m; ma.dataset.layout = a.dataset.layout;
  $('m-login').hidden = m !== 'login'; $('m-setpw').hidden = m !== 'setpw';
  document.querySelectorAll('[data-l]').forEach(b => b.classList.toggle('on', +b.dataset.l === +a.dataset.layout));
}
document.querySelectorAll('[data-l]').forEach(b => b.onclick = () => {
  if (S.mode === 'login') S.loginLayout = +b.dataset.l; else S.pwLayout = +b.dataset.l;
  setMode(S.mode);
});
function toAuth(m) {
  if (PAGE !== 'index') return;
  document.body.classList.remove('enter');
  $('menu').hidden = true; $('invite').hidden = true;
  const a = $('auth');
  a.classList.remove('leaving'); $('authcard').style.visibility = '';
  $('authcard').classList.remove('shrinking');
  ['login-form', 'setpw-form', 'm-login', 'm-setpw'].forEach(id => $(id).reset());
  $('pw-meter').className = 'meter'; $('m-pw-meter').className = 'meter';
  ['lg-err', 'pw-err', 'm-lg-err', 'm-pw-err'].forEach(id => { $(id).textContent = ''; });
  $('m-auth').classList.remove('leaving'); $('m-card').style.visibility = ''; $('m-auth').style.zIndex = '';
  setMode(m); show('auth');
}
window.toAuth = toAuth;
if (PAGE === 'index') {
  $('go-login').onclick = () => toAuth('login');
  $('go-setpw').onclick = () => toAuth('setpw');
  $('logout').onclick = () => { F.setSession(null); toAuth('login'); };

  $('pw-1').addEventListener('input', () => {
    const v = $('pw-1').value; let n = 0;
    if (v.length >= 8) n++; if (/[a-z]/.test(v) && /[A-Z]/.test(v)) n++; if (/\d/.test(v)) n++; if (/[^\w]/.test(v)) n++;
    $('pw-meter').className = 'meter' + (v ? ' l' + Math.max(1, n) : '');
  });
  $('login-form').onsubmit = e => {
    e.preventDefault();
    if (!$('lg-user').value.trim() || !$('lg-pass').value) { $('lg-err').textContent = '账号和密码都要填。'; return; }
    enter('owner');
  };
  $('setpw-form').onsubmit = e => {
    e.preventDefault();
    const name = $('pw-name').value.trim(), p1 = $('pw-1').value, p2 = $('pw-2').value, er = $('pw-err');
    if (!name) { er.textContent = '请填一个显示名，意见上会标出是谁写的。'; return; }
    if (p1.length < 8) { er.textContent = '密码至少 8 位。'; return; }
    if (p1 !== p2) { er.textContent = '两次输入的密码不一样。'; return; }
    F.setSession({ role: 'invited', name: name + '（受邀者）' });
    enter('invited');
  };

  /* ---------- 头像菜单与邀请链接（假链接） ---------- */
  $('avatar').onclick = e => { e.stopPropagation(); $('invite').hidden = true; $('menu').hidden = !$('menu').hidden; };
  document.addEventListener('click', e => { if (!e.target.closest('.avwrap')) { $('menu').hidden = true; $('invite').hidden = true; } });
  $('mk-invite').onclick = () => {
    const id = Array.from({ length: 12 }, () => 'abcdefghjkmnpqrstuvwxyz23456789'[Math.floor(Math.random() * 31)]).join('');
    $('inv-link').textContent = 'https://workbench.example.com/invite/' + id;
    $('menu').hidden = true; $('invite').hidden = false;
  };
  $('inv-copy').onclick = () => { try { navigator.clipboard.writeText($('inv-link').textContent); } catch (e) { /* 假数据阶段不强求剪贴板 */ } toast('已复制邀请链接'); };
  $('inv-close').onclick = () => { $('invite').hidden = true; };
  $('inv-open').onclick = () => toAuth('setpw');
  /* 演示按钮只在分镜页有意义，首页点了给提示 */
  $('demo-agent').onclick = () => toast('先打开一个剪辑');
  $('demo-resubmit').onclick = () => toast('先打开一个剪辑');
} else {
  /* 分镜页：控制条的「跳到」带参数回首页，首页消费后 replaceState 清掉 */
  $('go-login').onclick = () => { location.href = 'index.html?auth=login'; };
  $('go-setpw').onclick = () => { location.href = 'index.html?auth=setpw'; };
  const lo = $('logout');
  if (lo) lo.onclick = () => { F.setSession(null); location.href = 'index.html?auth=login'; };
}

/* ---------- 登录后：登录框缩成右上角头像，内容弹起 ---------- */
function enter(role) {
  if (S.busy) return;
  if (!F.getSession() || F.getSession().role !== role) F.setSession({ role: role, name: sessName(role) });
  const m = isNarrow(), p = m ? 'm-' : '';
  const home = $(p + 'home'), auth = $(p + 'auth'), card = m ? $('m-card') : $('authcard'), av = $(p + 'avatar');
  setRole(role);
  if (window.renderHome) window.renderHome(true);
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

/* ---------- 初始状态 ---------- */
(function init() {
  const s = F.getSession();
  if (PAGE === 'index') {
    const qp = new URLSearchParams(location.search);
    const want = qp.get('auth');
    if (want) history.replaceState(null, '', 'index.html');
    if (s) setRole(s.role, false);
    if (want === 'login' || want === 'setpw') { F.setSession(null); toAuth(want); }
    else if (s) { show('home'); document.body.classList.add('enter'); }
    else { setRole('owner', false); toAuth('login'); }
  } else {
    if (!s) { location.replace('index.html'); return; }
    setRole(s.role, false);
    show('edit');
  }
})();
})();
