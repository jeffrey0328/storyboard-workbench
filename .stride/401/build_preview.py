# 任务 401：把 prototype/ 里的多文件原型打包成自包含的单文件 preview.html
# 用法：python .stride/401/build_preview.py
import pathlib, re

here = pathlib.Path(__file__).resolve().parent
proto = here / 'prototype'
html = (proto / 'index.html').read_text(encoding='utf-8')

def inline_css(m):
    name = m.group(1)
    css = (proto / name).read_text(encoding='utf-8')
    return '<style>/* ' + name + ' */\n' + css + '\n</style>'

def inline_js(m):
    name = m.group(1)
    js = (proto / name).read_text(encoding='utf-8')
    assert '</script' not in js.lower(), name
    return '<script>/* ' + name + ' */\n' + js + '\n</script>'

html = re.sub(r'<link rel="stylesheet" href="([^"]+)">', inline_css, html)
html = re.sub(r'<script src="([^"]+)"></script>', inline_js, html)
out = here / 'preview.html'
out.write_text(html, encoding='utf-8')
print('written', out, out.stat().st_size, 'bytes')