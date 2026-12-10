/* 分镜工作台 service worker（任务 409 外壳＋任务 410 离线缓存，决策 T12/T13）。
   - 外壳（两个页面、样式、脚本、音效、图标、manifest）在 install 时全部预缓存；
     发新版后浏览器重新校验 sw.js，内容一变就装新 worker：skipWaiting 立即接管、
     clients.claim 让已打开的窗口也归新 worker 管，activate 清掉旧版本缓存。
   - 登录看过/播放过的剪辑自动缓存（cache-on-view）：视频、截图、剪辑资料与意见
     按账号存进各自的命名空间缓存（sbw-u-<账号名>），换账号互不共享；账号身份从
     登录/注册/me 的响应里认出（后台接口不返回账号编号，显示名全库唯一），改名时
     把旧命名空间整体搬过去，退出后不再供任何缓存。
   - 媒体整文件存储：联网时视频不论 Range 一律取整文件入缓存，播放的 Range 请求
     从整文件合成 206；截图联网时网络优先并刷新缓存。断网时全部回缓存。
     剪辑资料快照变化（智能体重剪重传）时作废旧版本媒体；视频另有 1 字节 Range
     探针核对总大小，防止同一天重渲染、资料没变但片子换了的情况。
   - 容量上限（默认 2 GB）按整条剪辑做 LRU：超限时最久未看的先清，手动保留
     （pinned）的不清；缓存管理数据接口经 postMessage 暴露给页面（任务 29 用）。
   - 接口写操作（POST/PATCH/PUT/DELETE）永不缓存；断网时返回「需要联网」的中文
     错误。读接口联网时网络优先并留快照，断网时回本账号快照：首页列表只保留
     已缓存（看过视频）的剪辑。
   - 导航请求先走网络，断网失败时回落到缓存的外壳，应用不白屏并显示离线提示；
     其余静态资源缓存优先。sw.js 自身不进预缓存：浏览器总会重新校验它。 */
'use strict';
const CACHE = 'sbw-v3';
const META_CACHE = 'sbw-meta';
const META_KEY = '/__sbw/meta';
const USER_PREFIX = 'sbw-u-';
const DEFAULT_CAP = 2 * 1024 * 1024 * 1024; // 2 GB，与原型一致
const OFFLINE_WRITE = '离线中：这一步需要联网，恢复网络后再试。';
const PROBE_TTL = 10000; // 视频大小探针的最短间隔，播放中的连续 Range 不再重复探
const SHELL = [
  '/index.html', '/edit.html',
  '/base.css', '/auth.css', '/home.css', '/edit.css',
  '/m-auth.css', '/m-home.css', '/m-edit.css',
  '/api.js', '/ui.js', '/home.js', '/mhome.js', '/mauth.js',
  '/edit.js', '/cards.js', '/notes.js', '/sheet.js',
  '/drag.js', '/wheel.js', '/split.js', '/medit.js',
  '/sfx/card.wav', '/sfx/tick.wav', '/sfx/whoosh.wav',
  '/manifest.webmanifest',
  '/icons/icon-192.png', '/icons/icon-512.png', '/icons/apple-touch-icon.png',
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE)
      .then(cache => cache.addAll(SHELL))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key !== CACHE && key !== META_CACHE && !key.startsWith(USER_PREFIX)) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

/* ---------- 小工具 ---------- */
const jsonResponse = (status, obj) => new Response(JSON.stringify(obj), {
  status, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
});
const byteSize = text => new Blob([text]).size;
const userCacheName = name => USER_PREFIX + encodeURIComponent(name);
const editOfPath = path => decodeURIComponent(path.split('/')[2] || '');
const isFramePath = path => path.includes('/frames/');

/* ---------- 元数据：当前账号、容量、各账号的剪辑缓存账本 ----------
   存在 sbw-meta 缓存里的一条 JSON；所有读改写串成一条队列，避免并发互相覆盖。 */
