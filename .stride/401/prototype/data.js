/* 假数据：原型不接后台，所有内容都是编的。
   任务 401（2026-12-08 主人模型）：注册即主人，各有自己的剪辑空间；
   邀请链接生成时勾选对方能看哪些剪辑，之后可追加或收回；主人之间互不可见。 */
window.ratioNum = r => { const p = String(r || '16:9').split(':'); return p[0] / p[1]; };
window.PROTO = {
  me: { owner: { name: '主人（你）' }, invited: { name: '阿青（受邀者）' }, registered: { name: '小周（新主人）' } },
  /* 演示里的当前密码（改密码时要先对上它） */
  pw: { owner: '123456', invited: '123456', registered: '123456' },
  /* 账号：base 是显示名本体，name 是带身份后缀的完整显示名；
     origin：受邀 invite / 注册 register / 主人 owner；inviter：邀请他的账号 id；
     grants：被邀请进的剪辑 id（自己的剪辑不需要授权，按 edits.owner 认） */
  accounts: [
    { id: 'u1', map: 'owner', base: '主人', name: '主人（你）', role: 'owner', origin: 'owner', grants: ['e7'] },
    { id: 'u2', map: 'invited', base: '阿青', name: '阿青（受邀者）', role: 'invited', origin: 'invite', inviter: 'u1', grants: ['e1', 'e2', 'e3'] },
    { id: 'u3', map: 'registered', base: '小周', name: '小周（新主人）', role: 'owner', origin: 'register', grants: [] },
    /* 另一位主人：只用来演示「被邀请进的剪辑」，不出现在任何管理列表里 */
    { id: 'u4', map: 'other', base: '老李', name: '老李（主人）', role: 'owner', origin: 'owner', grants: [] }
  ],
  /* 邀请链接：生成时勾选了对方能看的剪辑；未使用的能作废，已使用的不受影响 */
  invites: [
    { token: 'k7m2x9p4dq3w', created: '2 天前', days: 5, used: false, revoked: false, inviter: 'u1', edits: ['e1', 'e2'] },
    { token: 'h3n8q2w5rt6y', created: '6 天前', days: 1, used: true, by: '阿青', revoked: false, inviter: 'u1', edits: ['e1', 'e2', 'e3'] }
  ],
  /* 每个账号自己的缓存（看过的剪辑才缓存；互相看不到对方的缓存） */
  cache: {
    owner: [
      { id: 'e1', size: 486, at: '今天 09:12', pinned: true },
      { id: 'e2', size: 612, at: '昨天 21:40', pinned: false },
      { id: 'e4', size: 355, at: '3 天前', pinned: false }
    ],
    invited: [
      { id: 'e1', size: 486, at: '今天 08:05', pinned: false },
      { id: 'e2', size: 612, at: '昨天 20:11', pinned: false }
    ],
    registered: []
  },
  cap: 2048, /* 缓存上限 2 GB（MB） */
  edits: [
    /* owner：这条剪辑属于哪位主人（账号的 map）；e7 是老李的，邀请给了「主人（你）」 */
    { id: 'e1', ratio: '16:9', title: '口播：三个提效习惯', status: '待审阅', shots: 8, dur: '1 分 00 秒', pinned: true, archived: false, hue: 205, updated: '今天', owner: 'owner' },
    { id: 'e2', ratio: '9:16', title: '产品发布口播 第二版', status: '返工中', shots: 11, dur: '1 分 24 秒', pinned: false, archived: false, hue: 20, updated: '昨天', owner: 'owner' },
    { id: 'e3', ratio: '1:1', title: '旅行记录：开场', status: '规划中', shots: 0, dur: '—', pinned: false, archived: false, hue: 150, updated: '本周', owner: 'owner' },
    { id: 'e4', ratio: '4:5', title: '周报短视频', status: '已通过', shots: 6, dur: '0 分 48 秒', pinned: false, archived: false, hue: 280, updated: '上周', owner: 'owner' },
    { id: 'e5', ratio: '3:4', title: '课程片头', status: '规划中', shots: 0, dur: '—', pinned: false, archived: false, hue: 45, updated: '上周', owner: 'owner' },
    { id: 'e6', ratio: '16:9', title: '旧版访谈剪辑', status: '已通过', shots: 14, dur: '3 分 10 秒', pinned: false, archived: true, hue: 330, updated: '上月', owner: 'owner' },
    { id: 'e7', ratio: '16:9', title: '访谈：老李的开场', status: '待审阅', shots: 5, dur: '0 分 40 秒', pinned: false, archived: false, hue: 120, updated: '昨天', owner: 'other' }
  ],
  total: 60,
  shots: [
    { id: 1, title: '开场问候', s: 0, e: 6, form: '口播', pip: false, sub: '大家好，今天聊三个让我效率翻倍的小习惯。', why: '先把话题抛出来，留住人。', hue: 205 },
    { id: 2, title: '提出问题', s: 6, e: 13, form: '口播', pip: false, sub: '你是不是也经常忙了一天，却不知道忙了什么？', why: '用提问制造共鸣。', hue: 215 },
    { id: 3, title: '习惯一：先写三件事', s: 13, e: 22, form: '画中画', pip: true, sub: '第一个习惯，早上先写下今天最重要的三件事。', why: '列表类内容用画中画，人像缩小。', hue: 160 },
    { id: 4, title: '习惯二：用完整的块时间', s: 22, e: 31, form: '口播', pip: false, sub: '第二个，把事情放进一整块不被打断的时间。', why: '停顿 0.5 秒，节奏放松。', hue: 190 },
    { id: 5, title: '数字卡片', s: 31, e: 38, form: '画中画', pip: true, sub: '这样做，专注时间平均多出 37%。', why: '数字要大字卡片，配提示音。', hue: 45 },
    { id: 6, title: '习惯三：睡前复盘', s: 38, e: 47, form: '口播', pip: false, sub: '第三个，睡前花两分钟，看看今天哪里卡住了。', why: '收尾前再给一个具体动作。', hue: 260 },
    { id: 7, title: '总结', s: 47, e: 55, form: '口播', pip: false, sub: '三件事、整块时间、睡前复盘，就这么简单。', why: '一句话收拢。', hue: 330 },
    { id: 8, title: '结尾引导', s: 55, e: 60, form: '口播', pip: false, sub: '觉得有用，就点个关注，下期见。', why: '结尾简短，不拖。', hue: 20 }
  ],
  sfx: [{ t: 6.2, k: 'whoosh' }, { t: 13.1, k: 'card' }, { t: 31.2, k: 'card' }, { t: 38.1, k: 'tick' }, { t: 55.2, k: 'tick' }],
  sfxName: { card: '提示音（气流声＋叮）', whoosh: '气流声', tick: '轻点声' },
  cards: [{ s: 13.5, e: 17, t: '习惯一' }, { s: 31.5, e: 36, t: '37%' }, { s: 55, e: 59, t: '点个关注' }],
  cuts: [{ t: 9, d: 0.5 }, { t: 26, d: 0.5 }, { t: 43, d: 0.5 }],
  notes: {
    2: [{ who: '主人（你）', text: '开场太长，砍到 5 秒内。', state: '已处理' }],
    3: [{ who: '阿青（受邀者）', text: '画中画里的字有点小，看不清。', state: '待处理', unread: true }, { who: '阿青（受邀者）', text: '右下角的人像可以再往里放一点。', state: '待处理', unread: true }],
    5: [{ who: '主人（你）', text: '这个数字对不上，我记得不是 37%。', state: '需要你回答', unread: true, q: '我手上有两份资料，一份写 37%，一份写 32%。镜头里该用哪个？' }]
  }
};

