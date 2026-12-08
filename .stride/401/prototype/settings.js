/* 设置页（任务 401）：从头像菜单进入。
   账号区：任何人能改名字、改密码（错误提示 + 强度条）。
   缓存管理：已缓存剪辑的名字、占用、缓存时间；标记保留、单个清理、全部清理；总占用与上限。
   主人专区（仅主人可见）：账号列表（名字、来源、可见范围）、移除账号、作废邀请链接、
   给注册账号按剪辑勾选或一键全部可见。受邀者与注册者看不到主人专区。
   全部用假数据响应；账号与授权类写操作离线时提示需要联网，缓存清理是本机操作，离线也能做。 */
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
  function scopeText(a) {
    if (a.origin === 'owner') return '可见：全部剪辑';
    if (a.access === 'all') return '可见：全部剪辑' + (a.origin === 'invite' ? '（受邀默认）' : '（含以后新加的）');
    const n = (a.grants || []).length;
    return n ? '可见：勾选的 ' + n + ' 条剪辑' : '可见：未授权，一条也看不到';
  }
  function usersHtml() {
    const edits = P.edits.filter(e => !e.archived);
    return P.accounts.map(a => {
      const self = a.map === window.S.role;
      const src = a.origin === 'owner' ? '<span class="src">主人</span>' : a.origin === 'invite' ? '<span class="src">受邀</span>' : '<span class="src reg">注册</span>';
      let html = '<div class="urow"><div class="utop"><span class="uav">' + esc(a.base[0] || '?') + '</span>' +
        '<div class="uinfo"><b>' + esc(a.name) + src + '</b><span class="sub">' + scopeText(a) + '</span></div>' +
        (self ? '' : '<button type="button" class="ghost danger" data-act="rmuser" data-id="' + a.id + '">移除</button>') + '</div>';
      if (a.origin === 'register') {
        const all = a.access === 'all';
        html += '<div class="grants"><div class="ghead"><span class="sub">可见剪辑' + (all ? '（全部，含以后新加的）' : '（只给勾选的）') + '</span>' +
          '<button type="button" class="ghost" data-act="grant-all" data-id="' + a.id + '">' + (all ? '收回全部' : '全部可见') + '</button></div><div class="gcks">' +
          edits.map(e => {
            const on = all || (a.grants || []).indexOf(e.id) >= 0;
            return '<label class="gck' + (all ? ' off' : '') + '"><input type="checkbox" data-user="' + a.id + '" data-edit="' + e.id + '"' + (on ? ' checked' : '') + (all ? ' disabled' : '') + ' aria-label="给 ' + esc(a.base) + ' 看 ' + esc(e.title) + '"><span>' + esc(e.title) + '</span></label>';
          }).join('') + '</div></div>';
      }
      return html + '</div>';
    }).join('');
  }
  function invitesHtml() {
    if (!P.invites.length) return '<p class="cempty">还没有邀请链接，在头像菜单里生成。</p>';
    return P.invites.map(v => {
      const dead = v.used || v.revoked;
      const sub = v.revoked ? '已作废 · 打开会提示链接失效' : v.used ? '已被 ' + esc(v.by || '受邀者') + ' 使用 · 不能再使用' : '未使用 · 还剩 ' + v.days + ' 天 · ' + esc(v.created) + '生成';
      return '<div class="irow' + (dead ? ' dead' : '') + '"><div class="iinfo"><span class="link">…/invite/' + esc(v.token) + '</span><span class="sub">' + sub + '</span></div>' +
        (dead ? '' : '<button type="button" class="ghost danger" data-act="revoke" data-token="' + esc(v.token) + '">作废</button>') + '</div>';
    }).join('');
  }
  function renderSettings() {
    const a = window.accountOf();
    document.querySelectorAll('.set-who').forEach(x => { x.textContent = '当前身份：' + P.me[window.S.role].name; });
    document.querySelectorAll('.set-name').forEach(inp => { if (document.activeElement !== inp) inp.value = a ? a.base : ''; });
    const used = window.cacheUsed(), pct = Math.min(100, used / P.cap * 100);
    document.querySelectorAll('.cap-used').forEach(x => { x.textContent = '已用 ' + window.fmtSize(used) + ' / 2 GB'; });
    document.querySelectorAll('.cap-fill').forEach(x => { x.style.width = pct + '%'; x.classList.toggle('hot', pct > 85); });
    document.querySelectorAll('[data-slot=cache]').forEach(x => { x.innerHTML = cacheHtml(); });
    document.querySelectorAll('[data-slot=users]').forEach(x => { x.innerHTML = usersHtml(); });
    document.querySelectorAll('[data-slot=invites]').forEach(x => { x.innerHTML = invitesHtml(); });
  }
  window.renderSettings = renderSettings;

  /* ---------- 账号自助：改名字、改密码 ---------- */
  function saveName(box) {
    if (!window.netGuard()) return;
    const inp = box.querySelector('.set-name'), er = box.querySelector('.set-name-err');
    const v = inp.value.trim(), a = window.accountOf();
    if (!v) { er.textContent = '名字不能为空。'; return; }
    if (P.accounts.some(x => x !== a && x.base === v)) { er.textContent = '这个名字已经有人用了，换一个。'; return; }
    a.base = v;
    a.name = v + (a.origin === 'owner' ? '（你）' : a.origin === 'register' ? '（注册）' : '（受邀者）');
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
    box.addEventListener('change', e => {
      const ck = e.target.closest('input[data-user]');
      if (!ck) return;
      if (!window.NET.online) { ck.checked = !ck.checked; window.netGuard(); return; }
      const a = P.accounts.find(x => x.id === ck.dataset.user); if (!a) return;
      a.grants = a.grants || [];
      const i = a.grants.indexOf(ck.dataset.edit);
      if (ck.checked && i < 0) a.grants.push(ck.dataset.edit);
      if (!ck.checked && i >= 0) a.grants.splice(i, 1);
      renderSettings(); fire('grantschange');
      window.toast(ck.checked ? '已授权：这条剪辑对他可见了' : '已收回：这条剪辑对他不再可见');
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
      } else if (act === 'rmuser') {
        if (!window.netGuard()) return;
        const a = P.accounts.find(x => x.id === b.dataset.id); if (!a) return;
        const ok = await window.confirmDlg('移除账号', '移除「' + a.name + '」后，他立即不能再登录、也看不到任何剪辑；他写过的意见会保留。', '移除');
        if (!ok) return;
        P.accounts.splice(P.accounts.indexOf(a), 1);
        renderSettings(); fire('grantschange');
        window.toast('已移除「' + a.name + '」');
      } else if (act === 'grant-all') {
        if (!window.netGuard()) return;
        const a = P.accounts.find(x => x.id === b.dataset.id); if (!a) return;
        if (a.access === 'all') { a.access = 'listed'; a.grants = []; window.toast('已收回全部：回到只给勾选的剪辑'); }
        else { a.access = 'all'; a.grants = []; window.toast('已全部可见：以后新加的剪辑他也自动能看'); }
        renderSettings(); fire('grantschange');
      } else if (act === 'revoke') {
        if (!window.netGuard()) return;
        const v = P.invites.find(x => x.token === b.dataset.token); if (!v) return;
        v.revoked = true; renderSettings(); fire('inviteschange');
        window.toast('邀请链接已作废，再打开会提示失效');
      }
    });
  });

  ['rolechange', 'layoutchange', 'grantschange', 'cachechange', 'inviteschange'].forEach(n => document.addEventListener(n, renderSettings));
  renderSettings();
})();