let metaQueue = Promise.resolve();
async function loadMeta() {
  const cache = await caches.open(META_CACHE);
  const hit = await cache.match(META_KEY);
  if (hit) {
    try { return await hit.json(); } catch (error) { /* 损坏就重建 */ }
  }
  return { currentUser: null, cap: DEFAULT_CAP, users: {} };
}
async function saveMeta(meta) {
  const cache = await caches.open(META_CACHE);
  await cache.put(META_KEY, jsonResponse(200, meta));
}
function mutateMeta(fn) {
  const run = metaQueue.then(async () => {
    const meta = await loadMeta();
    const result = await fn(meta);
    await saveMeta(meta);
    return result;
  });
  metaQueue = run.catch(() => {});
  return run;
}
const readMeta = () => metaQueue.then(loadMeta);
function userBook(meta, name) {
  if (!meta.users[name]) meta.users[name] = { edits: {}, overhead: {} };
  return meta.users[name];
}
function editBook(meta, name, eid) {
  const u = userBook(meta, name);
  if (!u.edits[eid]) u.edits[eid] = {
    title: '', status: '', version: 0, size: 0, lastView: 0,
    pinned: false, watched: false, cachedAt: Date.now(), files: {},
  };
  return u.edits[eid];
}
const editSize = e => Object.values(e.files).reduce((a, b) => a + b, 0);
function totalUsage(meta) {
  let total = 0;
  for (const u of Object.values(meta.users)) {
    total += Object.values(u.overhead).reduce((a, b) => a + b, 0);
    for (const e of Object.values(u.edits)) total += editSize(e);
  }
  return total;
}
/* LRU：超上限时按整条剪辑清，最久未看的先清；保留（pinned）的豁免。 */
async function evict(meta) {
  let total = totalUsage(meta);
  if (total <= meta.cap) return;
  const candidates = [];
  for (const [name, u] of Object.entries(meta.users)) {
    for (const [eid, e] of Object.entries(u.edits)) {
      if (!e.pinned) candidates.push({ name, eid, e });
    }
  }
  candidates.sort((a, b) => (a.e.lastView || 0) - (b.e.lastView || 0));
  for (const item of candidates) {
    if (total <= meta.cap) break;
    const cache = await caches.open(userCacheName(item.name));
    for (const key of Object.keys(item.e.files)) await cache.delete(key);
    total -= editSize(item.e);
    delete meta.users[item.name].edits[item.eid];
  }
}
async function setCurrentUser(name) {
  await mutateMeta(meta => {
    meta.currentUser = name || null;
    if (name) userBook(meta, name);
  });
}

/* ---------- 账号身份：从认证响应里认出当前账号 ---------- */
async function noteIdentity(path, resp) {
  let data = null;
  try { data = await resp.json(); } catch (error) { return; }
  const name = data && data.user && data.user.name;
  if (path === '/api/auth/logout') { await setCurrentUser(null); return; }
  if (!name) return;
  if (path === '/api/auth/me' && resp.status === 200) {
    // 改名：把旧命名空间整体搬到新名字下，缓存跟着账号走。
    const meta = await readMeta();
    const old = meta.currentUser;
    if (old && old !== name && meta.users[old]) {
      const from = await caches.open(userCacheName(old));
      const to = await caches.open(userCacheName(name));
      for (const req of await from.keys()) await to.put(req, await from.match(req));
      await caches.delete(userCacheName(old));
      await mutateMeta(m => {
        m.users[name] = m.users[old];
        delete m.users[old];
        m.currentUser = name;
      });
      return;
    }
  }
  await setCurrentUser(name);
}

