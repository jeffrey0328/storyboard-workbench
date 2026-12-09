/* 分镜页主体（原 edit.js + play.js 合并移植）：真实数据装载、E 状态、边界/撤销、
   时间线渲染、审阅条、真实视频播放时钟。离线演示可以用静音音轨兜底。 */
(function () {
'use strict';
const F = window.FAKE;
const API = window.SBW;
const { offline } = API;
if (offline && !F.getSession()) return; // 无会话已由 ui.js 跳回首页
const record = offline ? EDIT_PICK : window.serverEdit;
const id = record?.id;
const base = offline ? EDIT_BASE : API.mediaBase(id);
const SRC = !offline ? record.edit : EDIT_NEW ? {
  D: 60, SFX: {}, sfx: [], cards: [], cuts: [], subs: [],
  shots: [{ id: 1, s: 0, e: 6, title: '（等智能体补上）', form: '口播', sub: '', why: '' }]
} : window.EDIT;
if (!SRC) return;
const $ = id => document.getElementById(id);
const app = $('app');
const D = SRC.D, MIN = 0.5;
const r1 = x => Math.round(x * 10) / 10;
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const pct = t => (t / D * 100) + '%';
const copy = o => JSON.parse(JSON.stringify(o));
const desktopOwner = () => window.S.role === 'owner' && !app.classList.contains('narrow');

/* ---------- E 状态：真实数据 + sb-meta 覆盖 ---------- */
const meta = offline ? F.metaFor(id) : {};
const ratio = String(SRC.ratio || '').split(':').map(Number);
const E = window.E = {
  edit: { id, title: meta.title || record.title || SRC.title, ratio: ratio[0] > 0 && ratio[1] > 0 ? ratio[0] / ratio[1] : 16 / 9 },
  shots: copy(SRC.shots), notes: offline ? F.notesSeed() : Object.create(null),
  status: meta.status || record.status || (offline && EDIT_NEW ? '规划中' : ''),
  sel: 0, open: null, draft: Object.create(null), D, SFX: SRC.SFX || {}
};
E.frame = name => offline ? base + 'frames/' + name + '.jpg' : API.frame(base, name);
document.title = E.edit.title + ' · 分镜工作台';
E.sfxList = () => SRC.sfx || []; // 供 cards.js / medit.js 取音效点位与轨道数据
E.sfxArr = E.sfxList;
E.cards = () => SRC.cards || [];
E.subs = () => SRC.subs || [];
E.cuts = () => SRC.cuts || [];
function shotSecond(t) {
  return offline || Number.isInteger(t) ? t.toFixed(1) : String(t);
}
E.timeRange = shot => shotSecond(shot.s) + '–' + shotSecond(shot.e) + ' 秒';

/* ---------- 真实音效（沿用现有 play 机制） ---------- */
const audios = {};
window.playSfx = k => {
  if (!['card', 'tick', 'whoosh'].includes(k)) return;
  const a = (audios[k] ||= new Audio('sfx/' + k + '.wav'));
  a.currentTime = 0;
  const p = a.play(); if (p && p.catch) p.catch(() => {});
};
document.addEventListener('click', e => {
  const b = e.target.closest('.sfx'); if (b) window.playSfx(b.dataset.k);
  const img = e.target.closest('.frames img'); if (img) E.seek(+img.dataset.t);
});

/* ---------- 真实视频与播放时钟 ---------- */
const v = $('v');
let fallback = false;
function useSilentMedia() {
  if (fallback) return;
  fallback = true; // 素材不在（或没接后台）：换静音音轨，时钟与播放键照常用
  v.src = F.silentWav(D);
  v.load();
}
const videoError = $('video-error');
function showVideoError() {
  videoError.hidden = false;
  $('vplay').hidden = $('m-vplay').hidden = true;
}
v.addEventListener('error', offline ? useSilentMedia : showVideoError);
const videoPath = offline ? SRC.video : (typeof SRC.video === 'string' ? API.mediaPath(SRC.video) : '');
if (videoPath) v.src = base + videoPath;
else if (offline) useSilentMedia();
else showVideoError();
v.addEventListener('loadedmetadata', () => {
  if (fallback) return;
  if (v.videoWidth && v.videoHeight) {
    E.edit.ratio = v.videoWidth / v.videoHeight; // 写回比例供 split.js 用（决定 6）
    app.style.setProperty('--vr', E.edit.ratio);
    if (window.syncSplit) window.syncSplit();
  }
});
v.addEventListener('play', () => { $('vplay').textContent = '❚❚'; const m = $('m-vplay'); if (m) m.textContent = '❚❚'; });
v.addEventListener('pause', () => { $('vplay').textContent = '▶'; const m = $('m-vplay'); if (m) m.textContent = '▶'; });
window.tv = () => (isFinite(v.currentTime) ? v.currentTime : 0);
E.seek = t => { v.currentTime = clamp(t, 0, D - 0.01); };
// Land just inside the shot so timestamp rounding cannot highlight the previous one.
E.seekShot = shot => E.seek(shot.s + Math.min(0.001, (shot.e - shot.s) / 2));
E.toggle = () => { try { const p = v.paused ? v.play() : v.pause(); if (p && p.catch) p.catch(() => {}); } catch (err) { /* 无音轨也不崩 */ } };
$('vplay').onclick = E.toggle;
app.style.setProperty('--vr', E.edit.ratio);

/* ---------- 离线原型：修改与撤销 ---------- */
if (offline) {
  const undoStack = [];
  $('shots').insertAdjacentHTML('beforebegin', '<div class="lhead own"><button class="ghost" id="undo" disabled>↶ 撤销</button><span class="sub" id="saved">改起止秒数在下面的卡片里做；改动自动保存，撤销只在打开期间有效</span></div>');
  function commit(msg) {
    $('undo').disabled = !undoStack.length;
    $('saved').textContent = msg + '（已自动保存，还能撤销 ' + undoStack.length + ' 步）';
    E.render();
  }
  E.boundaryRange = i => [E.shots[i - 1].s + MIN, i < E.shots.length ? E.shots[i].e - MIN : D];
  E.setBoundary = (i, t) => {
    const [a, b] = E.boundaryRange(i);
    if (t < a - 1e-6 || t > b + 1e-6 || isNaN(t)) return false;
    if (r1(t) === E.shots[i - 1].e && (i >= E.shots.length || r1(t) === E.shots[i].s)) return true;
    undoStack.push(copy(E.shots));
    t = r1(t); E.shots[i - 1].e = t; if (i < E.shots.length) E.shots[i].s = t;
    commit('已改时间'); return true;
  };
  E.undo = () => { if (!undoStack.length) return; E.shots = undoStack.pop(); commit('已撤销上一步'); };
  $('undo').onclick = E.undo;
  document.addEventListener('keydown', e => {
    if (window.S.screen === 'edit' && (e.ctrlKey || e.metaKey) && e.key === 'z' && desktopOwner()) {
      e.preventDefault(); E.undo();
    }
  });
}

/* ---------- 时间线（真实数据，五条轨道 + 刻度） ---------- */
function block(parent, cls, s, e, text, fn) {
  const b = document.createElement(fn ? 'button' : 'div'); b.className = 'blk ' + cls;
  b.style.left = pct(s); b.style.width = pct(e - s); b.textContent = text; b.title = text; if (fn) b.onclick = fn;
  parent.appendChild(b); return b;
}
function renderTracks() {
  ['ruler', 't-shots', 't-cards', 't-sfx', 't-cuts', 't-subs'].forEach(id => { $(id).innerHTML = ''; });
  for (let t = 0; t <= D; t += 5) { const d = document.createElement('div'); d.className = 'tick'; d.style.left = pct(t); d.textContent = t + 's'; $('ruler').appendChild(d); }
  E.shots.forEach((s, i) => {
    // 点块跳时间；「卡片跟随」勾着时列表同步定位（播放推进仍由 tick 决定）
    const b = block($('t-shots'), (s.pip || /画中画/.test(s.form) ? 'pip' : 'speak'), s.s, s.e, (i + 1) + ' ' + s.title,
      () => { E.seekShot(s); if ($('follow').checked) window.revealShot(s.id); });
    b.title = '镜头 ' + (i + 1) + ' · ' + s.s + '–' + s.e + ' 秒（点一下跳到这里）';
  });
  E.cards().forEach(c => block($('t-cards'), 'card', c.s, c.e, c.t, () => E.seek(c.s)));
  E.subs().forEach(c => block($('t-subs'), 'sub', c[0], c[1], c[2], () => E.seek(c[0])));
  E.sfxList().forEach(x => {
    const b = document.createElement('button'); b.className = 'mk'; b.style.left = pct(x.t); b.textContent = '▶';
    b.title = x.t + ' 秒 · ' + (E.SFX[x.k] || x.k) + '（点击试听）'; b.onclick = () => window.playSfx(x.k); $('t-sfx').appendChild(b);
  });
  E.cuts().forEach(c => {
    const b = document.createElement('div'); b.className = 'cut'; b.style.left = pct(c.t); b.style.width = pct(c.d); b.title = c.t + ' 秒 · ' + c.l;
    $('t-cuts').appendChild(b);
  });
  ['t-shots', 't-cards', 't-sfx', 't-cuts', 't-subs'].forEach(id => { const h = document.createElement('div'); h.className = 'head'; h.dataset.head = '1'; $(id).appendChild(h); });
}
E.render = () => {
  if (window.isNarrow()) { if (window.renderMEdit) window.renderMEdit(); }
  else { renderTracks(); if (window.renderCards) window.renderCards(); }
  if (window.ShotSheet) window.ShotSheet.render();
};

/* ---------- 返回首页 ---------- */
function goBack() {
  try { sessionStorage.setItem('sb-return-edit', id); } catch (e) { /* 无存储时仍可回首页 */ }
  window.goTo('index.html');
}
$('back').onclick = $('m-back').onclick = goBack;

/* ---------- 提交审阅条 ---------- */
const reviewBar = $('rbar');
let asking = false;
let reviewPending = false;
let reviewNeedsRefresh = false;
let reviewVersion = 0;
let statusRead = null;
let statusReadFailed = false;
let statusTimer = null;

/* ---------- 当前身份对这条剪辑的级别（任务 438） ----------
   主人恒为可审阅；受邀者后台没有「我的级别」查询接口，用一次无副作用的探测判断：
   意见写权限门先于一切参数校验——可查看成员被 403「这条剪辑你只能查看」拦下，
   可审阅成员才走到镜头校验，用不存在的镜头编号（-1）拿到 400，探测不写任何数据。
   探测完成之前，受邀者一律按可查看处理（新授予本来就默认可查看）。 */
const memberAccess = window.memberAccess = { canReview: false };
function afterLevelKnown() {
  renderStatus();
  if (window.ShotSheet) { window.ShotSheet.invalidate(); window.ShotSheet.render(); }
}
if (!offline && window.S.role === 'invited') {
  API.saveComment(id, -1, '', false).then(
    () => { memberAccess.canReview = true; afterLevelKnown(); },
    error => { memberAccess.canReview = error.status === 400; afterLevelKnown(); }
  );
}
function setDemoStatus(s, msg) {
  E.status = s; F.setMeta(id, { status: s }); asking = false;
  renderStatus(); window.toast(msg);
}
function updateReviewStatus(status) {
  if (status === E.status) return;
  E.status = status;
  asking = false;
  renderStatus();
}
function syncReviewButtons() {
  reviewBar.querySelectorAll('button').forEach(button => {
    button.disabled = reviewPending || reviewNeedsRefresh;
  });
}
function refreshReviewStatus() {
  if (statusTimer === null || reviewPending || statusRead) return;
  const version = reviewVersion;
  statusRead = API.getEdit(id).then(({ status }) => {
    if (statusTimer === null || version !== reviewVersion) return;
    statusReadFailed = false;
    const needsUnlock = reviewNeedsRefresh;
    reviewNeedsRefresh = false;
    if (status !== E.status) updateReviewStatus(status);
    else if (needsUnlock) syncReviewButtons();
  }).catch(() => {
    if (statusTimer === null || version !== reviewVersion || statusReadFailed) return;
    statusReadFailed = true;
    window.toast('审阅状态读取失败，稍后会自动重试。');
  }).finally(() => { statusRead = null; });
}
async function submitReview(action) {
  if (!desktopOwner() || E.status !== '待审阅' || reviewPending || reviewNeedsRefresh) return;
  if (!window.netGuard()) return; // 离线只读：通过/要求修改需要联网
  const approved = action === 'approve';
  const decidedStatus = approved ? '已通过' : '返工中';
  const message = approved ? '已通过，剪辑变成“已通过”' : '已要求修改，剪辑变成“返工中”，退回重剪';
  if (offline) return setDemoStatus(decidedStatus, message);
  reviewPending = true;
  reviewVersion++; // 写入前发出的读取不能覆盖本次决定。
  syncReviewButtons();
  try {
    const { status } = await API.reviewEdit(id, action);
    if (statusTimer === null) return;
    updateReviewStatus(status);
    if (status === decidedStatus) window.toast(message);
  } catch (error) {
    if (statusTimer === null) return;
    reviewNeedsRefresh = true;
    window.toast('审阅提交失败：' + error.message);
  } finally {
    reviewPending = false;
    syncReviewButtons();
    if (reviewNeedsRefresh) {
      await statusRead; // 等旧读取收尾，再核对服务器状态。
      refreshReviewStatus();
    }
  }
}
function renderStatus() {
  const st = E.status, chip = $('ed-status');
  chip.textContent = st; chip.className = 'st s-' + st;
  if (window.mStatus) window.mStatus();
  reviewBar.classList.toggle('quiet', st !== '待审阅');
  /* 审阅条按级别出现（任务 438）：主人照旧（能通过或要求修改）；可审阅的受邀成员看得到状态，
     通过/要求修改仍由主人操作；可查看的受邀成员整条审阅条不出现。
     受邀身份的 .own 元素默认被隐藏：可审阅成员把审阅条的 own 类摘掉才显形 */
  if (!offline && window.S.role === 'invited') {
    reviewBar.classList.toggle('own', !memberAccess.canReview);
    reviewBar.hidden = !memberAccess.canReview;
    reviewBar.replaceChildren();
    if (memberAccess.canReview) {
      const t = { '待审阅': '智能体提交了这一版，正在审阅中。', '返工中': '已要求修改，智能体正在重剪；重新提交后这里会更新。', '已通过': '这一版已通过。', '规划中': '还在规划中；智能体提交后这里会更新。' };
      reviewBar.innerHTML = '<span class="msg">' + (t[st] || '这个剪辑还没有提交审阅。') + '</span>';
    }
    return;
  }
  reviewBar.hidden = false;
  if (!offline && !desktopOwner()) {
    reviewBar.replaceChildren();
    return;
  }
  if (st === '待审阅' && asking) {
    const prompt = offline
      ? '<span class="msg">要改什么？（可以不填，直接在镜头上写意见也行）</span><input id="rb-why" aria-label="要求修改的说明" placeholder="例如：节奏再快一点">'
      : '<span class="msg">修改说明请写在镜头意见里。</span>';
    reviewBar.innerHTML = prompt + '<button class="no" id="rb-send">确认要求修改</button><button class="ghost" id="rb-cancel">先不</button>';
    $('rb-send').onclick = () => submitReview('changes');
    $('rb-cancel').onclick = () => { asking = false; renderStatus(); };
  } else if (st === '待审阅') {
    reviewBar.innerHTML = '<span class="msg">智能体提交了这一版，等你审阅。</span><button class="ok" id="rb-ok">通过</button><button class="no" id="rb-no">要求修改</button>';
    $('rb-ok').onclick = () => submitReview('approve');
    $('rb-no').onclick = () => { asking = true; renderStatus(); };
  } else {
    const t = { '返工中': '已要求修改，智能体正在重剪；重新提交后这里会再出现“通过”和“要求修改”。', '已通过': '这一版已通过。', '规划中': '还在规划中；智能体提交后，这里会出现“通过”和“要求修改”。' };
    reviewBar.innerHTML = '<span class="msg">' + (t[st] || '这个剪辑还没有提交审阅。') + '</span>';
  }
  syncReviewButtons();
}
if (offline) {
  $('demo-resubmit').onclick = () => setDemoStatus('待审阅', '智能体重新提交了，剪辑变成“待审阅”');
  $('demo-agent').onclick = () => {
    let n = 0; Object.values(E.notes).forEach(l => l.forEach(x => { if (x.state === '待处理') { x.state = '已处理'; n++; } }));
    E.render(); window.toast(n ? '智能体处理了 ' + n + ' 条意见，状态变成“已处理”' : '没有“待处理”的意见了');
  };
}

/* ---------- 成员面板（任务 438）：只有这条剪辑的主人在联网时看得到入口 ----------
   列出主人、人类成员（可查看/可审阅两级，能改级别、能踢出）与挂在这条剪辑上的 Agent（能踢出）。
   改级别、踢出都直接调后台，成功后重画面板；踢出人类成员走移除受邀者接口，确认后账号立即失效。 */
const esc = window.escapeText;
const memOpen = $('mem-open'), memCnt = $('mem-cnt'), mMemOpen = $('m-mem-open'), mMemCnt = $('m-mem-cnt');
const memMask = $('mem-mask'), memBody = $('mem-body');
const BOT = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="8" width="16" height="11" rx="3"/><path d="M12 4.5V8"/><circle cx="12" cy="3.5" r="1.3"/><circle cx="9" cy="13.5" r="1.1" fill="currentColor" stroke="none"/><circle cx="15" cy="13.5" r="1.1" fill="currentColor" stroke="none"/><path d="M9.5 16.5h5"/></svg>';
let panelMembers = [], panelAgents = [], panelBusy = false;
const isOwner = () => !offline && window.S.role === 'owner';
const avatarHtml = (name, agent) => agent
  ? '<span class="uav agent" aria-hidden="true">' + BOT + '</span>'
  : '<span class="uav" aria-hidden="true">' + esc((name || '?')[0]) + '</span>';

async function loadPanel() {
  if (!isOwner()) return;
  try {
    const [{ members }, { agents }] = await Promise.all([API.editMembers(id), API.agents()]);
    panelMembers = members || [];
    panelAgents = (agents || []).filter(a => (a.edits || []).some(e => e.id === id));
  } catch (error) {
    window.toast('成员列表读取失败：' + error.message);
  }
}

function segHtml(uid, level) {
  const btn = (lvl, text) => '<button type="button" data-level="' + lvl + '" data-who="' + esc(uid) + '"' +
    (level === lvl ? ' class="on"' : '') + ' aria-pressed="' + (level === lvl) + '">' + text + '</button>';
  return '<span class="seg">' + btn('view', '可查看') + btn('review', '可审阅') + '</span>';
}

function renderPanel() {
  const humans = panelMembers.filter(m => m.kind === 'human');
  const owner = panelMembers.find(m => m.kind === 'owner');
  const n = 1 + humans.length + panelAgents.length;
  $('mem-t').textContent = '成员 · ' + n;
  $('mem-sub').textContent = '「' + E.edit.title + '」的成员。可查看的只能看；可审阅的能写意见。';
  const rows = [];
  if (owner) rows.push('<div class="memp">' + avatarHtml(owner.name) +
    '<div class="minfo"><b>' + esc(owner.name) + '</b><span class="sub">ID ' + esc(owner.id) + '</span></div>' +
    '<span class="tag">全权</span></div>');
  humans.forEach(m => rows.push('<div class="memp">' + avatarHtml(m.name) +
    '<div class="minfo"><b>' + esc(m.name) + '</b><span class="sub">ID ' + esc(m.id) + '</span></div>' +
    segHtml(m.id, m.level) +
    '<button type="button" class="ghost danger" data-kick="' + esc(m.id) + '">踢出</button></div>'));
  panelAgents.forEach(a => rows.push('<div class="memp">' + avatarHtml(a.name, true) +
    '<div class="minfo"><b>' + esc(a.name) + '<span class="src">Agent</span></b><span class="sub">写意见、标记处理状态</span></div>' +
    '<button type="button" class="ghost danger" data-kick-agent="' + esc(a.id) + '">踢出</button></div>'));
  memBody.innerHTML = rows.join('');
  syncMemButtons();
}

function syncMemButtons() {
  if (!isOwner()) { memOpen.hidden = mMemOpen.hidden = true; return; }
  const n = 1 + panelMembers.filter(m => m.kind === 'human').length + panelAgents.length;
  memOpen.hidden = mMemOpen.hidden = false;
  memCnt.textContent = mMemCnt.textContent = n;
}

async function openMembers() {
  if (!isOwner()) return;
  await loadPanel();
  renderPanel();
  memMask.hidden = false;
}
function closeMembers() { memMask.hidden = true; }
memOpen.onclick = openMembers;
mMemOpen.onclick = openMembers;
$('mem-x').onclick = closeMembers;
memMask.addEventListener('click', e => { if (e.target === memMask) closeMembers(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !memMask.hidden) closeMembers(); });

memBody.addEventListener('click', async e => {
  const b = e.target.closest('button'); if (!b || panelBusy) return;
  if (!window.netGuard()) return;
  if (b.dataset.level) {
    const who = b.dataset.who, level = b.dataset.level;
    const m = panelMembers.find(x => String(x.id) === who); if (!m) return;
    panelBusy = true;
    try {
      await API.setMemberLevel(id, who, level);
      await loadPanel(); renderPanel();
      window.toast('已把「' + m.name + '」改为' + (level === 'review' ? '可审阅：能写意见' : '可查看：只能看'));
    } catch (error) {
      window.toast('改级别失败：' + error.message);
    } finally {
      panelBusy = false;
    }
  } else if (b.dataset.kick) {
    const who = b.dataset.kick;
    const m = panelMembers.find(x => String(x.id) === who); if (!m) return;
    openConfirm('踢出成员', '移除「' + m.name + '」后，他立即不能再登录，也看不到你邀请他看的剪辑；他写过的意见会保留。', async () => {
      panelBusy = true;
      try {
        await API.removeInvitee(who);
        await loadPanel(); renderPanel();
        window.toast('已移除「' + m.name + '」');
      } catch (error) {
        window.toast('移除失败：' + error.message);
      } finally {
        panelBusy = false;
      }
    });
  } else if (b.dataset.kickAgent) {
    const aid = b.dataset.kickAgent;
    const a = panelAgents.find(x => String(x.id) === aid); if (!a) return;
    openConfirm('踢出 Agent', '移除「' + a.name + '」后，它的回调地址和密钥立即失效，这条剪辑的新意见不再回调它；它写过的意见会保留。', async () => {
      panelBusy = true;
      try {
        await API.removeAgent(aid);
        await loadPanel(); renderPanel();
        window.toast('已移除 Agent「' + a.name + '」');
      } catch (error) {
        window.toast('移除失败：' + error.message);
      } finally {
        panelBusy = false;
      }
    });
  }
});

/* 踢出确认窗（#cf-mask，电脑与手机共用；与设置页移除受邀者同一套交互） */
let cfAction = null;
function openConfirm(title, text, onOk) {
  $('cf-t').textContent = title;
  $('cf-text').textContent = text;
  cfAction = onOk;
  $('cf-mask').hidden = false;
  $('cf-ok').focus();
}
function closeConfirm() { $('cf-mask').hidden = true; cfAction = null; }
$('cf-ok').onclick = async () => { const run = cfAction; closeConfirm(); if (run) await run(); };
$('cf-x').onclick = closeConfirm;

/* ---------- 时间线点击跳转（tl 空白处） ---------- */
$('edit').addEventListener('click', ev => {
  if (!ev.target.closest('.tl') || ev.target.closest('button,.blk,.cut')) return;
  const box = $('ruler').getBoundingClientRect(), t = (ev.clientX - box.left) / box.width * D;
  if (t >= 0 && t <= D) E.seek(t);
});

/* ---------- 播放时钟：真实 currentTime，播放头、高亮与跟随滚动 ---------- */
let lastShot = 0;
function tick() {
  if (window.S.screen === 'edit') {
    const t = window.tv();
    document.querySelectorAll('[data-head]').forEach(h => { h.style.left = (t / D * 100) + '%'; });
    const playing = !v.paused && !v.ended;
    const sc = $('tlscroll'), hx = t / D * $('tlin').offsetWidth;
    if (playing && sc.offsetParent && (hx < sc.scrollLeft + 10 || hx > sc.scrollLeft + sc.clientWidth - 30)) sc.scrollLeft = Math.max(0, hx - sc.clientWidth * 0.3);
    if (window.mTick) window.mTick();
    $('vtime').textContent = t.toFixed(1) + ' / ' + Math.round(D) + ' 秒';
    const cur = E.shots.find(s => t >= s.s && t < s.e);
    document.querySelectorAll('.shot').forEach(el => el.classList.toggle('on', !!cur && el.id === 'shot' + cur.id));
    if (cur && cur.id !== lastShot) { lastShot = cur.id; if ($('follow').checked && (playing || !app.classList.contains('narrow'))) window.revealShot(cur.id); }
  }
  requestAnimationFrame(tick);
}

/* ---------- 首页过来时的进入动画与初始化（等 cards/medit 等后续脚本就位） ---------- */
function init() {
  const ed = $(window.isNarrow() ? 'm-edit' : 'edit');
  ed.classList.add('entering'); setTimeout(() => ed.classList.remove('entering'), 520);
  E.sel = E.shots[0]?.id || 0;
  $('ed-title').textContent = E.edit.title;
  window.moveVideo();
  E.render(); renderStatus();
  if (!offline) {
    window.ShotNotes.start();
    statusTimer = setInterval(refreshReviewStatus, 3000);
    function refreshOnReturn() {
      if (!document.hidden) refreshReviewStatus();
    }
    document.addEventListener('visibilitychange', refreshOnReturn);
    addEventListener('pagehide', () => {
      clearInterval(statusTimer);
      statusTimer = null;
      document.removeEventListener('visibilitychange', refreshOnReturn);
    }, { once: true });
  }
  if (window.syncSplit) window.syncSplit();
  $('shots').scrollTop = 0; $('m-list').scrollLeft = 0;
  document.querySelector('.em').classList.remove('wide');
  if (isOwner()) loadPanel().then(renderPanel);
  requestAnimationFrame(tick);
}
/* 宽度切换：同一个 video 元素在 .vid 与 #m-pic 之间移动，播放进度不丢（决定 5） */
window.moveVideo = () => {
  const host = app.classList.contains('narrow') ? $('m-pic') : $('vid');
  if (v.parentElement !== host) host.insertBefore(v, host.firstChild);
  if (videoError.parentElement !== host) host.appendChild(videoError);
};
if (offline) window.addEventListener('load', init);
else window.initEdit = init;
document.addEventListener('rolechange', () => { if (E.shots.length) E.render(); });
document.addEventListener('layoutchange', () => { window.moveVideo(); if (E.shots.length) { E.render(); renderStatus(); } });
/* 网络状态变化（任务 410）：离线只读、恢复联网可写，意见页输入框与审阅条跟着刷新 */
document.addEventListener('netchange', () => { if (E.shots.length) { E.render(); renderStatus(); } });
})();
