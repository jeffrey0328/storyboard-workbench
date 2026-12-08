// Bundle the working pages for Stride's single-file HTML viewer.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '../..');
const read = name => fs.readFileSync(path.join(root, name), 'utf8');
const context = { window: {} };
vm.runInNewContext(read('.stride/383/prototype/data.js'), context);
const prototype = context.window.PROTO;

const rows = prototype.edits.map((edit, index) => {
  const date = new Date();
  date.setDate(date.getDate() - index);
  return { ...edit, displayDate: edit.updated, updated: date.toISOString().slice(0, 10) };
});
const cuts = prototype.cuts.map(cut => ({ ...cut, l: '停顿' }));
const shots = prototype.shots.map(shot => ({ ...shot, frames: [] }));
const edits = Object.fromEntries(rows.map(row => [row.id, {
  title: row.title,
  D: prototype.total,
  shots: row.shots ? shots : [{ ...shots[0], title: '（等智能体补上）' }],
  cards: prototype.cards,
  sfx: prototype.sfx,
  cuts,
  subs: shots.map(shot => [shot.s, shot.e, shot.sub]),
  SFX: prototype.sfxName,
}]));
const audio = Object.fromEntries(Object.keys(prototype.sfxName).map(key => [
  key, 'data:audio/wav;base64,' + fs.readFileSync(path.join(root, 'sfx', key + '.wav')).toString('base64'),
]));

function replace(source, from, to) {
  if (!source.includes(from)) throw new Error(`Preview integration point not found: ${from}`);
  return source.replace(from, () => to);
}

function script(name) {
  if (name === 'edits/index.js') {
    return `window.EDITS = ${JSON.stringify(rows)};
window.PREVIEW_EDITS = ${JSON.stringify(edits)};
window.PREVIEW_AUDIO = ${JSON.stringify(audio)};`;
  }
  let source = read(name);
  if (name === 'home.js') {
    source = replace(source, "'edits/' + it.id + '/edit.js'",
      "'data:text/javascript,' + encodeURIComponent('window.EDIT=' + JSON.stringify(window.PREVIEW_EDITS[it.id]))");
    source = replace(source, '!!m.pinned, archived: !!m.archived',
      'm.pinned ?? e.pinned, archived: m.archived ?? e.archived');
    source = replace(source, "hue: hueOf(e.id), ratioLabel: '16:9', ratioN: 16 / 9",
      'hue: e.hue, ratioLabel: e.ratio, ratioN: F.ratioNum(e.ratio)');
    source = replace(source, 'it.shots = ED.shots.length; it.dur = ED.D;',
      'const sample = window.EDITS.find(row => row.id === it.id); it.shots = sample.shots; it.dur = ED.D; it.displayDate = sample.displayDate; it.displayDuration = sample.dur;');
    source = replace(source, "'还没有镜头 · ' + it.updated", "'还没有镜头 · ' + (it.displayDate || it.updated)");
    source = replace(source, "fmtDur(it.dur) + ' · ' + it.updated",
      "(it.displayDuration || fmtDur(it.dur)) + ' · ' + (it.displayDate || it.updated)");
  }
  if (name === 'mhome.js') {
    source = replace(source, "window.H.fmtDur(e.dur) + ' · ' + e.updated : '还没有镜头 · ' + e.updated",
      "(e.displayDuration || window.H.fmtDur(e.dur)) + ' · ' + (e.displayDate || e.updated) : '还没有镜头 · ' + (e.displayDate || e.updated)");
  }
  if (name === 'edit.js') {
    source = replace(source, "'sfx/' + k + '.wav'", 'window.PREVIEW_AUDIO[k]');
    source = replace(source, 'ratio: 16 / 9', "ratio: F.ratioNum(EDIT_PICK.ratio || '16:9')");
  }
  if (['home.js', 'edit.js', 'ui.js', 'medit.js'].includes(name)) {
    source = source.replaceAll(/'(?:index|edit)\.html(\?[^']*)?'/g,
      (_, query) => query ? `(location.pathname + ${JSON.stringify(query)})` : 'location.pathname');
  }
  return source;
}

function bundle(name) {
  let html = read(name)
    .replaceAll(/<link rel="stylesheet" href="([^"]+)">/g, (_, file) => `<style>\n${read(file)}\n</style>`)
    .replaceAll(/<script src="([^"]+)"><\/script>/g, (_, file) => `<script>\n${script(file)}\n</script>`);
  if (name === 'edit.html') {
    html = replace(html, `if (EDIT_PICK && !EDIT_NEW) document.write('<script src="' + EDIT_BASE + 'edit.js"><\\/script>');`,
      'if (EDIT_PICK && !EDIT_NEW) window.EDIT = window.PREVIEW_EDITS[EDIT_ID];');
  }
  return html;
}

const safeJSON = value => JSON.stringify(value).replaceAll('<', '\\u003c');
const preview = `<!doctype html>
<meta charset="utf-8">
<script>
const isEdit = new URLSearchParams(location.search).has('edit');
document.open();
document.write(isEdit ? ${safeJSON(bundle('edit.html'))} : ${safeJSON(bundle('index.html'))});
document.close();
</script>
`;
fs.writeFileSync(path.join(__dirname, 'preview.html'), preview, 'utf8');
