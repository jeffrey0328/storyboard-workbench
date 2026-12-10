/* 外壳与共用界面逻辑（移植自原型 app.js）：控制条、宽度与手机框、会话与身份、
   页面分支 show()、登录进场动画、头像菜单与邀请、toast 与 ask。 */
(function () {
'use strict';
const $ = id => document.getElementById(id);
const app = $('app');
const F = window.FAKE;
const API = window.SBW;
const { offline } = API;
const PAGE = document.body.dataset.page; // 'index' | 'edit'
const DEFAULT_NAME = { owner: '主人（你）', invited: '阿青（受邀者）' };
const S = window.S = { role: null, loginLayout: 1, pwLayout: 1, mode: 'login', screen: 'loading', busy: false };
let user = null;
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

/* ---------- 宽度由窗口决定；仅离线演示可强制使用手机框 ---------- */
const isNarrow = () => app.classList.contains('narrow');
window.isNarrow = isNarrow;
new ResizeObserver(() => {
  const n = app.clientWidth < 700;
  if (n === isNarrow()) return;
  app.classList.toggle('narrow', n);
  show(S.screen); fire('layoutchange');
}).observe(app);
window.scaleK = () => app.offsetWidth ? app.getBoundingClientRect().width / app.offsetWidth : 1;
if (offline) {
  const phoneBox = $('phone'), frame = $('frame'), preview = $('proto'), toggle = $('proto-t');
  const widthKey = 'sb-preview-width';
  const widthButtons = preview.querySelectorAll('[data-width]');
  const setWidth = width => {
    document.body.classList.toggle('phone', width === 'phone');
    widthButtons.forEach(button => button.classList.toggle('on', button.dataset.width === width));
  };
  const fit = () => {
    const framed = document.body.classList.contains('phone') && innerWidth >= 500;
    const scale = framed ? Math.min(1, (frame.clientWidth - 56) / 390, (frame.clientHeight - 56) / 844) : 1;
    phoneBox.style.setProperty('--k', scale.toFixed(4));
  };
  try { if (sessionStorage.getItem(widthKey) === 'phone') setWidth('phone'); } catch (e) { /* 默认跟随窗口宽度 */ }
  new ResizeObserver(fit).observe(frame);
  widthButtons.forEach(button => button.onclick = () => {
    setWidth(button.dataset.width); fit();
    try { sessionStorage.setItem(widthKey, button.dataset.width); } catch (e) { /* 只切换当前页 */ }
  });
  toggle.onclick = () => toggle.setAttribute('aria-expanded', preview.classList.toggle('open'));
  preview.hidden = false;
}
app.classList.toggle('narrow', app.clientWidth < 700);

/* ---------- 会话与身份 ---------- */
const names = { ...DEFAULT_NAME };
function sessName(role) {
  if (!offline) return user?.name || '';
  const s = F.getSession();
  if (s && s.role === role && s.name) names[role] = s.name;
  return names[role];
}
function setRole(r, persist) {
  S.role = r;
  app.classList.toggle('role-owner', r === 'owner'); app.classList.toggle('role-invited', r === 'invited');
  const name = sessName(r);
  if (offline && persist !== false) F.setSession({ role: r, name: name });
  const set = (id, v) => { const el = $(id); if (el) el.textContent = v; };
  set('mn-name', name); set('m-mn-name', name);
  syncAvatar();
  const rt = r === 'owner' ? '主人：能新建、改起止秒数、归档' : '受邀者：只能看、试听、写意见';
  set('mn-role', rt); set('m-mn-role', r === 'owner' ? '主人（在手机上只看、试听、写意见）' : rt);
  document.querySelectorAll('[data-role]').forEach(x => x.classList.toggle('on', x.dataset.role === r));
  fire('rolechange');
}
if (offline) {
  window.setRole = setRole;
  document.querySelectorAll('[data-role]').forEach(b => b.onclick = () => setRole(b.dataset.role));
} else {
  app.classList.remove('role-owner');
}
window.me = () => sessName(S.role);
/* 全局头像（任务 439）：有头像显示图片（带时间戳防旧缓存），没有显示名字首字。
   bumpAvatar 在上传成功后更新账号里的头像标记并换时间戳；userRef 给设置页头像预览用。 */
let avStamp = 0;
window.avatarStamp = () => (avStamp ||= Date.now());
window.bumpAvatar = avatar => {
  if (avatar !== undefined && user) user.avatar = avatar || null;
  avStamp = Date.now();
  syncAvatar();
};
window.userRef = () => user;
function syncAvatar() {
  const has = !offline && user && user.avatar && user.user_id != null;
  const src = has ? API.avatarUrl(user.user_id, window.avatarStamp()) : '';
  const name = sessName(S.role) || '';
  ['av-ch', 'm-av-ch'].forEach(id => {
    const el = $(id); if (!el) return;
    if (has) el.innerHTML = '<img src="' + src + '" alt="">';
    else el.textContent = name ? name[0] : '';
  });
}
/* 设置页改名成功后：更新当前用户名，头像和菜单里的名字跟着改 */
window.renameUser = name => {
  if (!offline && user) user = { ...user, name };
  setRole(S.role, false);
};

/* ---------- 页面切换（按页面分支） ---------- */
function off(id, v) { const el = $(id); if (el) el.classList.toggle('off', v); }
function show(name) {
  S.screen = name;
  const n = isNarrow();
  if (PAGE === 'index') {
    if (n) {
      off('auth', true); off('home', true); off('allv', true); off('settings', true);
      off('m-auth', name !== 'auth'); off('m-home', name !== 'home' && name !== 'allv');
      off('m-settings', name !== 'settings');
    } else {
      off('m-auth', true); off('m-home', true); off('m-settings', true);
      off('auth', name !== 'auth'); off('home', name !== 'home'); off('allv', name !== 'allv');
      off('settings', name !== 'settings');
    }
  } else {
    off('edit', name !== 'edit' || n); off('m-edit', name !== 'edit' || !n);
  }
  $('page-status').hidden = name !== 'loading';
}
window.show = show;

/* ---------- 设置页：从头像菜单进入；账号自助的保存逻辑在 home.js ---------- */
function openSettings() {
  if (PAGE !== 'index') return;
  const name = sessName(S.role);
  ['st-who', 'm-st-who'].forEach(id => { const el = $(id); if (el) el.textContent = '当前身份：' + name; });
  ['st-name', 'm-st-name'].forEach(id => { const el = $(id); if (el) el.value = name; });
  ['st-name-err', 'm-st-name-err', 'st-pw-err', 'm-st-pw-err'].forEach(id => { const el = $(id); if (el) el.textContent = ''; });
  ['st-pw-old', 'm-st-pw-old', 'st-pw-new', 'm-st-pw-new'].forEach(id => { const el = $(id); if (el) el.value = ''; });
  $('menu').hidden = true;
  show('settings');
  const s = $(isNarrow() ? 'm-settings' : 'settings');
  s.classList.add('entering'); setTimeout(() => s.classList.remove('entering'), 520);
  const body = s.querySelector('.setbody,.m-setbody'); if (body) body.scrollTop = 0;
}
function closeSettings() {
  if (PAGE !== 'index') return;
  show('home');
}
window.openSettings = openSettings;
window.closeSettings = closeSettings;

function pageStatus(message, { retry = false, back = false, title = '' } = {}) {
  $('page-message').textContent = message;
  $('page-retry').hidden = !retry;
  $('page-back').hidden = !back;
  const heading = $('page-title');
  if (heading) { heading.hidden = !title; heading.textContent = title; }
  show('loading');
}
$('page-retry').onclick = () => location.reload();

/* 双页 URL 保留：退出动效结束后才换页。 */
window.goTo = href => {
  if (reduce()) { location.href = href; return; }
  if (document.body.classList.contains('leave')) return;
  document.body.classList.remove('enter');
  document.body.classList.add('leave');
  setTimeout(() => { location.href = href; }, 300);
};
window.addEventListener('pageshow', () => { document.body.classList.remove('leave'); });

/* ---------- 登录页 / 设密码页 ---------- */
function setMode(m) {
  S.mode = m;
  const a = $('auth');
  if (!a) return;
  a.dataset.mode = m; a.dataset.layout = m === 'setpw' ? S.pwLayout : S.loginLayout;
  $('login-form').hidden = m !== 'login'; $('register-form').hidden = m !== 'register'; $('setpw-form').hidden = m !== 'setpw';
  const ma = $('m-auth'); ma.dataset.mode = m; ma.dataset.layout = a.dataset.layout;
  $('m-login-form').hidden = m !== 'login'; $('m-register-form').hidden = m !== 'register'; $('m-setpw').hidden = m !== 'setpw';
  document.querySelectorAll('[data-l]').forEach(b => b.classList.toggle('on', +b.dataset.l === +a.dataset.layout));
}
document.querySelectorAll('[data-l]').forEach(b => b.onclick = () => {
  if (S.mode === 'setpw') S.pwLayout = +b.dataset.l; else S.loginLayout = +b.dataset.l;
  setMode(S.mode);
});
function toAuth(m) {
  if (PAGE !== 'index') return;
  document.body.classList.remove('enter');
  $('menu').hidden = true; $('invite').hidden = true;
  const a = $('auth');
  a.classList.remove('leaving'); $('authcard').style.visibility = '';
  $('authcard').classList.remove('shrinking');
  ['login-form', 'register-form', 'setpw-form', 'm-login-form', 'm-register-form', 'm-setpw'].forEach(id => $(id).reset());
  if (offline) {
    for (const p of ['', 'm-']) {
      $(p + 'lg-user').value = 'owner';
      $(p + 'lg-pass').value = '123456';
      $(p + 'pw-name').value = '阿青';
    }
  }
  $('pw-meter').className = 'meter'; $('m-pw-meter').className = 'meter';
  $('rg-meter').className = 'meter'; $('m-rg-meter').className = 'meter';
  ['lg-err', 'pw-err', 'rg-err', 'm-lg-err', 'm-pw-err', 'm-rg-err'].forEach(id => { $(id).textContent = ''; });
  $('m-auth').classList.remove('leaving'); $('m-card').style.visibility = ''; $('m-auth').style.zIndex = '';
  setMode(m); show('auth');
}
window.toAuth = toAuth;
const query = new URLSearchParams(location.search);
let inviteToken = null;

function editLink(id) {
  if (!id || id.length > 64 || !/^[a-z0-9]/.test(id) || /[^a-z0-9-]/.test(id)) return null;
  return '/edit.html?edit=' + id;
}

function loginForEdit() {
  const id = query.get('edit');
  location.replace(editLink(id) ? '/index.html?open_edit=' + id : '/index.html');
}

async function openHome(animate) {
  try {
    await window.loadServerHome();
    if (animate) enter(user.role);
    else {
      setRole(user.role, false);
      show('home');
      document.body.classList.add('enter');
    }
  } catch (error) {
    if (error.status === 401) toAuth('login');
    else pageStatus('无法读取剪辑列表：' + error.message, { retry: true });
  }
}

window.authenticate = async (mode, name, password) => {
  if (offline) {
    if (mode === 'setpw') F.setSession({ role: 'invited', name: name + '（受邀者）' });
    if (mode === 'register') F.setSession({ role: 'owner', name: name });
    enter(mode === 'setpw' ? 'invited' : 'owner');
    return;
  }
  if (mode === 'setpw' && !inviteToken) throw new Error('请先打开有效的邀请链接。');
  const result = mode === 'setpw' ? await API.redeem(inviteToken, name, password)
    : mode === 'register' ? await API.register(name, password)
    : await API.login(name, password);
  user = result.user;
  syncInstallMenu();
  if (mode === 'setpw') {
    const url = new URL(location.href);
    url.searchParams.delete('invite');
    history.replaceState(null, '', url);
    inviteToken = null;
  } else if (mode === 'login') {
    const destination = editLink(query.get('open_edit'));
    if (destination) { location.replace(destination); return; }
  }
  await openHome(true);
};

if (PAGE === 'index') {
  if (offline) {
    $('go-login').onclick = () => toAuth('login');
    $('go-setpw').onclick = () => toAuth('setpw');
    $('inv-open').onclick = () => toAuth('setpw');
    $('demo-agent').onclick = $('demo-resubmit').onclick = () => toast('先打开一个剪辑');
  }
  $('to-register').onclick = $('m-to-register').onclick = () => setMode('register');
  $('rg-back').onclick = $('m-rg-back').onclick = () => setMode('login');
  let loggingOut = false;
  $('logout').onclick = $('m-logout').onclick = async () => {
    if (offline) {
      F.setSession(null); $('m-menu').hidden = true; toAuth('login');
      return;
    }
    if (loggingOut || S.busy) return;
    loggingOut = true;
    try {
      await API.logout();
      location.replace('/index.html');
    } catch (error) {
      toast(error.message);
      loggingOut = false;
    }
  };

  /* ---------- 头像菜单与邀请链接 ---------- */
  $('avatar').onclick = e => { e.stopPropagation(); $('invite').hidden = true; $('menu').hidden = !$('menu').hidden; };
  document.addEventListener('click', e => { if (!e.target.closest('.avwrap')) { $('menu').hidden = true; $('invite').hidden = true; } });
  $('mn-settings').onclick = () => { $('menu').hidden = true; openSettings(); };
  $('m-mn-settings').onclick = () => { $('m-menu').hidden = true; openSettings(); };
  $('set-back').onclick = closeSettings;
  $('m-set-back').onclick = closeSettings;
  const inviteButton = $('mk-invite'), link = $('inv-link');
  inviteButton.onclick = async () => {
    if (inviteButton.disabled || S.role !== 'owner') return;
    inviteButton.disabled = true;
    try {
      if (offline) {
        const id = Array.from({ length: 12 }, () => 'abcdefghjkmnpqrstuvwxyz23456789'[Math.floor(Math.random() * 31)]).join('');
        link.textContent = 'https://workbench.example.com/invite/' + id;
      } else {
        const { token } = await API.createInvite();
        const url = new URL('/index.html', location.origin);
        url.searchParams.set('invite', token);
        link.textContent = url.href;
      }
      $('menu').hidden = true; $('invite').hidden = false;
    } catch (error) {
      toast(error.message);
    } finally {
      inviteButton.disabled = false;
    }
  };
  $('inv-copy').onclick = async () => {
    try {
      await navigator.clipboard.writeText(link.textContent);
      toast('已复制邀请链接');
    } catch (error) {
      if (offline) { toast('已复制邀请链接'); return; }
      link.focus();
      const range = document.createRange();
      range.selectNodeContents(link);
      const selection = getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      toast('无法自动复制，链接已选中，请手动复制。');
    }
  };
  $('inv-close').onclick = () => { $('invite').hidden = true; };
} else if (offline) {
  /* 分镜页：控制条的「跳到」带参数回首页，首页消费后 replaceState 清掉 */
  $('go-login').onclick = () => { location.href = 'index.html?auth=login'; };
  $('go-setpw').onclick = () => { location.href = 'index.html?auth=setpw'; };
  const lo = $('logout');
  if (lo) lo.onclick = () => { F.setSession(null); location.href = 'index.html?auth=login'; };
}

/* ---------- 应用安装、service worker 与离线提示（任务 409） ---------- */
const iosTouch = /iphone|ipad|ipod/i.test(navigator.userAgent);
const runningStandalone = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
let deferredPrompt = null;
const canInstall = () => !!deferredPrompt || (iosTouch && !runningStandalone);

/* 头像只在已登录或浏览器可安装时出现；未登录时菜单里只留安装入口，账号相关的项先藏起来。
   iOS 不弹安装提示，菜单项改成「添加到主屏幕」引导。 */
function syncInstallMenu() {
  const signed = offline || !!user;
  const installable = canInstall();
  const av = $('avwrap'), mav = $('m-avatar');
  if (av) av.hidden = !(signed || installable);
  if (mav) mav.hidden = !(signed || installable);
  [['mn-install', installable], ['m-mn-install', installable]].forEach(pair => {
    const el = $(pair[0]);
    if (el) el.hidden = !pair[1];
  });
  if (iosTouch && !runningStandalone && !deferredPrompt) {
    [['mn-install'], ['m-mn-install']].forEach(pair => {
      const el = $(pair[0]);
      if (el) el.textContent = '添加到主屏幕';
    });
  }
  [['mn-settings', signed], ['mk-invite', signed], ['logout', signed]].forEach(pair => {
    const el = $(pair[0]);
    if (el) el.hidden = !pair[1];
  });
  const menu = $('menu');
  if (menu) {
    const who = menu.querySelector('.who');
    if (who) who.hidden = !signed;
  }
  ['m-mn-name', 'm-mn-role', 'm-mn-settings', 'm-mk-invite', 'm-logout'].forEach(id => {
    const el = $(id);
    if (el) el.hidden = !signed;
  });
}

function startInstall() {
  if (deferredPrompt) {
    const event = deferredPrompt;
    event.prompt();
    event.userChoice.then(choice => {
      if (choice && choice.outcome === 'accepted') toast('工作台正在装进系统，以后的更新会自动完成。');
      deferredPrompt = null;
      syncInstallMenu();
    }).catch(() => {});
    return;
  }
  if (iosTouch && !runningStandalone) toast('点浏览器底部的「分享」按钮，选「添加到主屏幕」。');
}
const mnInstall = $('mn-install'), mMInstall = $('m-mn-install');
if (mnInstall) mnInstall.onclick = () => { $('menu').hidden = true; startInstall(); };
if (mMInstall) mMInstall.onclick = () => { $('m-menu').hidden = true; startInstall(); };
addEventListener('beforeinstallprompt', event => {
  event.preventDefault();
  deferredPrompt = event;
  syncInstallMenu();
});
addEventListener('appinstalled', () => { deferredPrompt = null; syncInstallMenu(); });

/* 断网时显示离线提示条；外壳由 service worker 缓存，应用不白屏。
   离线回看（任务 410，决策 T13）：断网只读已缓存的剪辑，写操作统一由 netGuard
   拦下提示需联网；网络状态变化发 netchange，首页/分镜页跟着刷新。 */
window.isOfflineNet = () => !offline && !navigator.onLine;
window.netGuard = () => {
  if (!window.isOfflineNet()) return true;
  window.toast('离线中：这一步需要联网，恢复网络后再试');
  return false;
};
function syncOfflineBar() {
  let bar = $('offline-bar');
  if (!bar) {
    bar = document.createElement('div');
    bar.id = 'offline-bar';
    bar.className = 'offline-bar';
    bar.textContent = '离线：当前没有网络，正在显示已缓存的内容。';
    document.body.appendChild(bar);
  }
  bar.hidden = navigator.onLine;
}
function netChange() { syncOfflineBar(); fire('netchange'); }
addEventListener('offline', netChange);
addEventListener('online', netChange);
syncOfflineBar();

/* 只有线上页面注册 service worker；file:// 离线演示不注册、不受影响。 */
if (!offline && location.protocol.startsWith('http') && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => { /* 注册失败不影响页面使用 */ });
  /* 缓存管理数据接口（供任务 29 的设置页）：列表/用量/上限、保留、清单条、清全部。
     全部是本机操作，离线也能用；数据由 service worker 的账本给出。 */
  const swCall = msg => navigator.serviceWorker.ready.then(reg => new Promise((resolve, reject) => {
    const worker = reg.active || navigator.serviceWorker.controller;
    if (!worker) { reject(new Error('缓存服务尚未就绪，请稍后再试。')); return; }
    const channel = new MessageChannel();
    channel.port1.onmessage = e => {
      const data = e.data || {};
      if (data.ok) resolve(data.data);
      else reject(new Error(data.error || '缓存操作失败，请重试。'));
    };
    worker.postMessage(msg, [channel.port2]);
  }));
  API.cache = {
    list: () => swCall({ type: 'sbw-cache', action: 'list' }),
    pin: (id, pinned = true) => swCall({ type: 'sbw-cache', action: 'pin', id, pinned }),
    clear: id => swCall({ type: 'sbw-cache', action: 'clear', id }),
    clearAll: () => swCall({ type: 'sbw-cache', action: 'clearAll' }),
    setCap: cap => swCall({ type: 'sbw-cache', action: 'cap', cap }),
  };
}
syncInstallMenu();

/* ---------- 登录后：登录框缩成右上角头像，内容弹起 ---------- */
function enter(role) {
  if (S.busy) return;
  const m = isNarrow(), p = m ? 'm-' : '';
  const home = $(p + 'home'), auth = $(p + 'auth'), card = m ? $('m-card') : $('authcard'), av = $(p + 'avatar');
  setRole(role);
  if (window.renderHome) window.renderHome(true);
  if (reduce()) { show('home'); home.classList.remove('pre', 'in'); return; }
  S.busy = true;
  const r = card.getBoundingClientRect();
  const clone = card.cloneNode(true); clone.removeAttribute('id'); clone.classList.add('shrink', 'shrinking');
  clone.inert = true;
  clone.setAttribute('aria-hidden', 'true');
  if (!offline) clone.querySelectorAll('input[type=password]').forEach(input => { input.value = ''; });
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
async function initServer() {
  pageStatus('正在检查登录状态…');
  try {
    try {
      ({ user } = await API.me());
    } catch (error) {
      if (error.status !== 401) throw error;
    }
    syncInstallMenu();
    if (PAGE === 'index' && query.has('invite')) {
      pageStatus('正在验证邀请链接…');
      const token = query.get('invite');
      if (!token) { pageStatus('邀请链接不存在。', { back: true }); return; }
      try {
        await API.invite(token);
      } catch (error) {
        pageStatus(error.message, { retry: ![404, 410].includes(error.status), back: true });
        return;
      }
      inviteToken = token;
      toAuth('setpw');
    } else if (!user) {
      if (PAGE === 'edit') loginForEdit();
      else toAuth('login');
    } else if (PAGE === 'index') {
      const destination = editLink(query.get('open_edit'));
      if (destination) { location.replace(destination); return; }
      pageStatus('正在读取剪辑列表…');
      await openHome(false);
    } else {
      pageStatus('正在读取分镜…');
      const id = query.get('edit');
      if (!id) { pageStatus('没有指定剪辑，请从首页打开。', { back: true }); return; }
      const record = await API.getEdit(id);
      if (record.archived) { pageStatus('这条剪辑已归档。', { back: true, title: record.title }); return; }
      if (!record.edit?.shots?.length) {
        pageStatus(record.status === '规划中' ? '这条剪辑还在规划中，暂时没有镜头。' : '这条剪辑还没有镜头。', { back: true, title: record.title });
        return;
      }
      window.serverEdit = record;
      setRole(user.role, false);
      await API.loadEditPage();
      show('edit');
      window.initEdit();
    }
  } catch (error) {
    if (PAGE === 'edit' && error.status === 401) loginForEdit();
    else pageStatus(error.message, { retry: error.status !== 404, back: PAGE === 'edit' });
  }
}

if (!offline) document.addEventListener('DOMContentLoaded', initServer);
else (function initOffline() {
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