/* ---------- 账号 / 可见性 / 缓存 的公共读取口（各页共用） ---------- */
(function () {
  'use strict';
  const P = window.PROTO;
  const fire = n => document.dispatchEvent(new Event(n));
  /* 当前身份对应的账号；注册身份被移除后再注册会重建（注册即主人） */
  window.accountOf = role => {
    let a = P.accounts.find(x => x.map === (role || (window.S && S.role) || 'owner'));
    if (!a && role === 'registered') {
      a = { id: 'u' + Date.now(), map: 'registered', base: '小周', name: '小周（新主人）', role: 'owner', origin: 'register', grants: [] };
      P.accounts.push(a);
    }
    return a;
  };
  /* 这条剪辑当前身份能不能看：自己的剪辑（owner 对上）＋被邀请进的（grants 里有）；
     主人之间互不可见，没有「全部可见」 */
  window.editVisible = e => {
    const role = (window.S && S.role) || 'owner';
    if (e.owner === role) return true;
    const a = window.accountOf();
    return !!a && (a.grants || []).indexOf(e.id) >= 0;
  };
  /* 我自己的剪辑（生成邀请、受邀者勾选都只列这些） */
  window.ownEdits = () => P.edits.filter(e => e.owner === ((window.S && S.role) || 'owner') && !e.archived);
  /* 这条剪辑是谁的（显示名本体），用于「受邀 · 某某」小标记 */
  window.ownerNameOf = e => { const a = P.accounts.find(x => x.map === e.owner); return a ? a.base : '其他主人'; };
  window.cacheOf = role => P.cache[(role || (window.S && S.role) || 'owner')] || (P.cache[role || S.role] = []);
  window.isCached = id => window.cacheOf().some(c => c.id === id);
  window.cacheUsed = () => window.cacheOf().reduce((s, c) => s + c.size, 0);
  window.fmtSize = mb => mb >= 1024 ? (mb / 1024).toFixed(2) + ' GB' : Math.round(mb) + ' MB';
  /* 看过的剪辑进缓存（只在联网时）；超上限先清最早且未保留的 */
  window.cacheAdd = e => {
    if (!window.NET || !window.NET.online) return;
    const list = window.cacheOf();
    if (list.some(c => c.id === e.id)) return;
    const size = e.shots ? 120 + e.shots * 48 : 60;
    let used = window.cacheUsed();
    while (used + size > P.cap) {
      const i = list.findIndex(c => !c.pinned);
      if (i < 0) return; /* 全是保留的，就不缓存了 */
      const gone = list.splice(i, 1)[0];
      used -= gone.size;
      const ge = P.edits.find(x => x.id === gone.id);
      window.toast && window.toast('空间不够，自动清掉了最早缓存的「' + (ge ? ge.title : gone.id) + '」');
    }
    list.push({ id: e.id, size: size, at: '刚刚', pinned: false });
    fire('cachechange');
  };
})();