/* ---------- 读接口快照：联网网络优先，成功后留进本账号命名空间 ---------- */
async function putSnapshot(name, key, body) {
  const cache = await caches.open(userCacheName(name));
  await cache.put(key, new Response(body, { headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } }));
  return byteSize(body);
}
async function cacheApiGet(path, resp) {
  const segs = path.split('/').filter(Boolean);
  if (path === '/api/auth/me') {
    const body = await resp.clone().text();
    let data = null;
    try { data = JSON.parse(body); } catch (error) { return; }
    const name = data && data.user && data.user.name;
    if (!name) return;
    await setCurrentUser(name);
    await mutateMeta(async meta => {
      const u = userBook(meta, name);
      u.overhead[path] = await putSnapshot(name, path, body);
    });
    return;
  }
  const name = (await readMeta()).currentUser;
  if (!name) return;
  if (path === '/api/edits') {
    const body = await resp.clone().text();
    await mutateMeta(async meta => {
      const u = userBook(meta, name);
      u.overhead[path] = await putSnapshot(name, path, body);
    });
    return;
  }
  if (segs[1] === 'edits' && segs.length === 3) {
    const eid = decodeURIComponent(segs[2]);
    const body = await resp.clone().text();
    await mutateMeta(async meta => {
      const e = editBook(meta, name, eid);
      const cache = await caches.open(userCacheName(name));
      const old = await cache.match(path);
      const oldBody = old ? await old.text() : null;
      // 只比较镜头资料本身：改状态、审阅、改名、写意见不作废媒体；
      // 重剪重传（资料变化）才作废。资料没变但片子重渲染的情况由大小探针兜底。
      const mediaSig = text => {
        try { return JSON.stringify(JSON.parse(text).edit); }
        catch (error) { return text; }
      };
      if (oldBody !== null && mediaSig(oldBody) !== mediaSig(body)) {
        e.version++;
        for (const key of Object.keys(e.files)) {
          if (key.startsWith('/media/')) { await cache.delete(key); delete e.files[key]; }
        }
      }
      try {
        const rec = JSON.parse(body);
        e.title = rec.title || e.title;
        e.status = rec.status || e.status;
      } catch (error) { /* 非 JSON 不记账 */ }
      e.files[path] = await putSnapshot(name, path, body);
      e.size = editSize(e);
    });
    return;
  }
  if (segs[1] === 'edits' && segs.length === 4 && segs[3] === 'comments') {
    const eid = decodeURIComponent(segs[2]);
    const body = await resp.clone().text();
    await mutateMeta(async meta => {
      const e = editBook(meta, name, eid);
      e.files[path] = await putSnapshot(name, path, body);
      e.size = editSize(e);
    });
  }
}

/* ---------- 断网时的读接口：回本账号快照 ---------- */
async function offlineApi(path) {
  const meta = await readMeta();
  const name = meta.currentUser;
  const cache = name ? await caches.open(userCacheName(name)) : null;
  const segs = path.split('/').filter(Boolean);
  if (path === '/api/auth/me') {
    const hit = cache && await cache.match(path);
    return hit || jsonResponse(401, { error: '请先登录' });
  }
  if (path === '/api/edits') {
    const hit = cache && await cache.match(path);
    if (!hit) return jsonResponse(503, { error: OFFLINE_WRITE });
    let data = null;
    try { data = await hit.json(); } catch (error) { return jsonResponse(503, { error: OFFLINE_WRITE }); }
    const book = name && meta.users[name] ? meta.users[name].edits : {};
    // 离线首页只列已缓存（看过视频且还在缓存里）的剪辑。
    const edits = (data.edits || []).filter(row => book[row.id] && book[row.id].watched);
    return jsonResponse(200, { edits });
  }
  if (segs[1] === 'edits' && (segs.length === 3 || (segs.length === 4 && segs[3] === 'comments'))) {
    const hit = cache && await cache.match(path);
    if (hit) return hit;
    return jsonResponse(503, { error: segs.length === 3 ? '离线中：这条剪辑还没有缓存，需要联网查看。' : '离线中：意见需要联网读取。' });
  }
  return jsonResponse(503, { error: OFFLINE_WRITE });
}

async function handleApi(event, url) {
  const req = event.request;
  const path = url.pathname;
  if (req.method !== 'GET') {
    try {
      const resp = await fetch(req);
      if (resp.ok && (path.startsWith('/api/auth/') || path.includes('/redeem'))) {
        await noteIdentity(path, resp.clone());
      }
      return resp;
    } catch (error) {
      return jsonResponse(503, { error: OFFLINE_WRITE });
    }
  }
  try {
    const resp = await fetch(req);
    if (resp.ok) await cacheApiGet(path, resp.clone());
    return resp;
  } catch (error) {
    return offlineApi(path);
  }
}

