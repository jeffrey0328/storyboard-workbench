(function () {
'use strict';
const P = window.PROTO, E = window.E, D = P.total;
const $ = id => document.getElementById(id);
let asking = false;

/* ---------- 提交审阅条：通过、要求修改 ---------- */
function setStatus(s, msg) { if (!window.netGuard()) return; E.status = s; E.edit.status = s; asking = false; window.renderStatus(); if (msg) window.toast(msg); }
window.renderStatus = () => {
  const st = E.status, chip = $('ed-status'), bar = $('rbar');
  chip.textContent = st; chip.className = 'st s-' + st;
  if (window.mStatus) window.mStatus();
  /* 审阅条：主人照旧；可审阅成员也看得到（能通过或要求修改）；可查看成员纯只读，没有审阅条 */
  bar.className = 'rbar' + (st === '待审阅' ? '' : ' quiet');
  bar.hidden = !(E.edit && window.canReview(E.edit));
  if (st === '待审阅' && asking) {
    bar.innerHTML = '<span class="msg">要改什么？（可以不填，直接在镜头上写意见也行）</span><input id="rb-why" aria-label="要求修改的说明" placeholder="例如：节奏再快一点"><button class="no" id="rb-send">确认要求修改</button><button class="ghost" id="rb-cancel">先不</button>';
    $('rb-send').onclick = () => setStatus('返工中', '已要求修改，剪辑变成“返工中”，退回重剪');
    $('rb-cancel').onclick = () => { asking = false; window.renderStatus(); };
  } else if (st === '待审阅') {
    bar.innerHTML = '<span class="msg">智能体提交了这一版，等你审阅。</span><button class="ok" id="rb-ok">通过</button><button class="no" id="rb-no">要求修改</button>';
    $('rb-ok').onclick = () => setStatus('已通过', '已通过，剪辑变成“已通过”');
    $('rb-no').onclick = () => { asking = true; window.renderStatus(); };
  } else {
    const t = { '返工中': '已要求修改，智能体正在重剪；重新提交后这里会再出现“通过”和“要求修改”。', '已通过': '这一版已通过。', '规划中': '还在规划中；智能体提交后，这里会出现“通过”和“要求修改”。' };
    bar.innerHTML = '<span class="msg">' + t[st] + '</span>';
  }
};
$('demo-resubmit').onclick = () => { if (!window.netGuard()) return; if (E.edit) setStatus('待审阅', '智能体重新提交了，剪辑变成“待审阅”'); else window.toast('先打开一个剪辑'); };
$('demo-agent').onclick = () => {
  if (!window.netGuard()) return;
  if (!E.edit) return window.toast('先打开一个剪辑');
  let n = 0; Object.values(E.notes).forEach(l => l.forEach(x => { if (x.state === '待处理') { x.state = '已处理'; n++; } }));
  E.render(); window.toast(n ? '智能体处理了 ' + n + ' 条意见，状态变成“已处理”' : '没有“待处理”的意见了');
};

/* ---------- 假的播放：时间走、播放头跟着动、卡片跟随 ---------- */
$('vplay').onclick = () => { E.playing = !E.playing; $('vplay').textContent = E.playing ? '❚❚' : '▶'; };
$('edit').addEventListener('click', ev => {
  if (!ev.target.closest('.tl') || ev.target.closest('button,.blk,.cut')) return;
  const box = $('ruler').getBoundingClientRect(), t = (ev.clientX - box.left) / box.width * D;
  if (t >= 0 && t <= D) E.seek(t);
});
let last = 0, lastShot = 0;
function tick(ts) {
  const dt = Math.min(0.1, (ts - last) / 1000); last = ts;
  if (window.S.screen === 'edit') {
    if (E.playing) { E.t += dt; if (E.t >= D) E.t = 0; }
    document.querySelectorAll('[data-head]').forEach(h => { h.style.left = (E.t / D * 100) + '%'; });
    const sc = $('tlscroll'), hx = E.t / D * $('tlin').offsetWidth;
    if (E.playing && sc.offsetParent && (hx < sc.scrollLeft + 10 || hx > sc.scrollLeft + sc.clientWidth - 30)) sc.scrollLeft = Math.max(0, hx - sc.clientWidth * 0.3);
    if (window.mTick) window.mTick();
    $('vtime').textContent = E.t.toFixed(1) + ' / ' + D + ' 秒';
    const cur = E.shots.find(s => E.t >= s.s && E.t < s.e);
    document.querySelectorAll('.shot').forEach(el => el.classList.toggle('on', cur && el.id === 'shot' + cur.id));
    if (cur && cur.id !== lastShot) { lastShot = cur.id; if ($('follow').checked && (E.playing || !$('app').classList.contains('narrow'))) window.revealShot(cur.id); }
  }
  requestAnimationFrame(tick);
}
requestAnimationFrame(tick);
})();
