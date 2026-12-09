/* 假数据：原型不接后台，所有内容都是编的。
   任务 401（2026-12-08 成员模型）：注册即主人，各有自己的剪辑空间；
   主人只管理自己的受邀者（人与 Agent），不管理邀请链接（链接用一次就自动作废）；
   每条剪辑对每个成员有两个级别：可查看＝纯只读，可审阅＝写意见＋通过/要求修改；
   Agent 成员各有自己的回调地址与密钥，新意见会回调叫醒它，彼此隔离。 */
window.ratioNum = r => { const p = String(r || '16:9').split(':'); return p[0] / p[1]; };
window.PROTO = {
  /* 每个身份的显示名；键与账号的 map 对应（身份切换、意见署名、缓存都按它分） */
  me: { owner: { name: '主人（你）' }, u2: { name: '阿青' }, u3: { name: '小方' }, registered: { name: '小周（新主人）' }, other: { name: '老李' } },
  /* 演示里各身份的当前密码（改密码时要先对上它） */
  pw: { owner: '123456', u2: '123456', u3: '123456', registered: '123456' },
  /* 账号：base 是显示名；map 是身份键；code 是给主人看的 ID；
     origin：主人 owner / 受邀 invite / 注册 register；inviter：邀请他的账号 id；
     grants：被邀请进的剪辑 → 级别（view 可查看 / review 可审阅）；自己的剪辑不用授权，按 edits.owner 认 */
  accounts: [
    { id: 'u1', map: 'owner', code: '1001', base: '主人', name: '主人（你）', kind: 'human', origin: 'owner', inviter: null, grants: { e7: 'review' } },
    /* 两位受邀者：阿青在两条剪辑上可审阅、一条可查看；小方只可查看 */
    { id: 'u2', map: 'u2', code: '1002', base: '阿青', name: '阿青', kind: 'human', origin: 'invite', inviter: 'u1', grants: { e1: 'review', e2: 'review', e3: 'view' } },
    { id: 'u3', map: 'u3', code: '1003', base: '小方', name: '小方', kind: 'human', origin: 'invite', inviter: 'u1', grants: { e1: 'view', e4: 'view' } },
    { id: 'u4', map: 'registered', code: '1004', base: '小周', name: '小周（新主人）', kind: 'human', origin: 'register', inviter: null, grants: {} },
    /* 另一位主人：只用来演示「被邀请进的剪辑」，不出现在任何管理列表里 */
    { id: 'u5', map: 'other', code: '1009', base: '老李', name: '老李', kind: 'human', origin: 'owner', inviter: null, grants: {} }
  ],
  /* Agent 成员：由主人直接添加（名字＋回调地址＋勾选剪辑），凭据自动生成；
     edits：它能收到哪些剪辑的新意见；last：最近一次回调的样子 */
  agents: [
    { id: 'a1', code: '2001', name: '剪辑助手', kind: 'agent', callback: 'https://agent.example.com/hooks/storyboard', key: 'wbk_7f3a9c2e5b8d1a4c', edits: ['e1', 'e2'], by: 'u1', created: '3 天前', last: { at: '昨天 21:40', state: '已送达', what: '镜头 3 的新意见' } }
  ],
  /* 邀请链接：生成时勾选对方能看的剪辑；用一次就自动作废，没有管理界面 */
  invites: [
    { token: 'h3n8q2w5rt6y', created: '6 天前', days: 1, used: true, by: '阿青', inviter: 'u1', edits: ['e1', 'e2'] }
  ],
  /* 每个账号自己的缓存（看过的剪辑才缓存；互相看不到对方的缓存） */
  cache: {
    owner: [
      { id: 'e1', size: 486, at: '今天 09:12', pinned: true },
      { id: 'e2', size: 612, at: '昨天 21:40', pinned: false },
      { id: 'e4', size: 355, at: '3 天前', pinned: false }
    ],
    u2: [
      { id: 'e1', size: 486, at: '今天 08:05', pinned: false }
    ],
    u3: [],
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
    3: [{ who: '阿青', text: '画中画里的字有点小，看不清。', state: '待处理', unread: true }, { who: '阿青', text: '右下角的人像可以再往里放一点。', state: '待处理', unread: true }, { who: '剪辑助手 · Agent', text: '已把画中画字号调大、人像往里收了一点，重新提交了这一版。', state: '已处理' }],
    5: [{ who: '主人（你）', text: '这个数字对不上，我记得不是 37%。', state: '需要你回答', unread: true, q: '我手上有两份资料，一份写 37%，一份写 32%。镜头里该用哪个？' }]
  }
};