/* ---------- Range 合成：整文件切片出 206 ---------- */
function rangeResponse(buf, range, ctype) {
  const total = buf.byteLength;
  const m = /^bytes=(\d*)-(\d*)$/.exec((range || '').trim());
  const invalid = () => new Response(null, {
    status: 416, headers: { 'Content-Range': 'bytes */' + total, 'Accept-Ranges': 'bytes', 'Content-Length': '0' },
  });
  if (!m || (m[1] === '' && m[2] === '')) return invalid();
  let start, end;
  if (m[1] === '') {
    const n = Math.min(+m[2], total);
    if (!n) return invalid();
    start = total - n; end = total - 1;
  } else {
    start = +m[1];
    end = m[2] === '' ? total - 1 : Math.min(+m[2], total - 1);
  }
  if (start >= total || start > end) return invalid();
  const slice = buf.slice(start, end + 1);
  return new Response(slice, {
    status: 206,
    headers: {
      'Content-Type': ctype, 'Content-Range': 'bytes ' + start + '-' + end + '/' + total,
      'Accept-Ranges': 'bytes', 'Content-Length': String(slice.byteLength),
    },
  });
}
async function serveCached(hit, range) {
  if (!range) return hit;
  const buf = await hit.arrayBuffer();
  return rangeResponse(buf, range, hit.headers.get('Content-Type') || 'application/octet-stream');
}

/* ---------- 媒体：整文件入缓存，Range 从缓存合成 ---------- */
const probes = new Map(); // path -> { t, total }
async function videoStillFresh(path, cachedTotal) {
  const known = probes.get(path);
  if (known && Date.now() - known.t < PROBE_TTL) return true;
  try {
    const resp = await fetch(path, { credentials: 'same-origin', headers: { Range: 'bytes=0-0' } });
    let total = null;
    if (resp.status === 206) {
      const m = /\/(\d+)\s*$/.exec(resp.headers.get('Content-Range') || '');
      if (m) total = +m[1];
    } else if (resp.ok) {
      total = +(resp.headers.get('Content-Length') || 0) || null;
    }
    if (resp.ok) probes.set(path, { t: Date.now(), total });
    if (total === null) return true; // 探不到就信缓存
    return total === cachedTotal;
  } catch (error) {
    return null; // 网络不可用：回缓存
  }
}
async function storeMediaFile(meta, name, eid, path, key, buf, ctype, watched) {
  const e = editBook(meta, name, eid);
  const cache = await caches.open(userCacheName(name));
  for (const oldKey of Object.keys(e.files)) {
    if (oldKey.startsWith(path + '?v=')) { await cache.delete(oldKey); delete e.files[oldKey]; }
  }
  await cache.put(key, new Response(buf, {
    headers: { 'Content-Type': ctype, 'Content-Length': String(buf.byteLength), 'X-Sbw-Total': String(buf.byteLength) },
  }));
  e.files[key] = buf.byteLength;
  e.size = editSize(e);
  if (watched) { e.watched = true; e.lastView = Date.now(); }
  await evict(meta);
}
async function touchView(name, eid) {
  await mutateMeta(meta => {
    const e = editBook(meta, name, eid);
    e.watched = true;
    e.lastView = Date.now();
  });
}

async function handleMedia(event, url) {
  const req = event.request;
  const path = url.pathname;
  if (req.method !== 'GET') {
    try { return await fetch(req); } catch (error) { return jsonResponse(503, { error: OFFLINE_WRITE }); }
  }
  const meta = await readMeta();
  const name = meta.currentUser;
  if (!name) return fetch(req); // 未登录：不缓存，原样走网络
  const eid = editOfPath(path);
  const cache = await caches.open(userCacheName(name));
  const book = meta.users[name] && meta.users[name].edits[eid];
  const version = book ? book.version : 0;
  const key = path + '?v=' + version;
  const range = req.headers.get('Range');
  const frame = isFramePath(path);

  if (frame) {
    // 截图：联网网络优先并刷新缓存；断网回缓存。
    try {
      const resp = await fetch(req);
      if (resp.ok) {
        const buf = await resp.clone().arrayBuffer();
        const ctype = resp.headers.get('Content-Type') || 'image/jpeg';
        await mutateMeta(m => storeMediaFile(m, name, eid, path, key, buf, ctype, false));
      }
      return resp;
    } catch (error) {
      const hit = await cache.match(key);
      if (hit) return hit;
      throw error;
    }
  }

  // 视频等大文件：整文件存储，Range 合成。
  const hit = await cache.match(key);
  if (hit) {
    const cachedTotal = +(hit.headers.get('X-Sbw-Total') || 0) || (await hit.clone().arrayBuffer()).byteLength;
    const fresh = await videoStillFresh(path, cachedTotal);
    if (fresh !== false) {
      await touchView(name, eid);
      return serveCached(hit, range);
    }
  }
  try {
    const resp = await fetch(path, { credentials: 'same-origin' }); // 不带 Range：取整文件
    if (resp.ok && resp.status === 200) {
      const buf = await resp.clone().arrayBuffer();
      const ctype = resp.headers.get('Content-Type') || 'application/octet-stream';
      await mutateMeta(m => storeMediaFile(m, name, eid, path, key, buf, ctype, true));
      probes.set(path, { t: Date.now(), total: buf.byteLength });
      return range ? rangeResponse(buf, range, ctype) : new Response(buf, {
        status: 200, headers: { 'Content-Type': ctype, 'Accept-Ranges': 'bytes', 'Content-Length': String(buf.byteLength) },
      });
    }
    return resp;
  } catch (error) {
    if (hit) {
      await touchView(name, eid);
      return serveCached(hit, range);
    }
    throw error;
  }
}

