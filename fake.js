/* 假数据层（任务 391）：会话、剪辑元信息覆盖层、新建剪辑、比例工具、演示意见种子。
   不读不写旧的 sb-note-*；不改 edits/ 下任何文件；不接后台。 */
(function () {
'use strict';
const K_SESSION = 'sb-session', K_META = 'sb-meta', K_NEW = 'sb-new';
const read = (k, d) => { try { const v = JSON.parse(localStorage.getItem(k)); return v == null ? d : v; } catch (e) { return d; } };
const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* 无痕模式等写入失败不影响演示 */ } };
const iso = () => { const n = new Date(), p = x => String(x).padStart(2, '0'); return n.getFullYear() + '-' + p(n.getMonth() + 1) + '-' + p(n.getDate()); };

window.FAKE = {
  /* 会话：{role:'owner'|'invited', name} */
  getSession() { const s = read(K_SESSION, null); return s && (s.role === 'owner' || s.role === 'invited') ? s : null; },
  setSession(s) { s ? write(K_SESSION, s) : localStorage.removeItem(K_SESSION); },

  /* sb-meta：{id:{title,pinned,archived,status}} 改名/置顶/归档/审阅状态的覆盖层 */
  getMeta() { return read(K_META, {}); },
  metaFor(id) { return this.getMeta()[id] || {}; },
  setMeta(id, patch) { const m = this.getMeta(); m[id] = Object.assign({}, m[id], patch); write(K_META, m); },

  /* sb-new：新建剪辑数组 */
  getNews() { return read(K_NEW, []); },
  addNew(title) {
    const e = { id: 'n' + Date.now(), title: title, hue: Math.floor(Math.random() * 360), ratio: '16:9', created: iso(), updated: iso() };
    const a = this.getNews(); a.unshift(e); write(K_NEW, a); return e;
  },

  /* 比例：数值与显示标签 */
  ratioNum: r => { const p = String(r || '16:9').split(':'); return p[0] / p[1]; },
  ratioLabel(w, h) {
    if (!w || !h || !isFinite(w) || !isFinite(h)) return '16:9';
    const g = (a, b) => b ? g(b, a % b) : a;
    let d = g(Math.round(w), Math.round(h));
    let n = Math.round(w) / d, m = Math.round(h) / d;
    if (m > 20) return (w / h).toFixed(1) + ':1';
    return n + ':' + m;
  },

  /* 演示意见种子：照原型 data.js 的 PROTO.notes，按镜头 id 套用（只在内存，刷新即失） */
  notesSeed() {
    return JSON.parse(JSON.stringify({
      2: [{ who: '主人（你）', text: '开场太长，砍到 5 秒内。', state: '已处理' }],
      3: [{ who: '阿青（受邀者）', text: '画中画里的字有点小，看不清。', state: '待处理', unread: true },
          { who: '阿青（受邀者）', text: '右下角的人像可以再往里放一点。', state: '待处理', unread: true }],
      5: [{ who: '主人（你）', text: '这个数字对不上，我记得不是 37%。', state: '需要你回答', unread: true, q: '我手上有两份资料，一份写 37%，一份写 32%。镜头里该用哪个？' }]
    }));
  },

  /* 视频文件缺失时的兜底：运行时生成指定时长的静音 WAV，让播放时钟和播放键在本地没有成片时也能演示 */
  silentWav(seconds) {
    const rate = 8000, n = Math.max(1, Math.floor(rate * seconds));
    const buf = new ArrayBuffer(44 + n), u = new Uint8Array(buf), dv = new DataView(buf);
    const str = (o, s) => { for (let i = 0; i < s.length; i++) u[o + i] = s.charCodeAt(i); };
    str(0, 'RIFF'); dv.setUint32(4, 36 + n, true); str(8, 'WAVE');
    str(12, 'fmt '); dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true);
    dv.setUint32(24, rate, true); dv.setUint32(28, rate, true); dv.setUint16(32, 1, true); dv.setUint16(34, 8, true);
    str(36, 'data'); dv.setUint32(40, n, true); u.fill(128, 44);
    return URL.createObjectURL(new Blob([buf], { type: 'audio/wav' }));
  }
};
})();
