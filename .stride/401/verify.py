# 任务 401 验证（2026-12-08 主人模型返工）：无头 Edge（Playwright channel=msedge），
# 电脑 1280 与手机 390 各走一遍：注册即主人→空首页→新建（新建在电脑版，手机按定版规矩只引导）；
# 设置→我的受邀者→生成邀请勾选→追加/收回→兑换→移除→作废；离线与安装入口照旧。
# 用法：python .stride/401/verify.py  （先起本地静态服务：python -m http.server 8401 --directory .stride/401）
import pathlib, sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8401/prototype/index.html'
PREFIX = sys.argv[2] if len(sys.argv) > 2 else ''
HERE = pathlib.Path(__file__).resolve().parent
EV = HERE / 'evidence'
EV.mkdir(exist_ok=True)
FAILS = []

def check(name, cond, extra=''):
    print(('PASS ' if cond else 'FAIL ') + name + ((' | ' + extra) if extra else ''))
    if not cond:
        FAILS.append(name)

def run():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, channel='msedge')
        for width, height, tag in [(1280, 800, 'd'), (390, 844, 'm')]:
            ctx = browser.new_context(viewport={'width': width, 'height': height})
            page = ctx.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.on('console', lambda m: errors.append(m.text) if m.type == 'error' and 'favicon' not in m.text else None)
            page.goto(BASE)
            page.wait_for_timeout(600)
            mobile = tag == 'm'
            P = 'm-' if mobile else ''
            box = '#' + P + 'settings'

            def proto_open():
                if mobile and 'open' not in (page.get_attribute('#proto', 'class') or ''):
                    page.click('#proto-t'); page.wait_for_timeout(380)

            def proto_close():
                if mobile and 'open' in (page.get_attribute('#proto', 'class') or ''):
                    page.click('#proto-t'); page.wait_for_timeout(380)

            def proto_click(sel):
                if mobile:
                    proto_open(); page.click(sel); page.wait_for_timeout(200); proto_close()
                else:
                    page.click(sel)
                page.wait_for_timeout(350)

            def shot(name):
                proto_close()
                page.screenshot(path=str(EV / (PREFIX + tag + '-' + name + '.png')))

            def toast_has(text):
                page.wait_for_timeout(150)
                return text in (page.text_content('#toast') or '')

            def open_menu():
                if mobile:
                    page.click('#m-avatar'); page.wait_for_timeout(350)
                else:
                    page.click('#avatar'); page.wait_for_timeout(280)

            def open_settings():
                open_menu()
                page.click('#m-go-settings' if mobile else '#mn-settings')
                page.wait_for_timeout(700)

            def back_home():
                page.click('#m-set-back' if mobile else '#set-back')
                page.wait_for_timeout(700)

            def open_first_card():
                page.click('.m-card' if mobile else '.cv.cur')
                page.wait_for_timeout(750)

            def back_from_edit():
                page.click('#m-back' if mobile else '#back')
                page.wait_for_timeout(700)

            def visible_text():
                if mobile:
                    return ' '.join(page.locator('.m-card').all_text_contents())
                return ' '.join(page.locator('.cv:not(.gone)').all_text_contents())

            # ---------- 注册即主人（电脑+手机） ----------
            REG = '#m-register' if mobile else '#register-form'
            page.click('#' + P + 'to-register')
            page.wait_for_timeout(200)
            check(tag + ' 注册表单可见', page.is_visible(REG))
            check(tag + ' 注册文案是注册即主人', '你就是主人' in page.text_content(REG))
            page.fill('#' + P + 'rg-name', '阿青')  # 重名错误
            page.fill('#' + P + 'rg-1', 'abcd1234')
            page.click(REG + ' button[type=submit]')
            check(tag + ' 注册重名有错误提示', '已经有人用' in (page.text_content('#' + P + 'rg-err') or ''))
            page.fill('#' + P + 'rg-name', '新同事')
            page.fill('#' + P + 'rg-1', 'abc')  # 太短错误
            page.click(REG + ' button[type=submit]')
            check(tag + ' 注册密码太短有错误提示', '至少 8 位' in (page.text_content('#' + P + 'rg-err') or ''))
            page.fill('#' + P + 'rg-1', 'Abcdef12')
            check(tag + ' 注册强度条变化', 'l3' in page.get_attribute('#' + P + 'rg-meter', 'class'))
            shot('register')
            page.click(REG + ' button[type=submit]')
            page.wait_for_timeout(950)
            check(tag + ' 注册后进入首页', page.is_visible('#' + P + 'home'))
            check(tag + ' 注册成功提示是主人', toast_has('你就是主人'))
            empty = page.text_content('#m-none' if mobile else '#empty') or ''
            check(tag + ' 空首页是自己的空间', '这是你自己的剪辑空间' in empty, empty)
            check(tag + ' 没有等待授权文案', '授权' not in empty and '等主人' not in empty)
            if mobile:
                check('m 空首页引导到电脑新建', '电脑上' in empty)
                check('m 新主人首页没有别人的剪辑', page.locator('.m-card').count() == 0)
            else:
                check('d 空首页有新建引导按钮', page.is_visible('#empty-new'))
                page.click('#empty-new')
                page.wait_for_timeout(300)
                page.fill('#dlg-in', '我的第一条剪辑')
                page.click('#dlg button[type=submit]')
                page.wait_for_timeout(500)
                check('d 新建第一条成功', toast_has('已新建'))
                check('d 新剪辑出现在首页', '我的第一条剪辑' in visible_text())
                check('d 新主人只看到自己的剪辑', page.locator('.cv:not(.gone)').count() == 1)
                check('d 看不到其他主人的剪辑', '口播：三个提效习惯' not in visible_text())
                check('d 自己的剪辑不带受邀标记', '受邀' not in visible_text())
            shot('newowner-home')
            # 新主人的设置页：有自己的受邀者专区（起初为空）
            open_settings()
            check(tag + ' 新主人能看到受邀者专区', page.is_visible(box + ' .spanel.own'))
            check(tag + ' 新主人还没有受邀者', '还没有邀请过人' in page.text_content(box + ' [data-slot=users]'))
            check(tag + ' 新主人还没有邀请链接', '还没有邀请链接' in page.text_content(box + ' [data-slot=invites]'))
            back_home()
            proto_click('[data-role=owner]')

            # ---------- 主人身份 / 进设置 ----------
            open_settings()
            check(tag + ' 设置页打开', page.is_visible(box))

            # ---------- 改名字 ----------
            page.fill(box + ' .set-name', '阿青')
            page.click(box + ' .set-name-save')
            check(tag + ' 改名字重名有错误提示', '已经有人用' in (page.text_content(box + ' .set-name-err') or ''))
            page.fill(box + ' .set-name', '改名成功')
            page.click(box + ' .set-name-save')
            check(tag + ' 改名字成功提示', toast_has('名字已改'))
            check(tag + ' 头像菜单名字跟着改', '改名成功' in page.text_content('#m-mn-name' if mobile else '#mn-name'))

            # ---------- 改密码 ----------
            page.fill(box + ' .set-pw0', 'wrongpass')
            page.fill(box + ' .set-pw1', 'Newpass123')
            page.fill(box + ' .set-pw2', 'Newpass123')
            page.click(box + ' .set-pw-save')
            check(tag + ' 当前密码错误有提示', '当前密码不对' in (page.text_content(box + ' .set-pw-err') or ''))
            page.fill(box + ' .set-pw0', '123456')
            page.fill(box + ' .set-pw1', 'Newpass123')
            page.fill(box + ' .set-pw2', 'Other1234')
            page.click(box + ' .set-pw-save')
            check(tag + ' 两次新密码不一致有提示', '不一样' in (page.text_content(box + ' .set-pw-err') or ''))
            page.fill(box + ' .set-pw2', 'Newpass123')
            check(tag + ' 设置页强度条变化', 'l3' in page.get_attribute(box + ' .set-meter', 'class'))
            page.click(box + ' .set-pw-save')
            check(tag + ' 改密码成功提示', toast_has('密码已改'))

            # ---------- 缓存管理 ----------
            rows = box + ' [data-slot=cache] .crow'
            check(tag + ' 缓存列表三条', page.locator(rows).count() == 3)
            rtext = page.text_content(rows)
            check(tag + ' 缓存行有名字/大小/时间', all(s in rtext for s in ['口播：三个提效习惯', '486 MB', '缓存于']))
            check(tag + ' 总占用与上限', '2 GB' in page.text_content(box + ' .cap-used'))
            page.click(box + ' [data-act=keep][data-id=e2]')
            check(tag + ' 标记保留', page.text_content(box + ' [data-act=keep][data-id=e2]') == '已保留')
            page.click(box + ' [data-act=clear][data-id=e4]')
            page.wait_for_timeout(250)
            check(tag + ' 单个清理', page.locator(rows).count() == 2)
            check(tag + ' 清理后占用更新', '1.07 GB' in page.text_content(box + ' .cap-used'))
            shot('settings')

            # ---------- 我的受邀者 ----------
            check(tag + ' 受邀者专区可见', page.is_visible(box + ' .spanel.own'))
            check(tag + ' 专区标题是我的受邀者', '我的受邀者' in page.text_content(box + ' .spanel.own'))
            check(tag + ' 只列我邀请的人（一条）', page.locator(box + ' [data-slot=users] .urow').count() == 1)
            utext = page.text_content(box + ' [data-slot=users]')
            check(tag + ' 受邀者与可见范围', '阿青' in utext and '受邀' in utext and '勾选的 3 条' in utext)
            check(tag + ' 没有全局用户列表', '小周' not in utext and '老李' not in utext)
            check(tag + ' 没有一键全部可见', page.locator(box + ' [data-act=grant-all]').count() == 0)
            page.check(box + ' input[data-user=u2][data-edit=e4]')
            check(tag + ' 追加可见剪辑提示', toast_has('已追加'))
            check(tag + ' 追加后可见范围更新', '勾选的 4 条' in page.text_content(box + ' [data-slot=users]'))
            page.uncheck(box + ' input[data-user=u2][data-edit=e4]')
            check(tag + ' 收回可见剪辑提示', toast_has('已收回'))
            check(tag + ' 收回后可见范围更新', '勾选的 3 条' in page.text_content(box + ' [data-slot=users]'))
            # 受邀者看不到受邀者专区，也只看到被勾选的剪辑
            proto_click('[data-role=invited]')
            check(tag + ' 受邀者看不到主人专区', not page.is_visible(box + ' .spanel.own'))
            back_home()
            vt = visible_text()
            check(tag + ' 受邀者看得到被勾选的剪辑', '口播：三个提效习惯' in vt)
            check(tag + ' 受邀者看不到未勾选的剪辑', '周报短视频' not in vt)
            check(tag + ' 受邀进的剪辑带来源标记', '受邀' in vt)
            proto_click('[data-role=owner]')

            # ---------- 生成邀请：勾选我的剪辑 ----------
            open_menu()
            page.click('#m-mk-invite' if mobile else '#mk-invite')
            page.wait_for_timeout(350)
            check(tag + ' 邀请勾选弹窗打开', page.is_visible('#pick-mask'))
            check(tag + ' 只列我自己的剪辑', page.locator('#pick-list input[data-edit]').count() == 5)
            check(tag + ' 弹窗里没有别人的剪辑', '访谈：老李的开场' not in page.text_content('#pick-list'))
            page.click('#pick-go')
            check(tag + ' 不勾选不能生成', '至少勾选一条' in (page.text_content('#pick-err') or ''))
            page.check('#pick-list input[data-edit=e1]')
            page.check('#pick-list input[data-edit=e2]')
            shot('invite-pick')
            page.click('#pick-go')
            page.wait_for_timeout(350)
            if mobile:
                check('m 生成后提示勾选条数', toast_has('已生成') and toast_has('2 条'))
            else:
                check('d 邀请面板显示链接', page.is_visible('#invite') and '/invite/' in page.text_content('#inv-link'))
                check('d 邀请面板显示勾选范围', '2 条' in page.text_content('#inv-scope'))
            # 模拟受邀者打开链接：拿到的正是勾选的那两条
            if mobile:
                proto_click('#go-setpw')
            else:
                page.click('#inv-open')
            page.wait_for_timeout(400)
            SETPW = '#m-setpw' if mobile else '#setpw-form'
            check(tag + ' 设密码页打开', page.is_visible(SETPW))
            page.fill('#' + P + 'pw-1', 'Abcdef12')
            page.fill('#' + P + 'pw-2', 'Abcdef12')
            page.click(SETPW + ' button[type=submit]')
            page.wait_for_timeout(950)
            check(tag + ' 兑换后进入首页', page.is_visible('#' + P + 'home'))
            n = page.locator('.m-card' if mobile else '.cv:not(.gone)').count()
            check(tag + ' 受邀者只拿到勾选的两条', n == 2, str(n))
            check(tag + ' 两条都是受邀来的', '受邀' in visible_text())
            shot('invited-home')
            proto_click('[data-role=owner]')

            # ---------- 作废邀请链接 / 移除受邀者 ----------
            open_settings()
            itext = page.text_content(box + ' [data-slot=invites]')
            check(tag + ' 邀请链接列出勾选内容', '勾选了 2 条' in itext)
            page.click(box + ' [data-act=revoke][data-token=k7m2x9p4dq3w]')
            check(tag + ' 作废邀请链接', toast_has('已作废'))
            check(tag + ' 作废后链接行变灰', page.locator(box + ' .irow.dead').count() >= 1)
            shot('invitees')
            page.click(box + ' [data-act=rmuser][data-id=u2]')
            page.wait_for_timeout(300)
            check(tag + ' 移除受邀者有确认框', page.is_visible('#mask') and '移除受邀者' in page.text_content('#dlg'))
            page.click('#dlg button[type=submit]')
            page.wait_for_timeout(300)
            check(tag + ' 移除受邀者生效', page.locator(box + ' [data-slot=users] .urow').count() == 0)
            check(tag + ' 移除后回到空状态', '还没有邀请过人' in page.text_content(box + ' [data-slot=users]'))

            # ---------- 被邀请进的剪辑：只读 ----------
            back_home()
            if not mobile:
                page.fill('#q', '访谈')
                page.wait_for_timeout(400)
                check('d 受邀进的剪辑带来源标记', '受邀 · 老李' in visible_text())
                page.click('.cv.cur')
                page.wait_for_timeout(750)
                check('d 打开别人的剪辑是只读', 'guest' in (page.get_attribute('#edit', 'class') or ''))
                check('d 别人的剪辑没有审阅条', not page.is_visible('#rbar'))
                check('d 别人的剪辑不能改时间', not page.locator('#shots .time input').first.is_visible())
                back_from_edit()
                page.fill('#q', '')
                page.wait_for_timeout(400)

            # ---------- 回首页，打开剪辑（看过即缓存） ----------
            open_first_card()
            check(tag + ' 分镜页打开', page.is_visible('#' + P + 'edit'))
            page.click('#m-vplay' if mobile else '#vplay')
            page.wait_for_timeout(850)
            t1 = page.text_content('#m-vtime' if mobile else '#vtime')
            check(tag + ' 播放时钟在走', not t1.startswith('0.0'), t1)
            page.click('#m-vplay' if mobile else '#vplay')
            page.click('.mc[data-uid="3"]' if mobile else '#shot3', position={'x': 40, 'y': 40} if mobile else None)
            page.wait_for_timeout(550)
            check(tag + ' 意见全屏页打开', page.is_visible('#m-full'))
            check(tag + ' 意见内容可见', '画中画里的字有点小' in page.text_content('#m-full'))
            page.click('#ms-close'); page.wait_for_timeout(500)

            # ---------- 离线样子 ----------
            back_from_edit()
            proto_click('[data-net=offline]')
            check(tag + ' 首页离线提示条', page.is_visible('#' + P + 'home .netbar'))
            exp = 2 if mobile else 3  # 电脑版此前打开过受邀进的「访谈」，也进了缓存
            if mobile:
                cards_n = page.locator('.m-card').count()
                check('m 离线首页只列已缓存', cards_n == exp, str(cards_n))
                check('m 离线标记', '离线可看' in page.text_content('.m-card'))
            else:
                cards_n = page.locator('.cv:not(.gone)').count()
                check('d 离线首页只列已缓存', cards_n == exp, str(cards_n))
                check('d 离线标记', '离线可看' in page.text_content('#stage'))
            shot('offline-home')
            open_first_card()
            check(tag + ' 离线分镜页打开', page.is_visible('#' + P + 'edit'))
            check(tag + ' 分镜页离线提示条', page.is_visible('#' + P + 'edit .netbar'))
            page.click('#m-vplay' if mobile else '#vplay')
            page.wait_for_timeout(850)
            t2 = page.text_content('#m-vtime' if mobile else '#vtime')
            check(tag + ' 离线仍能播放', not t2.startswith('0.0'), t2)
            page.click('#m-vplay' if mobile else '#vplay')
            if not mobile:
                check('d 离线时间输入禁用', page.locator('#shots .time input:disabled').count() > 0)
                page.click('#rb-ok')
                check('d 离线审阅提示需联网', toast_has('需要联网'))
            page.click('.mc[data-uid="3"]' if mobile else '#shot3', position={'x': 40, 'y': 40} if mobile else None)
            page.wait_for_timeout(550)
            check(tag + ' 离线仍能看意见', page.is_visible('#m-full') and '画中画里的字有点小' in page.text_content('#m-full'))
            check(tag + ' 离线写意见输入禁用', page.locator('#m-full .mc-comp input:disabled').count() == 1)
            page.click('#m-full .mc-send')
            check(tag + ' 离线发送提示需联网', toast_has('需要联网'))
            shot('offline-edit')
            page.click('#ms-close'); page.wait_for_timeout(500)
            back_from_edit()
            proto_click('[data-net=online]')

            # ---------- 全部清理 + 重新缓存 ----------
            open_settings()
            page.click(box + ' .cache-all')
            page.wait_for_timeout(300)
            check(tag + ' 全部清理有确认框', page.is_visible('#mask') and '全部清理' in page.text_content('#dlg'))
            page.click('#dlg button[type=submit]')
            page.wait_for_timeout(300)
            check(tag + ' 全部清理后为空', '还没有缓存' in page.text_content(box + ' [data-slot=cache]'))
            back_home()
            open_first_card()
            back_from_edit()
            open_settings()
            check(tag + ' 看过即缓存', page.locator(rows).count() == 1)

            # ---------- 安装入口 ----------
            back_home()
            open_menu()
            inst = '#m-install' if mobile else '#mn-install'
            check(tag + ' 菜单有安装应用', page.is_visible(inst) and page.text_content(inst) == '安装应用')
            page.click(inst)
            page.wait_for_timeout(350)
            check(tag + ' 安装弹窗有图标', page.is_visible('#install-mask .iicon svg'))
            shot('install')
            page.click('#install-go')
            page.wait_for_timeout(1350)
            check(tag + ' 假安装完成提示', toast_has('已安装'))
            # iPhone 引导
            proto_click('[data-install=ios]')
            open_menu()
            check(tag + ' iPhone 菜单文案', page.text_content(inst) == '添加到主屏幕')
            page.click(inst)
            page.wait_for_timeout(350)
            check(tag + ' iPhone 三步引导', page.locator('#ios-mask .isteps li').count() == 3)
            shot('ios')
            page.click('#ios-x')
            page.wait_for_timeout(200)
            # 不可安装时没有入口
            proto_click('[data-install=no]')
            open_menu()
            check(tag + ' 不可安装时隐藏入口', not page.is_visible(inst))
            if mobile:
                page.click('#m-menu-x')
            else:
                page.click('body', position={'x': 5, 'y': 300})
            page.wait_for_timeout(250)

            # ---------- 布局契约：页面不滚动，只有列表区滚动 ----------
            dims = page.evaluate('''() => ({
                bodyScroll: document.body.scrollHeight, inner: window.innerHeight,
                docScroll: document.documentElement.scrollHeight
            })''')
            check(tag + ' 页面本身不滚动', dims['bodyScroll'] <= dims['inner'] + 1 and dims['docScroll'] <= dims['inner'] + 1, str(dims))
            open_settings()
            sdim = page.evaluate('''(sel) => { const el = document.querySelector(sel); return { s: el.scrollHeight, c: el.clientHeight }; }''',
                                 '#m-settings .m-setbody' if mobile else '#settings .setbody')
            check(tag + ' 设置页只有列表区滚动', sdim['s'] > sdim['c'], str(sdim))

            check(tag + ' 无脚本错误', not errors, '; '.join(errors[:5]))
            ctx.close()
        browser.close()

run()
print()
if FAILS:
    print('FAILED:', len(FAILS))
    for f in FAILS: print(' -', f)
    sys.exit(1)
print('ALL PASS')
