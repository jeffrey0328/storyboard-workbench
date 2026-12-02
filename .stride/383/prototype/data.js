/* 假数据：原型不接后台，所有内容都是编的 */
window.ratioNum = r => { const p = String(r || '16:9').split(':'); return p[0] / p[1]; };
window.PROTO = {
  me: { owner: { name: '主人（你）' }, invited: { name: '阿青（受邀者）' } },
  edits: [
    { id: 'e1', ratio: '16:9', title: '口播：三个提效习惯', status: '待审阅', shots: 8, dur: '1 分 00 秒', pinned: true, archived: false, hue: 205, updated: '今天' },
    { id: 'e2', ratio: '9:16', title: '产品发布口播 第二版', status: '返工中', shots: 11, dur: '1 分 24 秒', pinned: false, archived: false, hue: 20, updated: '昨天' },
    { id: 'e3', ratio: '1:1', title: '旅行记录：开场', status: '规划中', shots: 0, dur: '—', pinned: false, archived: false, hue: 150, updated: '本周' },
    { id: 'e4', ratio: '4:5', title: '周报短视频', status: '已通过', shots: 6, dur: '0 分 48 秒', pinned: false, archived: false, hue: 280, updated: '上周' },
    { id: 'e5', ratio: '3:4', title: '课程片头', status: '规划中', shots: 0, dur: '—', pinned: false, archived: false, hue: 45, updated: '上周' },
    { id: 'e6', ratio: '16:9', title: '旧版访谈剪辑', status: '已通过', shots: 14, dur: '3 分 10 秒', pinned: false, archived: true, hue: 330, updated: '上月' }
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
