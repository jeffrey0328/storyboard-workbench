"""应用图标 PNG 生成（任务 409）：从已验收原型的图标 SVG 渲染出三种尺寸。

图标来源：.stride/19/prototype/index.html 里 <link rel="icon"> 的 data-URI SVG
（深色底 + 黄色画面框与时间线）。用 Playwright 无头 Edge 渲染成
icons/icon-192.png、icons/icon-512.png 与 icons/apple-touch-icon.png（180）。
在仓库根目录运行：python tools/build_icons.py
"""
import os
import re
import sys
import urllib.parse

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PROTOTYPE = os.path.join(ROOT, ".stride", "19", "prototype", "index.html")
OUT_DIR = os.path.join(ROOT, "icons")
# (尺寸, 文件名, 是否透明底)；apple-touch-icon 给 iOS 用，垫成图标底色更稳
SIZES = ((192, "icon-192.png", True), (512, "icon-512.png", True), (180, "apple-touch-icon.png", False))
BACKGROUND = "#181c25"


def icon_svg():
    with open(PROTOTYPE, "r", encoding="utf-8") as f:
        html = f.read()
    match = re.search(r'rel="icon"[^>]*href="data:image/svg\+xml,([^"]+)"', html)
    if not match:
        raise SystemExit("原型里找不到应用图标 SVG：" + PROTOTYPE)
    return urllib.parse.unquote(match.group(1))


def main():
    svg = icon_svg()
    os.makedirs(OUT_DIR, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, channel="msedge")
        page = browser.new_page()
        for size, name, transparent in SIZES:
            sized = svg.replace("<svg ", '<svg width="%d" height="%d" ' % (size, size), 1)
            bg = "transparent" if transparent else BACKGROUND
            page.set_viewport_size({"width": size, "height": size})
            page.set_content('<body style="margin:0;padding:0;background:%s">%s</body>' % (bg, sized))
            page.locator("svg").screenshot(path=os.path.join(OUT_DIR, name), omit_background=transparent)
            print("wrote icons/%s (%dx%d)" % (name, size, size))
        browser.close()


if __name__ == "__main__":
    main()
