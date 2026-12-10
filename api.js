/* HTTP pages use the backend exclusively. Only file:// loads the offline demo. */
(function () {
'use strict';
const offline = location.protocol === 'file:';
const connectionError = '无法连接到工作台，请检查连接后重试。';
const editScripts = ['edit.js', 'cards.js', 'notes.js', 'sheet.js', 'drag.js', 'wheel.js', 'split.js', 'medit.js'];

async function request(path, method = 'GET', data) {
  const options = { method, credentials: 'same-origin', cache: 'no-store' };
  if (data !== undefined) {
    options.headers = { 'Content-Type': 'application/json' };
    options.body = JSON.stringify(data);
  }
  let response;
  try {
    response = await fetch('/api/' + path, options);
  } catch (error) {
    throw new Error(connectionError);
  }
  const result = await response.json().catch(() => null);
  if (!response.ok || !result) {
    const error = new Error(result?.error || '工作台暂时无法完成请求，请重试。');
    error.status = response.status;
    throw error;
  }
  return result;
}

const segment = value => encodeURIComponent(value).replace(/'/g, '%27');
const editPath = id => 'edits/' + segment(id);
const mediaBase = id => '/media/' + segment(id) + '/';
// Treat paths in edit data as filenames under this edit, never as URLs.
function mediaPath(path) {
  const parts = path.split('/');
  if (parts.some(part => !part || part === '.' || part === '..' || part.includes('\\'))) return '';
  return parts.map(segment).join('/');
}

function loadScript(name) {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = name;
    script.onload = resolve;
    script.onerror = () => reject(new Error('页面资源未能载入，请重试。'));
    document.head.appendChild(script);
  });
}

window.escapeText = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
window.SBW = {
  offline,
  pendingWrite: '此功能尚未接入后台。',
  me: () => request('auth/me'),
  login: (name, password) => request('auth/login', 'POST', { name, password }),
  register: (name, password) => request('auth/register', 'POST', { name, password }),
  rename: name => request('auth/me', 'PATCH', { name }),
  changePassword: (old_password, new_password) => request('auth/password', 'POST', { old_password, new_password }),
  logout: () => request('auth/logout', 'POST'),
  createInvite: edits => request('invites', 'POST', { edits }),
  invite: token => request('invites/' + segment(token)),
  redeem: (token, name, password) => request('invites/' + segment(token) + '/redeem', 'POST', { name, password }),
  invitees: () => request('invitees'),
  setInviteeEdits: (uid, edits) => request('invitees/' + segment(uid), 'PATCH', { edits }),
  removeInvitee: uid => request('invitees/' + segment(uid), 'DELETE'),
  editMembers: id => request(editPath(id) + '/members'),
  setMemberLevel: (id, uid, level) => request(editPath(id) + '/members/' + segment(uid), 'PATCH', { level }),
  kickMember: (id, uid) => request(editPath(id) + '/members/' + segment(uid), 'DELETE'),
  agents: () => request('agents'),
  addAgent: (name, callbackUrl, edits) => request('agents', 'POST', { name, callback_url: callbackUrl, edits }),
  removeAgent: id => request('agents/' + segment(id), 'DELETE'),
  setAgentEdits: (id, edits) => request('agents/' + segment(id), 'PATCH', { edits }),
  setAvatar: data => request('auth/avatar', 'PUT', { data }),
  avatarUrl: (uid, stamp) => '/api/auth/avatar/' + segment(uid) + (stamp ? '?t=' + encodeURIComponent(stamp) : ''),
  listEdits: () => request('edits'),
  createEdit: title => request('edits', 'POST', { title }),
  getEdit: id => request(editPath(id)),
  updateEdit: (id, change) => request(editPath(id), 'PATCH', change),
  reviewEdit: (id, action) => request(editPath(id) + '/review', 'POST', { action }),
  getComments: async id => (await request(editPath(id) + '/comments')).comments,
  saveComment: (id, shot, text, send) => request(editPath(id) + '/comments', 'POST', { shot, text, send }),
  sendComments: id => request(editPath(id) + '/comments/send', 'POST'),
  mediaBase,
  frame: (base, name) => base + 'frames/' + segment(name) + '.jpg',
  mediaPath,
  editScripts,
  async loadEditPage() {
    for (const name of editScripts) {
      await loadScript(name);
    }
  }
};
if (!offline) {
  document.documentElement.classList.add('server-page');
  // A restored history entry may predate logout or a change of account.
  addEventListener('pageshow', event => { if (event.persisted) location.reload(); });
}
})();
