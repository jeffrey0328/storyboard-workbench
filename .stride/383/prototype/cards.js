(function () {
'use strict';
const P = window.PROTO, E = window.E;
const $ = id => document.getElementById(id);
const app = $('app');
const cover = h => 'linear-gradient(160deg,hsl(' + h + ' 45% 34%),hsl(' + ((h + 40) % 360) + ' 35% 14%))';

window.revealShot = uid => {
  const el = $('shot' + uid); if (!el) return;
  const box = app.classList.contains('narrow') ? $('edit') : $('shots');
  const b = box.getBoundingClientRect(), r = el.getBoundingClientRect();
  if (r.top >= b.top && r.bottom <= b.bottom) return;
  box.scrollTo({ top: box.scrollTop + (r.top - b.top), behavior: 'smooth' });
};

function cardHtml(s, i, n) {
  const sfxHere = P.sfx.filter(x => x.t >= s.s && x.t < s.e + 0.2);
  const sfxBtns = sfxHere.length ? sfxHere.map(x => '<button class="sfx" data-k="' + x.k + '">▶ ' + x.t.toFixed(1) + 's ' + P.sfxName[x.k] + '</button>').join('') : '无';
  return '<div class="frame" style="background:' + cover(s.hue) + '">' + (i + 1) + '</div>' +
    '<div class="info"><h2>镜头 ' + (i + 1) + ' · ' + s.title + '<span class="badge ' + (s.pip ? 'pip' : '') + '">' + s.form + '</span></h2>' +
    '<div class="time"><span class="ro">' + s.s.toFixed(1) + '–' + s.e.toFixed(1) + ' 秒</span>' +
    '<span class="own">起 <input data-f="s" aria-label="镜头' + (i + 1) + '起始秒" value="' + s.s.toFixed(1) + '"' + (i === 0 ? ' disabled' : '') + '> 止 <input data-f="e" aria-label="镜头' + (i + 1) + '结束秒" value="' + s.e.toFixed(1) + '"> 秒</span></div>' +
    '<div class="cctl own"><button data-op="up"' + (i === 0 ? ' disabled' : '') + '>↑ 上移</button><button data-op="down"' + (i === n - 1 ? ' disabled' : '') + '>↓ 下移</button><button data-op="add">＋ 在后面新增</button><button class="del" data-op="del">删除</button></div>' +
    '<div class="cells"><div class="cell"><b>字幕</b>' + s.sub + '</div><div class="cell"><b>音效</b>' + sfxBtns + '</div><div class="cell"><b>用意</b>' + s.why + '</div></div>' +
    '<div class="marks">镜头状态：' + ['待改', '已改', '通过'].map(m => '<button class="' + m + (s.mark === m ? ' on' : '') + '" data-mark="' + m + '">' + m + '</button>').join('') + '</div>' +
    '<div class="notes"></div>' +
    '<textarea data-uid="' + s.id + '" placeholder="写意见（先存成草稿，点最下面的“发送意见”才会发出）"></textarea></div>';
}

window.renderCards = () => {
  const wrap = $('shots'), top = wrap.scrollTop, n = E.shots.length;
  wrap.innerHTML = '';
  E.shots.forEach((s, i) => {
    const el = document.createElement('section'); el.className = 'shot' + (E.fresh === s.id ? ' new' : ''); el.id = 'shot' + s.id;
    el.innerHTML = cardHtml(s, i, n);
    wrap.appendChild(el);
    el.querySelectorAll('.time input').forEach(inp => inp.onchange = () => {
      const v = parseFloat(inp.value.replace(',', '.'));
      if (!E.setBoundary(inp.dataset.f === 's' ? i : i + 1, v)) {
        inp.classList.add('bad'); window.toast('每镜至少 0.5 秒，不能越过相邻镜头，最长 60 秒');
        setTimeout(() => { inp.classList.remove('bad'); inp.value = (inp.dataset.f === 's' ? s.s : s.e).toFixed(1); }, 900);
      }
    });
    el.querySelectorAll('[data-op]').forEach(b => b.onclick = () => {
      const op = b.dataset.op;
      if (op === 'up') E.move(i, -1); else if (op === 'down') E.move(i, 1); else if (op === 'add') E.add(i); else E.del(i);
    });
    window.fillNotes(el, s);
  });
  window.addSendBar(wrap);
  E.fresh = 0;
  wrap.scrollTop = top;
};

document.addEventListener('click', e => {
  const b = e.target.closest('.sfx'); if (b) window.beep(b.dataset.k);
});
})();
