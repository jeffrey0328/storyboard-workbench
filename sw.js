/* 分镜工作台 service worker（任务 409）：应用外壳预缓存与静默更新。
   - 外壳（两个页面、样式、脚本、音效、图标、manifest）在 install 时全部预缓存；
   - 发新版后浏览器重新校验 sw.js，内容一变就装新 worker：skipWaiting 立即接管、
     clients.claim 让已打开的窗口也归新 worker 管，activate 清掉旧版本缓存——
     已安装的应用下次打开自动用新版，不需要用户做任何事；
   - 接口与媒体请求（/api/、/media/）一律走网络，不缓存；
   - 导航请求先走网络，断网失败时回落到缓存的外壳，应用不白屏并显示离线提示；
   - 其余静态资源缓存优先。sw.js 自身不进预缓存：浏览器总会重新校验它。 */
'use strict';
const CACHE = 'sbw-v1';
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
      if (key !== CACHE) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

const isApi = path => path.startsWith('/api/') || path.startsWith('/media/');

self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;
  if (event.request.method !== 'GET' || isApi(url.pathname)) return;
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