/* ---------- 账号 / 级别 / 可见性 / 缓存 的公共读取口（各页共用） ---------- */
(function () {
  'use strict';
  const P = window.PROTO;
  const fire = n => document.dispatchEvent(new Event(n));
  const roleNow = () => (window.S && S.role) || 'owner';
  /* 当前身份对应的账号；注册身份被移除后再注册会重建（注册即主人） */
  window.accountOf = role => {
    const key = role || roleNow();
    let a = P.accounts.find(x => x.map === key);
    if (!a && key === 'registered') {
      a = { id: 'u' + Date.now(), map: 'registered', code: '3001', base: '小周', name: '小周（新主人）', kind: 'human', origin: 'register', inviter: null, grants: {} };
      P.accounts.push(a);
    }
    return a;
  };
  /* 新建一个账号（兑换邀请链接时用），并登记它的身份 */
  window.makeAccount = (map, base, inviter, grants) => {
    const a = { id: 'u' + Date.now() + Math.floor(Math.random() * 90 + 10), map, code: '1010', base, name: base, kind: 'human', origin: 'invite', inviter, grants: grants || {} };
    P.accounts.push(a); P.me[map] = { name: base }; P.cache[map] = P.cache[map] || []; P.pw[map] = P.pw[map] || '123456';
    fire('accountschange');
    return a;
  };
  /* 这条剪辑对某个账号是什么级别：owner（自己的剪辑）/ review（可审阅）/ view（可查看）/ null（看不到） */
  window.levelOn = (e, acct) => {
    const a = acct || window.accountOf();
    if (!a || !e) return null;
    if (e.owner === a.map) return 'owner';
    return (a.grants && a.grants[e.id]) || null;
  };
  window.isOwnerOf = e => window.levelOn(e) === 'owner';
  /* 可审阅（含主人）：能写意见，能通过或要求修改；可查看：纯只读 */
  window.canReview = e => { const l = window.levelOn(e); return l === 'owner' || l === 'review'; };
  /* 这条剪辑当前身份能不能看：自己的剪辑＋被邀请进的 */
  window.editVisible = e => window.levelOn(e) !== null;
  /* 我自己的剪辑（生成邀请、受邀者勾选都只列这些） */
  window.ownEdits = () => P.edits.filter(e => e.owner === roleNow() && !e.archived);
  /* 这条剪辑是谁的（显示名本体），用于「受邀 · 某某」小标记 */
  window.ownerNameOf = e => { const a = P.accounts.find(x => x.map === e.owner); return a ? a.base : '其他主人'; };
  /* 我邀请的人 / 我添加的 Agent（设置页的受邀者列表；只有主人看得到） */
  window.myInvitees = () => { const me = window.accountOf(); return me ? P.accounts.filter(a => a.kind !== 'agent' && a.inviter === me.id) : []; };
  window.myAgents = () => { const me = window.accountOf(); return me ? P.agents.filter(x => x.by === me.id) : []; };
  window.grantCount = a => Object.keys((a && a.grants) || {}).length;
  /* 这条剪辑上的 Agent：属于剪辑的主人、且勾选了这条剪辑 */
  window.agentsOf = e => { const o = P.accounts.find(x => x.map === e.owner); return o ? P.agents.filter(x => x.by === o.id && x.edits.indexOf(e.id) >= 0) : []; };
  /* 这条剪辑的成员：被邀请进来的受邀人与 Agent（主人自己另算） */
  window.membersOf = e => ({
    humans: window.myInvitees().filter(a => (a.grants || {})[e.id]),
    agents: window.agentsOf(e)
  });
  const LEVEL = { view: '可查看', review: '可审阅', owner: '全权' };
  window.levelName = l => LEVEL[l] || '';
  window.cacheOf = role => { const k = role || roleNow(); return P.cache[k] || (P.cache[k] = []); };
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
