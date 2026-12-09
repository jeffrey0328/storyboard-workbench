/* 设置页（任务 401，成员模型）：从头像菜单进入。
   账号区：任何人能改名字、改密码（错误提示 + 强度条）。
   缓存管理：已缓存剪辑的名字、占用、缓存时间；标记保留、单个清理、全部清理；总占用与上限。
   受邀者（仅主人可见）：每行只有名字、ID 和「权限管理」按钮，点开才是可见剪辑勾选与级别
   （可查看＝纯只读／可审阅＝写意见＋通过/要求修改）；Agent 成员显示自己的回调地址与密钥（可复制）；
   能直接添加 Agent 成员；没有邀请链接管理（链接用一次就自动作废）。
   受邀者看不到这个专区；新注册的主人看到的是自己的受邀者（起初为空）。
   全部用假数据响应；成员与账号类写操作离线时提示需要联网，缓存清理是本机操作，离线也能做。 */
(function () {
  'use strict';
  const P = window.PROTO;
  const $ = id => document.getElementById(id);
  const reduce = () => matchMedia('(prefers-reduced-motion:reduce)').matches;
  const fire = n => document.dispatchEvent(new Event(n));
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 45% 34%),hsl(' + ((h + 40) % 360) + ' 35% 14%))';
  const root = () => $(window.isNarrow() ? 'm-settings' : 'settings');
  const editOf = id => P.edits.find(e => e.id === id);
  const BOT = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="8" width="16" height="11" rx="3"/><path d="M12 4.5V8"/><circle cx="12" cy="3.5" r="1.3"/><circle cx="9" cy="13.5" r="1.1" fill="currentColor" stroke="none"/><circle cx="15" cy="13.5" r="1.1" fill="currentColor" stroke="none"/><path d="M9.5 16.5h5"/></svg>';

  /* ---------- 进出设置页：沿用现有的滑动过渡 ---------- */
  function openSettings() {
    if (window.S.screen === 'settings') return;
    renderSettings();
    const m = window.isNarrow();
    const from = window.S.screen === 'edit' ? (m ? 'm-edit' : 'edit') : (m ? 'm-home' : 'home');
    const cur = $(from);
    const go = () => {
      window.show('settings');
      const s = $(m ? 'm-settings' : 'settings');
      s.classList.add('entering'); setTimeout(() => s.classList.remove('entering'), 520);
      const body = s.querySelector('.setbody,.m-setbody'); if (body) body.scrollTop = 0;
    };
    if (reduce() || window.S.screen === 'auth') return go();
    cur.style.transition = 'opacity .3s,transform .3s'; cur.style.opacity = 0; cur.style.transform = 'translateX(-56px)';
    setTimeout(() => { go(); cur.style.opacity = ''; cur.style.transform = ''; cur.style.transition = ''; }, 300);
  }
  function closeSettings() {
    const m = window.isNarrow(), s = $(m ? 'm-settings' : 'settings'), h = $(m ? 'm-home' : 'home');
    const go = () => { window.show('home'); h.classList.add('entering'); setTimeout(() => h.classList.remove('entering'), 520); window.renderHome(); };
    if (reduce()) return go();
    s.style.transition = 'opacity .3s,transform .3s'; s.style.opacity = 0; s.style.transform = 'translateX(56px)';
    setTimeout(() => { go(); s.style.opacity = ''; s.style.transform = ''; s.style.transition = ''; }, 300);
  }
  window.openSettings = openSettings;
  $('set-back').onclick = closeSettings;
  $('m-set-back').onclick = closeSettings;
  $('m-go-settings').onclick = () => { $('m-menu').hidden = true; openSettings(); };
  $('go-settings').onclick = () => {
    if (window.S.screen === 'auth') { window.enter('owner'); setTimeout(openSettings, 720); }
    else openSettings();
  };

  /* ---------- 渲染：电脑与手机两套版面填同一份数据 ---------- */
  function cacheHtml() {
    const list = window.cacheOf();
    if (!list.length) return '<p class="cempty">还没有缓存的剪辑。联网时打开一个剪辑，就会自动缓存到这里。</p>';
    return list.map(c => {
      const e = editOf(c.id) || { title: c.id, hue: 210 };
      return '<div class="crow"><span class="cthumb" style="background:' + cover(e.hue) + '"></span>' +
        '<div class="cinfo"><b>' + esc(e.title) + '</b><span class="sub">' + window.fmtSize(c.size) + ' · 缓存于 ' + esc(c.at) + '</span></div>' +
        '<div class="cbtns"><button type="button" class="ghost keep' + (c.pinned ? ' on' : '') + '" data-act="keep" data-id="' + c.id + '" aria-pressed="' + c.pinned + '">' + (c.pinned ? '已保留' : '保留') + '</button>' +
        '<button type="button" class="ghost danger" data-act="clear" data-id="' + c.id + '">清理</button></div></div>';
    }).join('');
  }
  /* 受邀者列表：每行只有名字、ID、「权限管理」；点开才是详情。
     人：可见剪辑勾选 + 每条剪辑的级别；Agent：回调地址、密钥（可复制）+ 可见剪辑勾选 */
  let openId = null; /* 当前展开详情的成员 id */
  function memberRow(m, agent, mine) {
    const open = openId === m.id;
    let html = '<div class="mrow' + (open ? ' open' : '') + '" data-member="' + m.id + '"><div class="mtop">' +
      (agent ? '<span class="uav agent" aria-hidden="true">' + BOT + '</span>' : '<span class="uav" aria-hidden="true">' + esc((m.base || '?')[0]) + '</span>') +
      '<div class="minfo"><b>' + esc(agent ? m.name : m.base) + (agent ? '<span class="src">Agent</span>' : '') + '</b><span class="sub">ID ' + esc(m.code) + '</span></div>' +
      '<button type="button" class="ghost mtoggle" data-act="toggle" data-id="' + m.id + '" aria-expanded="' + open + '">' + (open ? '收起' : '权限管理') + '</button></div>';
    if (!open) return html + '</div>';
    html += '<div class="mdetail">';
    if (agent) {
      html += '<div class="kv"><span>回调地址</span><code>' + esc(m.callback) + '</code><button type="button" class="ghost" data-act="copy" data-id="' + m.id + '" data-k="callback">复制</button></div>' +
        '<div class="kv"><span>密钥</span><code>' + (m.show ? esc(m.key) : '••••••••••••••••••') + '</code><span class="kvbtns">' +
        '<button type="button" class="ghost" data-act="show" data-id="' + m.id + '">' + (m.show ? '隐藏' : '显示') + '</button>' +
        '<button type="button" class="ghost" data-act="copy" data-id="' + m.id + '" data-k="key">复制</button></span></div>' +
        '<p class="sub">凭据自动生成，只属于这个 Agent。</p>';
    }
    html += '<h4>可见剪辑' + (agent ? '（Agent 能在这些剪辑上写意见、标记处理状态；不能通过或要求修改）' : '（勾选后才能看；级别决定能做什么）') + '</h4>';
    html += mine.length ? mine.map(e => {
      const on = agent ? m.edits.indexOf(e.id) >= 0 : !!m.grants[e.id];
      const label = 'data-mem="' + m.id + '" data-edit="' + e.id + '"' + (on ? ' checked' : '');
      const name = agent ? m.name : m.base;
      return '<div class="grow"><label class="gck"><input type="checkbox" ' + label + ' aria-label="' + (agent ? '让 ' + esc(name) + ' 处理 ' : '给 ' + esc(name) + ' 看 ') + esc(e.title) + '"><span>' + esc(e.title) + '</span></label>' +
        (agent ? '' : window.segHtml(m.id, m.grants[e.id] || 'view', e.id, !on)) + '</div>';
    }).join('') : '<p class="cempty">你还没有自己的剪辑，先新建一条再勾选。</p>';
    if (agent) {
      html += '<p class="note">新意见会回调叫醒 Agent，每个 Agent 相互隔离：各用各的地址和密钥，只收到自己剪辑上的意见。对方暂时收不到会一直重试，电脑开着后就能送达。</p>' +
        '<p class="sub">最近回调：' + (m.last ? esc(m.last.at) + ' · ' + esc(m.last.state) + ' · ' + esc(m.last.what) : '还没有') + '</p>';
    } else {
      html += '<p class="sub">可查看：只能看，不能写意见。可审阅：能写意见，也能通过或要求修改。</p>';
    }
    html += '<button type="button" class="mdanger" data-act="remove" data-id="' + m.id + '">' + (agent ? '删除这个 Agent' : '移除这位受邀者') + '</button>';
    return html + '</div></div>';
  }
  function membersHtml() {
    const humans = window.myInvitees(), agents = window.myAgents();
    if (!humans.length && !agents.length) return '<p class="cempty">还没有受邀者。在头像菜单里点「生成邀请链接」邀请人，或点「添加 Agent 成员」。</p>';
    return humans.map(a => memberRow(a, false, window.ownEdits())).join('') + agents.map(g => memberRow(g, true, window.ownEdits())).join('');
  }
  function renderSettings() {
    const a = window.accountOf();
    let fresh = null;
    if (window.pendingOpenMember) { fresh = openId = window.pendingOpenMember; window.pendingOpenMember = null; }
    document.querySelectorAll('.set-who').forEach(x => { x.textContent = '当前身份：' + P.me[window.S.role].name; });
    document.querySelectorAll('.set-name').forEach(inp => { if (document.activeElement !== inp) inp.value = a ? a.base : ''; });
    const used = window.cacheUsed(), pct = Math.min(100, used / P.cap * 100);
    document.querySelectorAll('.cap-used').forEach(x => { x.textContent = '已用 ' + window.fmtSize(used) + ' / 2 GB'; });
    document.querySelectorAll('.cap-fill').forEach(x => { x.style.width = pct + '%'; x.classList.toggle('hot', pct > 85); });
    document.querySelectorAll('[data-slot=cache]').forEach(x => { x.innerHTML = cacheHtml(); });
    document.querySelectorAll('[data-slot=members]').forEach(x => { x.innerHTML = membersHtml(); });
    if (fresh) { const row = root().querySelector('[data-member="' + fresh + '"]'); if (row) row.scrollIntoView({ block: 'nearest' }); }
  }
  window.renderSettings = renderSettings;

  /* ---------- 账号自助：改名字、改密码 ---------- */
  function saveName(box) {
    if (!window.netGuard()) return;
    const inp = box.querySelector('.set-name'), er = box.querySelector('.set-name-err');
    const v = inp.value.trim(), a = window.accountOf();
    if (!a) { er.textContent = '这个账号已被移除，请重新登录。'; return; }
    if (!v) { er.textContent = '名字不能为空。'; return; }
    if (P.accounts.some(x => x !== a && x.base === v)) { er.textContent = '这个名字已经有人用了，换一个。'; return; }
    a.base = v;
    a.name = v + (a.map === 'owner' ? '（你）' : a.origin === 'register' ? '（新主人）' : '');
    P.me[window.S.role].name = a.name;
    er.textContent = '';
    window.setRole(window.S.role); /* 头像、菜单里的名字跟着改 */
    window.toast('名字已改，你写过的意见上也会跟着改');
  }
  function savePw(box) {
    if (!window.netGuard()) return;
    const er = box.querySelector('.set-pw-err');
    const p0 = box.querySelector('.set-pw0').value, p1 = box.querySelector('.set-pw1').value, p2 = box.querySelector('.set-pw2').value;
    if (p0 !== P.pw[window.S.role]) { er.textContent = '当前密码不对。'; return; }
    if (p1.length < 8) { er.textContent = '新密码至少 8 位。'; return; }
    if (p1 !== p2) { er.textContent = '两次输入的新密码不一样。'; return; }
    P.pw[window.S.role] = p1; er.textContent = '';
    ['.set-pw0', '.set-pw1', '.set-pw2'].forEach(s => { box.querySelector(s).value = ''; });
    box.querySelector('.set-meter').className = 'meter set-meter';
    window.toast('密码已改：其他设备要重新登录，这台保持登录');
  }

  /* ---------- 事件委托：电脑与手机两个容器同一套逻辑 ---------- */
  document.querySelectorAll('.setbody,.m-setbody').forEach(box => {
    box.addEventListener('input', e => {
      if (e.target.classList.contains('set-pw1')) {
        const meter = e.target.closest('label').querySelector('.set-meter');
        if (meter) meter.className = 'meter set-meter' + window.meterOf(e.target.value);
      }
    });
    /* 可见剪辑勾选：勾上即可见（人默认可查看），取消即收回 */
    box.addEventListener('change', e => {
      const ck = e.target.closest('input[data-mem]'); if (!ck) return;
      const id = ck.dataset.mem, eid = ck.dataset.edit;
      const acct = P.accounts.find(x => x.id === id), agent = P.agents.find(x => x.id === id);
      if (!window.NET.online) { ck.checked = !ck.checked; window.netGuard(); return; }
      const title = (editOf(eid) || {}).title || eid;
      if (agent) {
        const i = agent.edits.indexOf(eid);
        if (ck.checked && i < 0) agent.edits.push(eid);
        if (!ck.checked && i >= 0) agent.edits.splice(i, 1);
        window.toast(ck.checked ? '已给 Agent「' + agent.name + '」加上「' + title + '」' : '已从 Agent「' + agent.name + '」收回「' + title + '」');
      } else if (acct) {
        acct.grants = acct.grants || {};
        if (ck.checked && !acct.grants[eid]) acct.grants[eid] = 'view';
        if (!ck.checked) delete acct.grants[eid];
        window.toast(ck.checked ? '已追加：「' + title + '」对他可见了（可查看）' : '已收回：「' + title + '」对他不再可见');
      }
      renderSettings(); fire('grantschange');
    });
    box.addEventListener('click', async e => {
      const b = e.target.closest('button'); if (!b || !box.contains(b)) return;
      if (b.classList.contains('set-name-save')) return saveName(box);
      if (b.classList.contains('set-pw-save')) return savePw(box);
      if (b.classList.contains('cache-all')) {
        const list = window.cacheOf();
        if (!list.length) return window.toast('没有可清理的缓存');
        const ok = await window.confirmDlg('全部清理', '会清空这台设备上已缓存的全部剪辑（包括标记保留的），共 ' + window.fmtSize(window.cacheUsed()) + '。之后联网看过会重新缓存。', '全部清理');
        if (!ok) return;
        list.length = 0; renderSettings(); fire('cachechange');
        window.toast('缓存已全部清理');
        return;
      }
      if (b.dataset.lvl) {
        /* 级别胶囊：可查看 / 可审阅 */
        if (!window.netGuard()) return;
        const a = P.accounts.find(x => x.id === b.dataset.who); if (!a) return;
        window.setLevel(a, b.dataset.edit, b.dataset.lvl);
        renderSettings();
        window.toast('已把「' + a.base + '」在「' + ((editOf(b.dataset.edit) || {}).title || '') + '」上改为' + window.levelName(b.dataset.lvl));
        return;
      }
      const act = b.dataset.act; if (!act) return;
      if (act === 'keep') {
        const c = window.cacheOf().find(x => x.id === b.dataset.id); if (!c) return;
        c.pinned = !c.pinned; renderSettings();
        window.toast(c.pinned ? '已标记保留：空间不够时也不会自动清掉它' : '已去掉保留标记');
      } else if (act === 'clear') {
        const list = window.cacheOf(), i = list.findIndex(x => x.id === b.dataset.id); if (i < 0) return;
        const c = list.splice(i, 1)[0], ed = editOf(c.id);
        renderSettings(); fire('cachechange');
        window.toast('已清理「' + (ed ? ed.title : c.id) + '」，腾出 ' + window.fmtSize(c.size));
      } else if (act === 'toggle') {
        openId = openId === b.dataset.id ? null : b.dataset.id;
        renderSettings();
      } else if (act === 'add-agent') {
        window.openAgentDialog(null);
      } else if (act === 'copy') {
        const g = P.agents.find(x => x.id === b.dataset.id); if (!g) return;
        window.copyText(b.dataset.k === 'key' ? g.key : g.callback, b.dataset.k === 'key' ? '密钥' : '回调地址');
      } else if (act === 'show') {
        const g = P.agents.find(x => x.id === b.dataset.id); if (!g) return;
        g.show = !g.show; renderSettings();
      } else if (act === 'remove') {
        if (!window.netGuard()) return;
        const g = P.agents.find(x => x.id === b.dataset.id), a = P.accounts.find(x => x.id === b.dataset.id);
        if (g) {
          const ok = await window.confirmDlg('删除 Agent', '删除「' + g.name + '」后，它的回调地址和密钥立即失效，这条剪辑上的新意见不再回调它；它写过的意见会保留。', '删除');
          if (!ok) return;
          P.agents.splice(P.agents.indexOf(g), 1);
          openId = null; renderSettings(); fire('grantschange');
          window.toast('已删除 Agent「' + g.name + '」');
        } else if (a) {
          const ok = await window.confirmDlg('移除受邀者', '移除「' + a.base + '」后，他立即不能再登录、也看不到你邀请他看的剪辑；他写过的意见会保留。', '移除');
          if (!ok) return;
          P.accounts.splice(P.accounts.indexOf(a), 1);
          if (openId === a.id) openId = null;
          if (window.S.role === a.map) window.setRole('owner');
          renderSettings(); fire('grantschange'); fire('accountschange');
          window.toast('已移除「' + a.base + '」');
        }
      }
    });
  });

  ['rolechange', 'layoutchange', 'grantschange', 'cachechange', 'editschange', 'accountschange'].forEach(n => document.addEventListener(n, () => {
    const body = root().querySelector('.setbody,.m-setbody'), top = body ? body.scrollTop : 0;
    renderSettings();
    if (body) body.scrollTop = top;
  }));
  renderSettings();
})();
