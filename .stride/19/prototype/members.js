/* 成员（任务 401，成员模型）。
   分镜页的「成员」入口 → 这条剪辑的成员面板：列出主人、受邀者（可查看 / 可审阅，能改级别、能踢出）与 Agent（能踢出）。
   「添加 Agent 成员」弹窗：名字 + 回调地址 + 勾选剪辑，凭据自动生成；电脑与手机共用。
   新意见发出后，更新这条剪辑上各 Agent 的「最近回调」——只做界面演示，不发请求。 */
(function () {
  'use strict';
  const P = window.PROTO;
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const fire = n => document.dispatchEvent(new Event(n));
  const BOT = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="8" width="16" height="11" rx="3"/><path d="M12 4.5V8"/><circle cx="12" cy="3.5" r="1.3"/><circle cx="9" cy="13.5" r="1.1" fill="currentColor" stroke="none"/><circle cx="15" cy="13.5" r="1.1" fill="currentColor" stroke="none"/><path d="M9.5 16.5h5"/></svg>';
  /* 头像：人用名字首字，Agent 用机器人图形 */
  const avatar = (m, agent) => agent ? '<span class="uav agent" aria-hidden="true">' + BOT + '</span>' : '<span class="uav" aria-hidden="true">' + esc((m.base || '?')[0]) + '</span>';
  /* 级别选择：可查看 / 可审阅（两个胶囊，当前级别点亮；off 时整体变灰不可点） */
  const seg = (who, lvl, edit, off) => '<span class="seg"' + (off ? ' data-off="1"' : '') + '>' +
    '<button type="button"' + (lvl === 'view' ? ' class="on"' : '') + ' data-lvl="view" data-who="' + who + '"' + (edit ? ' data-edit="' + edit + '"' : '') + ' aria-pressed="' + (lvl === 'view') + '">可查看</button>' +
    '<button type="button"' + (lvl === 'review' ? ' class="on"' : '') + ' data-lvl="review" data-who="' + who + '"' + (edit ? ' data-edit="' + edit + '"' : '') + ' aria-pressed="' + (lvl === 'review') + '">可审阅</button></span>';
  const editChecks = (pre, label) => {
    const mine = window.ownEdits();
    return mine.length ? mine.map(e => '<label class="gck"><input type="checkbox" data-edit="' + e.id + '"' + (e.id === pre ? ' checked' : '') + ' aria-label="' + label + esc(e.title) + '"><span>' + esc(e.title) + '</span></label>').join('')
      : '<p class="cempty">你还没有自己的剪辑，先新建一条再来。</p>';
  };
  window.segHtml = seg;

  /* ---------- 级别：改一个人的级别（设置页与成员面板共用） ---------- */
  window.setLevel = (acct, editId, lvl) => {
    acct.grants = acct.grants || {};
    acct.grants[editId] = lvl;
    fire('grantschange');
  };

  /* ---------- 新意见 → 回调叫醒这条剪辑上的 Agent（界面演示） ---------- */
  window.agentNotify = (edit, shotId) => {
    const list = window.agentsOf(edit);
    list.forEach(a => { a.last = { at: '刚刚', state: '已送达', what: '镜头 ' + shotId + ' 的新意见' }; });
    return list;
  };

  /* ---------- 成员面板（从分镜页进入） ---------- */
  let panelEdit = null;
  function renderPanel() {
    const e = panelEdit; if (!e) return;
    const m = window.membersOf(e), owner = P.accounts.find(a => a.map === e.owner) || { base: '?', name: '?', code: '?' };
    const n = 1 + m.humans.length + m.agents.length;
    $('mem-t').textContent = '成员 · ' + n;
    $('mem-sub').textContent = '「' + e.title + '」的成员。可查看的只能看；可审阅的能写意见、通过或要求修改。';
    const rows = ['<div class="memp owner">' + avatar(owner) + '<div class="minfo"><b>' + esc(owner.name) + '</b><span class="sub">ID ' + esc(owner.code) + '</span></div><span class="tag">全权</span></div>'];
    m.humans.forEach(a => {
      rows.push('<div class="memp">' + avatar(a) + '<div class="minfo"><b>' + esc(a.name) + '</b><span class="sub">ID ' + esc(a.code) + '</span></div>' + seg(a.id, a.grants[e.id]) +
        '<button type="button" class="ghost danger" data-kick="' + a.id + '">踢出</button></div>');
    });
    m.agents.forEach(g => {
      rows.push('<div class="memp">' + avatar(g, true) + '<div class="minfo"><b>' + esc(g.name) + '<span class="src">Agent</span></b><span class="sub">ID ' + esc(g.code) + ' · 写意见、标记处理状态</span></div>' +
        '<button type="button" class="ghost danger" data-kick-agent="' + g.id + '">踢出</button></div>');
    });
    $('mem-body').innerHTML = rows.join('');
  }
  function openMembers() {
    if (!window.E || !window.E.edit) return;
    panelEdit = window.E.edit; renderPanel();
    $('mem-mask').hidden = false;
  }
  function closeMembers() { $('mem-mask').hidden = true; }
  window.openMembers = openMembers;
  /* 分镜页上的「成员」入口：只有这条剪辑的主人才看得到（手机上也一样） */
  window.syncMemButtons = () => {
    const e = window.E && window.E.edit, own = !!(e && window.isOwnerOf(e));
    $('mem-open').hidden = !own; $('m-mem-open').hidden = !own;
    if (!own) return;
    const m = window.membersOf(e), n = 1 + m.humans.length + m.agents.length;
    $('mem-cnt').textContent = n; $('m-mem-cnt').textContent = n;
    if (panelEdit && !$('mem-mask').hidden) renderPanel();
  };
  $('mem-open').onclick = openMembers;
  $('m-mem-open').onclick = openMembers;
  $('mem-x').onclick = closeMembers;
  $('mem-mask').addEventListener('click', e => { if (e.target === $('mem-mask')) closeMembers(); });
  $('mem-body').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b || !panelEdit) return;
    const ed = panelEdit;
    if (b.dataset.lvl) {
      if (!window.netGuard()) return;
      const a = P.accounts.find(x => x.id === b.dataset.who); if (!a) return;
      window.setLevel(a, ed.id, b.dataset.lvl);
      renderPanel();
      window.toast('已把「' + a.base + '」改为' + window.levelName(b.dataset.lvl) + (b.dataset.lvl === 'review' ? '：能写意见，也能通过或要求修改' : '：只能看，不能写意见'));
    } else if (b.dataset.kick) {
      if (!window.netGuard()) return;
      const a = P.accounts.find(x => x.id === b.dataset.kick); if (!a) return;
      delete a.grants[ed.id];
      fire('grantschange'); renderPanel(); window.syncMemButtons();
      window.toast('已把「' + a.base + '」移出这条剪辑，他看不到它了；他写过的意见保留');
    } else if (b.dataset.kickAgent) {
      if (!window.netGuard()) return;
      const g = P.agents.find(x => x.id === b.dataset.kickAgent); if (!g) return;
      g.edits.splice(g.edits.indexOf(ed.id), 1);
      fire('grantschange'); renderPanel(); window.syncMemButtons();
      window.toast('已把 Agent「' + g.name + '」移出这条剪辑，这条剪辑的新意见不再回调它');
    }
  });
  $('mem-invite').onclick = () => { closeMembers(); window.openInvitePicker(panelEdit ? panelEdit.id : null); };
  $('mem-add-agent').onclick = () => openAgentDialog(panelEdit ? panelEdit.id : null);
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { closeMembers(); $('agent-mask').hidden = true; } });
  document.addEventListener('grantschange', () => window.syncMemButtons());

  /* ---------- 添加 Agent 成员 ---------- */
  const genKey = () => 'wbk_' + Array.from({ length: 16 }, () => '0123456789abcdef'[Math.floor(Math.random() * 16)]).join('');
  function openAgentDialog(pre) {
    if (!window.netGuard()) return;
    $('ag-name').value = ''; $('ag-url').value = ''; $('ag-err').textContent = '';
    $('ag-edits').innerHTML = editChecks(pre, '让 Agent 处理 ');
    $('agent-mask').hidden = false;
    $('ag-name').focus();
  }
  window.openAgentDialog = openAgentDialog;
  $('ag-x').onclick = () => { $('agent-mask').hidden = true; };
  $('agent-mask').addEventListener('click', e => { if (e.target === $('agent-mask')) $('agent-mask').hidden = true; });
  /* 改动任何一项就清掉上一次的错误提示 */
  $('agent-form').addEventListener('input', () => { $('ag-err').textContent = ''; });
  $('agent-form').onsubmit = e => {
    e.preventDefault();
    if (!window.netGuard()) return;
    const name = $('ag-name').value.trim(), url = $('ag-url').value.trim(), er = $('ag-err');
    const ids = Array.from($('ag-edits').querySelectorAll('input:checked')).map(i => i.dataset.edit);
    if (!name) { er.textContent = '请给 Agent 起一个名字。'; return; }
    if (!/^https?:\/\/[^\s]+$/.test(url)) { er.textContent = '回调地址要以 http:// 或 https:// 开头。'; return; }
    if (!ids.length) { er.textContent = '至少勾选一条剪辑，Agent 才知道处理什么。'; return; }
    const me = window.accountOf();
    const a = { id: 'a' + Date.now(), code: String(2000 + P.agents.length + 1), name, kind: 'agent', callback: url, key: genKey(), edits: ids, by: me ? me.id : 'u1', created: '刚刚', last: null };
    P.agents.push(a);
    $('agent-mask').hidden = true;
    window.pendingOpenMember = a.id; /* 设置页下一次渲染时展开它的详情 */
    fire('grantschange');
    if (panelEdit && !$('mem-mask').hidden) renderPanel();
    window.toast('已添加 Agent 成员「' + name + '」，回调地址和密钥已自动生成');
  };
})();
