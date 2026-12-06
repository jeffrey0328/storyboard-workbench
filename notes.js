/* 意见列表、未读标记，以及真实网页的草稿和送达。 */
(function () {
'use strict';
const E = window.E;
if (!E) return;
const API = window.SBW;
const esc = window.escapeText;
const statuses = ['待处理', '已处理', '需要你回答'];
const panel = new URLSearchParams(location.search).get('panel') === '1';
const id = E.edit.id;
const read = new Set();
const pending = new Map();
const messages = new Map();
let saves = Promise.resolve();
let savedVersion = 0, writing = false, sending = false;
let pollTimer, draftTimer, polling = false, stopped = false;
let loaded = false, loadError = '';

function noteHtml(n, k) {
  const status = API.offline ? n.state : n.status;
  const chip = statuses.includes(status) ? '<span class="ns ' + status + '">' + status + '</span>' : '';
  const question = API.offline ? n.q : n.question;
  return '<div class="note"><div class="who">' + esc(API.offline ? n.who : n.author) + chip + '</div>' + esc(n.text) +
    (status === '需要你回答' && question ? '<p class="q"><b>智能体问：</b>' + esc(question) + '</p>' : '') +
    (API.offline && status === '需要你回答' ? '<div class="reply"><input aria-label="回答" placeholder="写下你的回答"><button data-k="' + k + '">回答</button></div>' : '') +
    (API.offline && n.reply ? '<p class="q" style="border-color:var(--teal)"><b>你的回答：</b>' + esc(n.reply) + '</p>' : '') + '</div>';
}

function unreadOf(uid) {
  const who = window.me();
  return (E.notes[uid] || []).filter(n => API.offline ? n.unread : n.author !== who && !read.has(n.id)).length;
}
const badgeLabel = n => n + ' 条未读新意见';
const unreadHtml = uid => {
  const n = unreadOf(uid);
  return n ? '<i class="ub" aria-label="' + badgeLabel(n) + '">' + n + '</i>' : '';
};
function updateBadges() {
  E.shots.forEach((shot, i) => {
    const uid = shot.id;
    const n = unreadOf(uid);
    const button = document.querySelector('#shot' + CSS.escape(uid) + ' .nbtn');
    const label = '查看镜头 ' + (i + 1) + ' 的意见' + (n ? '（' + n + ' 条未读）' : '');
    if (button && button.getAttribute('aria-label') !== label) button.setAttribute('aria-label', label);
    const frame = document.querySelector('.mc[data-uid="' + CSS.escape(uid) + '"] .mc-frame');
    for (const host of [button, frame]) {
      if (!host) continue;
      const badge = host.querySelector('.ub');
      if (badge && !n) badge.remove();
      else if (!badge && n) host.insertAdjacentHTML('beforeend', unreadHtml(uid));
      else if (badge && badge.textContent !== String(n)) {
        badge.textContent = n;
        badge.setAttribute('aria-label', badgeLabel(n));
      }
    }
  });
}

function markRead(uid) {
  for (const n of E.notes[uid] || []) {
    if (API.offline) n.unread = false;
    else read.add(n.id);
  }
  updateBadges();
}

function refresh() {
  if (E.open !== null) markRead(E.open);
  else updateBadges();
  window.ShotSheet.refreshNotes();
}

function handleExpired(error) {
  if (error.status !== 401) return false;
  // Keep the page's undo history available while the owner signs back in.
  if (E.hasShotWork()) return false;
  stop();
  location.replace('/index.html');
  return true;
}

async function poll() {
  if (polling || writing || stopped) return;
  polling = true;
  const version = savedVersion;
  try {
    const rows = await API.getComments(id);
    // A read started before a write may still contain its old draft or status.
    if (stopped || version !== savedVersion) return;
    const drafts = new Map();
    const sent = Object.create(null);
    for (const row of rows) {
      if (row.state === 'draft') drafts.set(row.shot, row.text);
      if (row.state === 'sent') (sent[row.shot] ||= []).push(row);
    }
    for (const shot of E.shots) {
      if (!pending.has(shot.id)) E.draft[shot.id] = drafts.get(shot.id) || '';
    }
    E.notes = sent;
    loaded = true;
    loadError = '';
  } catch (error) {
    if (stopped || handleExpired(error)) return;
    loadError = error.status === 401 ? '请在另一个标签页登录后回到这里。' : '暂时无法读取意见，正在重试。';
  } finally {
    polling = false;
  }
  refresh();
}

function start() {
  poll();
  pollTimer = setInterval(poll, 3000);
  addEventListener('pagehide', stop, { once: true });
}

function stop() {
  stopped = true;
  clearInterval(pollTimer);
  clearTimeout(draftTimer);
}

// Serialize all writes for this edit. Batch sending runs in the same queue as autosave.
function write(action) {
  const next = saves.then(async () => {
    if (stopped) return;
    writing = true;
    savedVersion++;
    try { await action(); }
    finally { writing = false; }
  });
  saves = next.catch(() => {});
  return next;
}

function message(uid, text) {
  messages.set(uid, text);
  window.ShotSheet.refreshFeedback();
}

function input(uid, text) {
  E.draft[uid] = text;
  pending.set(uid, { text });
  message(uid, '');
  if (panel) return;
  clearTimeout(draftTimer);
  draftTimer = setTimeout(flush, 400);
}

async function saveDrafts() {
  let success = true;
  for (const [uid, draft] of [...pending]) {
    if (stopped) return false;
    if (pending.get(uid) !== draft) continue;
    try {
      await API.saveComment(id, uid, draft.text, false);
      if (pending.get(uid) !== draft) continue;
      pending.delete(uid);
      message(uid, draft.text.trim() ? '草稿已保存' : '草稿已清空');
    } catch (error) {
      if (handleExpired(error)) return false;
      message(uid, '草稿未保存：' + error.message);
      success = false;
    }
  }
  return success;
}

function flush() {
  if (panel || !pending.size) return;
  clearTimeout(draftTimer);
  write(saveDrafts);
}

function showSent(rows) {
  for (const row of rows) {
    const notes = E.notes[row.shot] ||= [];
    if (!notes.some(note => note.id === row.id)) notes.push(row);
    read.add(row.id);
    if (!pending.has(row.shot)) {
      E.draft[row.shot] = '';
      message(row.shot, '');
      window.ShotSheet.syncDraft(row.shot);
    }
  }
  refresh();
}

async function send(uid) {
  if (sending || stopped) return;
  const text = E.draft[uid] || '';
  if (panel && !text.trim()) return window.toast('先写下意见');
  const draft = pending.get(uid);
  sending = true;
  message(uid, '正在发送…');
  try {
    await write(async () => {
      let rows;
      if (panel) {
        const { comment } = await API.saveComment(id, uid, text, true);
        if (pending.get(uid) === draft) pending.delete(uid);
        rows = [comment];
      } else {
        while (pending.size) {
          if (!await saveDrafts()) {
            if (!stopped) message(uid, '意见未发送：请重试保存草稿。');
            return;
          }
        }
        ({ comments: rows } = await API.sendComments(id));
      }
      showSent(rows);
      message(uid, rows.length ? '意见已发送' : '没有可发送的草稿');
      window.toast(rows.length ? '意见已发送' : '没有可发送的草稿');
    });
  } catch (error) {
    if (!handleExpired(error)) {
      message(uid, '意见未发送：' + error.message);
      window.toast('意见未发送，请重试');
    }
  } finally {
    sending = false;
    window.ShotSheet.refreshFeedback();
  }
}

window.noteHtml = noteHtml;
window.unreadOf = unreadOf;
window.unreadHtml = unreadHtml;
window.ShotNotes = {
  start, markRead, panel, input, flush, send,
  get loaded() { return loaded; },
  get loadError() { return loadError; },
  get sending() { return sending; },
  messageOf: uid => messages.get(uid) || ''
};
})();