/* ---------- 缓存管理数据接口（任务 29 的设置页用） ---------- */
async function clearEdit(meta, name, eid) {
  const u = meta.users[name];
  const e = u && u.edits[eid];
  if (!e) return false;
  const cache = await caches.open(userCacheName(name));
  for (const key of Object.keys(e.files)) await cache.delete(key);
  delete u.edits[eid];
  return true;
}
async function cacheMessage(msg) {
  const meta = await readMeta();
  const name = meta.currentUser;
  if (msg.action === 'list') {
    const u = name && meta.users[name];
    const edits = u ? Object.entries(u.edits).map(([eid, e]) => ({
      id: eid, title: e.title, status: e.status, size: editSize(e),
      lastView: e.lastView, pinned: e.pinned, watched: e.watched, cachedAt: e.cachedAt,
    })).sort((a, b) => (b.lastView || 0) - (a.lastView || 0)) : [];
    return { user: name, cap: meta.cap, used: totalUsage(meta), edits };
  }
  if (!name) throw new Error('请先登录');
  if (msg.action === 'pin') {
    await mutateMeta(m => {
      const e = m.users[name] && m.users[name].edits[msg.id];
      if (e) e.pinned = !!msg.pinned;
    });
    return { ok: true };
  }
  if (msg.action === 'clear') {
    await mutateMeta(m => clearEdit(m, name, msg.id));
    return { ok: true };
  }
  if (msg.action === 'clearAll') {
    await mutateMeta(async m => {
      const u = m.users[name];
      if (!u) return;
      for (const eid of Object.keys(u.edits)) await clearEdit(m, name, eid);
    });
    return { ok: true };
  }
  if (msg.action === 'cap') {
    const cap = Math.max(0, Math.floor(+msg.cap || 0));
    await mutateMeta(async m => { m.cap = cap; await evict(m); });
    return { cap };
  }
  throw new Error('未知的缓存操作');
}
self.addEventListener('message', event => {
  const msg = event.data || {};
  if (msg.type !== 'sbw-cache') return;
  const port = event.ports && event.ports[0];
  if (!port) return;
  event.waitUntil(
    cacheMessage(msg)
      .then(data => port.postMessage({ ok: true, data }))
      .catch(error => port.postMessage({ ok: false, error: String((error && error.message) || error) }))
  );
});

/* ---------- 请求分发 ---------- */
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) { event.respondWith(handleApi(event, url)); return; }
  if (url.pathname.startsWith('/media/')) { event.respondWith(handleMedia(event, url)); return; }
  if (event.request.method !== 'GET') return;
  if (event.request.mode === 'navigate') {
    event.respondWith((async () => {
      try {
        const fresh = await fetch(event.request);
        const cache = await caches.open(CACHE);
        await cache.put(url.pathname, fresh.clone());
        return fresh;
      } catch (error) {
        const cached = await caches.match(url.pathname) || await caches.match('/index.html');
        if (cached) return cached;
        throw error;
      }
    })());
    return;
  }
  event.respondWith((async () => {
    const cached = await caches.match(event.request);
    if (cached) return cached;
    const fresh = await fetch(event.request);
    if (fresh.ok) {
      const cache = await caches.open(CACHE);
      await cache.put(event.request, fresh.clone());
    }
    return fresh;
  })());
});
