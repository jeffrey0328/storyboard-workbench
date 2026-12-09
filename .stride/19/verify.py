# 任务 401 验证（2026-12-08 成员模型返工；2026-12-09 改为打开即进主人首页）：无头 Edge（Playwright channel=msedge），
# 电脑 1280 与手机 390 各走一遍：打开即进入主人首页（带演示剪辑）→控制条跳到登录页→登录页上的注册入口→注册即主人→
# 空首页→新建（新建在电脑版，手机按定版规矩只引导）；
# 设置→受邀者列表（名字/ID/权限管理）→详情勾选与级别→添加 Agent→复制回调信息；
# 生成邀请（默认可查看）→兑换；分镜页→成员设置→踢人→改级别；审阅级成员见审阅条、查看级纯只读；
# 离线与安装入口照旧；退出登录回到登录页、重新登录回到首页。
# 用法：python .stride/19/verify.py [页面地址 [截图文件名前缀]]
#      （先起本地静态服务：python -m http.server 8401 --bind 127.0.0.1 --directory .stride/19）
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
            body = box + (' .m-setbody' if mobile else ' .setbody')
            mem = box + ' [data-slot=members]'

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

            def open_sheet3():
                page.click('.mc[data-uid="3"]' if mobile else '#shot3', position={'x': 40, 'y': 40} if mobile else None)
                page.wait_for_timeout(550)

            def close_sheet():
                page.click('#ms-close'); page.wait_for_timeout(500)

            def visible_text():
                if mobile:
                    return ' '.join(page.locator('.m-card').all_text_contents())
                return ' '.join(page.locator('.cv:not(.gone)').all_text_contents())

            def cards_n():
                return page.locator('.m-card' if mobile else '.cv:not(.gone)').count()

            def rows_n():
                return page.locator(mem + ' .mrow').count()

            # ---------- 打开即进入「主人（你）」的首页，带着演示剪辑，不再先落在登录页 ----------
            HOME = '#' + P + 'home'
            LOGIN = '#m-login' if mobile else '#login-form'
            check(tag + ' 打开即进入主人首页', page.is_visible(HOME) and not page.is_visible('#' + P + 'auth'))
            check(tag + ' 首页带演示剪辑', cards_n() >= 3 and '口播：三个提效习惯' in visible_text(), str(cards_n()))
            check(tag + ' 打开时的身份是主人', '主人' in (page.text_content('#m-mn-name' if mobile else '#mn-name') or ''))
            check(tag + ' 首页带进入动效', 'enter' in (page.get_attribute('body', 'class') or '') and page.get_attribute('body', 'data-page') == 'index')
            check(tag + ' 手机宽度走手机首页' if mobile else tag + ' 电脑宽度走电脑首页', page.is_visible('#m-home' if mobile else '#home') and not page.is_visible('#home' if mobile else '#m-home'))
            shot('open-home')

            # ---------- 登录页仍可进：控制条「跳到 登录页」，登录页上的注册入口照旧 ----------
            proto_click('#go-login')
            check(tag + ' 控制条能跳到登录页', page.is_visible(LOGIN) and not page.is_visible(HOME))
            check(tag + ' 回到登录页后去掉进入动效标记', 'enter' not in (page.get_attribute('body', 'class') or ''))

            # ---------- 注册即主人（电脑+手机） ----------
            REG = '#m-register' if mobile else '#register-form'
            page.click('#' + P + 'to-register')
            page.wait_for_timeout(200)
            check(tag + ' 登录页上的注册入口仍可用', page.is_visible(REG))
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
                check('m 新主人首页没有别人的剪辑', cards_n() == 0)
            else:
                check('d 空首页有新建引导按钮', page.is_visible('#empty-new'))
                page.click('#empty-new')
                page.wait_for_timeout(300)
                page.fill('#dlg-in', '我的第一条剪辑')
                page.click('#dlg button[type=submit]')
                page.wait_for_timeout(500)
                check('d 新建第一条成功', toast_has('已新建'))
                check('d 新剪辑出现在首页', '我的第一条剪辑' in visible_text())
                check('d 新主人只看到自己的剪辑', cards_n() == 1)
                check('d 看不到其他主人的剪辑', '口播：三个提效习惯' not in visible_text())
                check('d 自己的剪辑不带受邀标记', '受邀' not in visible_text())
            shot('newowner-home')
            # 新主人的设置页：有自己的受邀者专区（起初为空），没有邀请链接管理
            open_settings()
            check(tag + ' 新主人能看到受邀者专区', page.is_visible(box + ' .spanel.own'))
            check(tag + ' 新主人还没有受邀者', '还没有受邀者' in page.text_content(mem))
            check(tag + ' 设置页没有邀请链接管理', page.locator(box + ' [data-act=revoke]').count() == 0 and page.locator(box + ' [data-slot=invites]').count() == 0 and page.locator(box + ' button:has-text("作废")').count() == 0)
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

            # ---------- 缓存管理（照旧） ----------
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
            page.wait_for_timeout(2700)
            shot('settings')

            # ---------- 受邀者列表：每行只有名字、ID、「权限管理」 ----------
            check(tag + ' 受邀者专区可见', page.is_visible(box + ' .spanel.own'))
            check(tag + ' 专区标题是受邀者', '受邀者' in page.text_content(box + ' .spanel.own h2'))
            check(tag + ' 列出两位受邀者与一个 Agent', rows_n() == 3, str(rows_n()))
            r2 = mem + ' [data-member=u2]'
            t2 = page.text_content(r2)
            check(tag + ' 受邀者行有名字与 ID', '阿青' in t2 and 'ID 1002' in t2, t2)
            check(tag + ' 受邀者行有权限管理按钮', page.text_content(r2 + ' .mtoggle') == '权限管理')
            check(tag + ' 行里默认没有勾选框', page.locator(r2 + ' input[type=checkbox]').count() == 0)
            check(tag + ' 行里没有移除按钮', page.locator(r2 + ' [data-act=remove]').count() == 0)
            ta = mem + ' [data-member=a1]'
            check(tag + ' Agent 行有名字、Agent 标记与 ID', '剪辑助手' in page.text_content(ta) and 'Agent' in page.text_content(ta) and 'ID 2001' in page.text_content(ta))
            check(tag + ' 设置页没有邀请链接管理', page.locator(box + ' [data-act=revoke]').count() == 0 and page.locator(box + ' [data-slot=invites]').count() == 0)
            page.evaluate("sel => { const el = document.querySelector(sel); el.scrollTop = el.scrollHeight; }", body); page.wait_for_timeout(2700)
            shot('members')

            # ---------- 详情：可见剪辑勾选 + 级别 ----------
            page.click(r2 + ' .mtoggle')
            page.wait_for_timeout(300)
            det = r2 + ' .mdetail'
            check(tag + ' 点开才有详情', page.is_visible(det) and page.text_content(r2 + ' .mtoggle') == '收起')
            check(tag + ' 详情列出我的五条剪辑', page.locator(det + ' input[type=checkbox]').count() == 5)
            check(tag + ' 已勾选的剪辑带级别', page.locator(det + ' .grow').nth(0).locator('input:checked').count() == 1 and 'on' in (page.get_attribute(det + ' [data-edit=e1][data-lvl=review]', 'class') or ''))
            check(tag + ' 可查看的剪辑点亮可查看', 'on' in (page.get_attribute(det + ' [data-edit=e3][data-lvl=view]', 'class') or ''))
            check(tag + ' 未勾选的剪辑级别变灰', page.get_attribute(det + ' .seg[data-off="1"]', 'data-off') == '1')
            page.click(det + ' [data-edit=e1][data-lvl=view]')
            check(tag + ' 改级别为可查看有提示', toast_has('改为可查看'))
            check(tag + ' 改级别后点亮可查看', 'on' in (page.get_attribute(det + ' [data-edit=e1][data-lvl=view]', 'class') or ''))
            page.click(det + ' [data-edit=e1][data-lvl=review]')
            page.uncheck(det + ' input[data-edit=e3]')
            check(tag + ' 取消勾选即收回', toast_has('已收回') and page.get_attribute(det + ' .grow:has(input[data-edit=e3]) .seg', 'data-off') == '1')
            page.check(det + ' input[data-edit=e3]')
            check(tag + ' 重新勾选默认可查看', toast_has('已追加') and 'on' in (page.get_attribute(det + ' [data-edit=e3][data-lvl=view]', 'class') or ''))
            page.wait_for_timeout(2700)
            shot('member-detail')
            page.click(r2 + ' .mtoggle')
            page.wait_for_timeout(200)
            check(tag + ' 再点收起详情', not page.is_visible(det))

            # ---------- 添加 Agent 成员 ----------
            page.click(box + ' [data-act=add-agent]')
            page.wait_for_timeout(300)
            check(tag + ' 添加 Agent 弹窗打开', page.is_visible('#agent-mask'))
            check(tag + ' 弹窗说明凭据自动生成与隔离', '凭据会自动生成' in page.text_content('#agent-form') and '每个 Agent 相互隔离' in page.text_content('#agent-form'))
            page.click('#agent-form button[type=submit]')
            check(tag + ' 不填名字有提示', '名字' in (page.text_content('#ag-err') or ''))
            page.fill('#ag-name', '审片机器人')
            page.click('#agent-form button[type=submit]')
            check(tag + ' 回调地址不合法有提示', 'http' in (page.text_content('#ag-err') or ''))
            page.fill('#ag-url', 'https://robot.example.com/hooks/storyboard')
            page.click('#agent-form button[type=submit]')
            check(tag + ' 不勾选剪辑有提示', '至少勾选一条' in (page.text_content('#ag-err') or ''))
            page.check('#ag-edits input[data-edit=e2]')
            page.check('#ag-edits input[data-edit=e4]')
            check(tag + ' 改动后错误提示消失', (page.text_content('#ag-err') or '') == '')
            page.wait_for_timeout(2700)
            shot('agent-add')
            page.click('#agent-form button[type=submit]')
            page.wait_for_timeout(400)
            check(tag + ' 添加 Agent 成有提示', toast_has('已添加 Agent 成员'))
            check(tag + ' 列表多了一行', rows_n() == 4, str(rows_n()))
            ra = mem + ' .mrow.open'
            check(tag + ' 新 Agent 的详情自动展开', '审片机器人' in page.text_content(ra) and 'Agent' in page.text_content(ra))
            check(tag + ' 显示自己的回调地址', 'https://robot.example.com/hooks/storyboard' in (page.locator(ra + ' .kv code').nth(0).text_content() or ''))
            check(tag + ' 密钥默认隐藏', '••••' in (page.locator(ra + ' .kv code').nth(1).text_content() or ''))
            page.click(ra + ' [data-act=show]')
            page.wait_for_timeout(200)
            check(tag + ' 密钥可显示', (page.locator(ra + ' .kv code').nth(1).text_content() or '').startswith('wbk_'), page.locator(ra + ' .kv code').nth(1).text_content())
            page.click(ra + ' [data-act=copy][data-k=callback]')
            check(tag + ' 复制回调地址', toast_has('已复制回调地址'))
            page.click(ra + ' [data-act=copy][data-k=key]')
            check(tag + ' 复制密钥', toast_has('已复制密钥'))
            check(tag + ' 说明新意见会回调叫醒 Agent', '新意见会回调叫醒 Agent' in page.text_content(ra))
            page.evaluate("sel => { const el = document.querySelector(sel); el.scrollTop = el.scrollHeight; }", body); page.wait_for_timeout(300)
            shot('agent-detail')
            page.click(ra + ' .mtoggle')
            page.wait_for_timeout(200)
            back_home()

            # ---------- 受邀者身份看不到受邀者专区 ----------
            proto_click('[data-role=u2]')
            check(tag + ' 身份切换到受邀者', '阿青' in page.text_content('#m-mn-name' if mobile else '#mn-name'))
            open_settings()
            check(tag + ' 受邀者看不到受邀者专区', not page.is_visible(box + ' .spanel.own'))
            back_home()

            # ---------- 生成邀请：勾选我的剪辑，默认可查看 ----------
            proto_click('[data-role=owner]')
            open_menu()
            page.click('#m-mk-invite' if mobile else '#mk-invite')
            page.wait_for_timeout(350)
            check(tag + ' 邀请勾选弹窗打开', page.is_visible('#pick-mask'))
            check(tag + ' 弹窗写明默认可查看、之后可调', '默认是可查看' in page.text_content('.pickcard') and '可审阅' in page.text_content('.pickcard'))
            check(tag + ' 只列我自己的剪辑', page.locator('#pick-list input[data-edit]').count() == 5)
            page.click('#pick-go')
            check(tag + ' 不勾选不能生成', '至少勾选一条' in (page.text_content('#pick-err') or ''))
            page.check('#pick-list input[data-edit=e1]')
            page.check('#pick-list input[data-edit=e5]')
            check(tag + ' 勾选后错误提示消失', (page.text_content('#pick-err') or '') == '')
            shot('invite-pick')
            page.click('#pick-go')
            page.wait_for_timeout(350)
            if mobile:
                check('m 生成后提示条数与默认级别', toast_has('已生成') and toast_has('2 条') and toast_has('默认可查看'))
            else:
                check('d 邀请面板显示链接', page.is_visible('#invite') and '/invite/' in page.text_content('#inv-link'))
                check('d 邀请面板写明级别可查看', '可查看' in page.text_content('#inv-scope'))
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
            n = cards_n()
            check(tag + ' 受邀者只拿到勾选的两条', n == 2, str(n))
            check(tag + ' 两条都是受邀来的', '受邀' in visible_text())
            check(tag + ' 身份条多了一位受邀者', page.locator('[data-role=invited]').count() == 1)
            shot('invited-home')
            open_first_card()
            check(tag + ' 新受邀者默认只能查看：没有审阅条', not page.is_visible('#rbar'))
            open_sheet3()
            check(tag + ' 新受邀者默认只能查看：没有意见输入', page.locator('#m-full .mc-comp').count() == 0 and '只能看意见' in (page.text_content('#m-full .ro-hint') or ''))
            close_sheet()
            back_from_edit()
            proto_click('[data-role=owner]')
            open_settings()
            check(tag + ' 新受邀者出现在受邀者列表', rows_n() == 5 and '小林' in page.text_content(mem))
            rl = mem + ' .mrow:has-text("小林")'
            page.click(rl + ' .mtoggle')
            page.wait_for_timeout(250)
            check(tag + ' 新受邀者的级别是可查看', page.locator(rl + ' input[data-edit=e1]').is_checked() and page.locator(rl + ' input[data-edit=e5]').is_checked() and not page.locator(rl + ' input[data-edit=e2]').is_checked() and 'on' in (page.get_attribute(rl + ' [data-edit=e1][data-lvl=view]', 'class') or ''))
            page.click(rl + ' .mtoggle')
            back_home()

            # ---------- 分镜页权限：可审阅成员见审阅条、能写意见 ----------
            proto_click('[data-role=u2]')  # 阿青：两条可审阅、一条可查看
            check(tag + ' 可审阅成员看得到被邀请的剪辑', '口播：三个提效习惯' in visible_text())
            open_first_card()
            check(tag + ' 分镜页打开', page.is_visible('#' + P + 'edit'))
            if not mobile:
                check('d 可审阅成员看得到审阅条', page.is_visible('#rbar') and page.is_visible('#rb-ok') and page.is_visible('#rb-no'))
                check('d 可审阅成员不能改时间', not page.locator('#shots .time input').first.is_visible())
                check('d 可审阅成员没有撤销', not page.is_visible('#undo'))
            check(tag + ' 可审阅成员没有成员设置入口', not page.is_visible('#m-mem-open' if mobile else '#mem-open'))
            open_sheet3()
            check(tag + ' 可审阅成员有意见输入框', page.locator('#m-full .mc-comp input').count() == 1)
            page.fill('#m-full .mc-comp input', '画中画的字再大一点')
            page.click('#m-full .mc-send')
            check(tag + ' 可审阅成员能发意见', toast_has('意见已发送'))
            check(tag + ' 新意见回调叫醒了这条剪辑上的 Agent', toast_has('已回调叫醒'))
            check(tag + ' 发出的意见带署名', '阿青' in page.text_content('#m-full .notes'))
            shot('review-member')
            close_sheet()
            back_from_edit()

            # ---------- 可查看成员：纯只读 ----------
            proto_click('[data-role=u3]')  # 小方：只可查看
            check(tag + ' 可查看成员看得到被邀请的剪辑', '口播：三个提效习惯' in visible_text())
            open_first_card()
            if not mobile:
                check('d 可查看成员没有审阅条', not page.is_visible('#rbar'))
                check('d 可查看成员不能改时间', not page.locator('#shots .time input').first.is_visible())
            check(tag + ' 可查看成员没有成员设置入口', not page.is_visible('#m-mem-open' if mobile else '#mem-open'))
            open_sheet3()
            check(tag + ' 可查看成员仍能看意见', '画中画里的字有点小' in page.text_content('#m-full'))
            check(tag + ' 可查看成员没有意见输入框', page.locator('#m-full .mc-comp').count() == 0)
            check(tag + ' 可查看成员没有回答框', page.locator('#m-full .reply input').count() == 0)
            page.evaluate("document.querySelector('#m-full .ms-body').scrollTop = 1e6")
            page.wait_for_timeout(200)
            shot('view-member')
            close_sheet()
            back_from_edit()

            # ---------- 分镜页 → 成员设置 → 踢人 → 改级别 ----------
            proto_click('[data-role=owner]')
            open_first_card()
            mb = '#m-mem-open' if mobile else '#mem-open'
            check(tag + ' 主人在分镜页看得到成员入口', page.is_visible(mb))
            check(tag + ' 入口显示成员数', page.text_content('#m-mem-cnt' if mobile else '#mem-cnt') == '5')
            page.click(mb)
            page.wait_for_timeout(400)
            check(tag + ' 成员面板打开', page.is_visible('#mem-mask') and '成员 · 5' in page.text_content('#mem-t'))
            pt = page.text_content('#mem-body')
            check(tag + ' 面板列出主人、三位受邀者与 Agent', all(s in pt for s in ['改名成功', '阿青', '小方', '小林', '剪辑助手', 'Agent']))
            check(tag + ' 面板里显示各人的级别', '全权' in pt and page.locator('#mem-body [data-who=u2][data-lvl=review].on').count() == 1 and page.locator('#mem-body [data-who=u3][data-lvl=view].on').count() == 1)
            shot('members-panel')
            page.click('#mem-body [data-kick=u3]')
            page.wait_for_timeout(300)
            check(tag + ' 踢出成员有提示', toast_has('移出这条剪辑'))
            check(tag + ' 踢出后面板少一人', page.locator('#mem-body .memp').count() == 4 and '小方' not in page.text_content('#mem-body'))
            page.click('#mem-body [data-who=u2][data-lvl=view]')
            page.wait_for_timeout(300)
            check(tag + ' 改人类成员级别有提示', toast_has('改为可查看'))
            check(tag + ' 改后面板里点亮可查看', page.locator('#mem-body [data-who=u2][data-lvl=view].on').count() == 1)
            page.click('#mem-x')
            page.wait_for_timeout(250)
            check(tag + ' 入口的成员数跟着变', page.text_content('#m-mem-cnt' if mobile else '#mem-cnt') == '4')
            back_from_edit()
            # 改动对受邀者生效
            proto_click('[data-role=u2]')
            open_first_card()
            if not mobile:
                check('d 改成可查看后不再有审阅条', not page.is_visible('#rbar'))
            open_sheet3()
            check(tag + ' 改成可查看后不再有意见输入框', page.locator('#m-full .mc-comp').count() == 0)
            close_sheet()
            back_from_edit()
            proto_click('[data-role=u3]')
            check(tag + ' 被踢出后看不到这条剪辑', '口播：三个提效习惯' not in visible_text())
            check(tag + ' 被踢出后仍能看到其他剪辑', '周报短视频' in visible_text())
            proto_click('[data-role=owner]')

            # ---------- 离线样子（照旧） ----------
            open_first_card()
            check(tag + ' 分镜页打开', page.is_visible('#' + P + 'edit'))
            page.click('#m-vplay' if mobile else '#vplay')
            page.wait_for_timeout(850)
            t1 = page.text_content('#m-vtime' if mobile else '#vtime')
            check(tag + ' 播放时钟在走', not t1.startswith('0.0'), t1)
            page.click('#m-vplay' if mobile else '#vplay')
            back_from_edit()
            proto_click('[data-net=offline]')
            check(tag + ' 首页离线提示条', page.is_visible('#' + P + 'home .netbar'))
            check(tag + ' 离线首页只列已缓存', cards_n() == 2, str(cards_n()))
            if mobile:
                check('m 离线标记', '离线可看' in page.text_content('.m-card'))
            else:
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
            open_sheet3()
            check(tag + ' 离线仍能看意见', '画中画里的字有点小' in page.text_content('#m-full'))
            check(tag + ' 离线写意见输入禁用', page.locator('#m-full .mc-comp input:disabled').count() == 1)
            page.click('#m-full .mc-send')
            check(tag + ' 离线发送提示需联网', toast_has('需要联网'))
            shot('offline-edit')
            close_sheet()
            back_from_edit()
            # 离线时成员管理的改动被拦下
            open_settings()
            page.click(box + ' [data-act=toggle][data-id=u2]')
            page.wait_for_timeout(250)
            page.click(box + ' [data-member=u2] input[data-edit=e2]')
            check(tag + ' 离线时改成员提示需联网', toast_has('需要联网') and page.locator(box + ' [data-member=u2] input[data-edit=e2]').is_checked())
            back_home()
            proto_click('[data-net=online]')

            # ---------- 全部清理 + 重新缓存 + 移除受邀者 ----------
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
            # 移除一位受邀者（详情底部的移除）
            rl = mem + ' .mrow:has-text("小林")'
            page.click(rl + ' .mtoggle')
            page.wait_for_timeout(250)
            page.click(rl + ' [data-act=remove]')
            page.wait_for_timeout(300)
            check(tag + ' 移除受邀者有确认框', page.is_visible('#mask') and '移除受邀者' in page.text_content('#dlg'))
            page.click('#dlg button[type=submit]')
            page.wait_for_timeout(300)
            check(tag + ' 移除后列表少一行', rows_n() == 4 and '小林' not in page.text_content(mem))
            check(tag + ' 移除后身份条少一位', page.locator('[data-role=invited]').count() == 0)
            back_home()

            # ---------- 安装入口（照旧） ----------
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
            proto_click('[data-install=ios]')
            open_menu()
            check(tag + ' iPhone 菜单文案', page.text_content(inst) == '添加到主屏幕')
            page.click(inst)
            page.wait_for_timeout(350)
            check(tag + ' iPhone 三步引导', page.locator('#ios-mask .isteps li').count() == 3)
            shot('ios')
            page.click('#ios-x')
            page.wait_for_timeout(200)
            proto_click('[data-install=no]')
            open_menu()
            check(tag + ' 不可安装时隐藏入口', not page.is_visible(inst))
            if mobile:
                page.click('#m-menu-x')
            else:
                page.click('body', position={'x': 5, 'y': 300})
            page.wait_for_timeout(250)

            # ---------- 补充：成员面板里的两个加人入口、删除 Agent、被邀请进别人剪辑时 ----------
            open_first_card()
            page.click('#m-mem-open' if mobile else '#mem-open')
            page.wait_for_timeout(300)
            page.click('#mem-invite')
            page.wait_for_timeout(300)
            check(tag + ' 成员面板能直接邀请人（预先勾上这条剪辑）', page.is_visible('#pick-mask') and page.locator('#pick-list input[data-edit=e1]').is_checked())
            page.click('#pick-x')
            page.wait_for_timeout(250)
            page.click('#m-mem-open' if mobile else '#mem-open')
            page.wait_for_timeout(300)
            page.click('#mem-add-agent')
            page.wait_for_timeout(300)
            check(tag + ' 成员面板能直接添加 Agent（预先勾上这条剪辑）', page.is_visible('#agent-mask') and page.locator('#ag-edits input[data-edit=e1]').is_checked())
            page.fill('#ag-name', '字幕助手')
            page.fill('#ag-url', 'http://127.0.0.1:8765/hook')
            page.click('#agent-form button[type=submit]')
            page.wait_for_timeout(350)
            check(tag + ' 添加后面板里多了一位 Agent', '字幕助手' in page.text_content('#mem-body') and 'Agent' in page.text_content('#mem-body'))
            page.click('#mem-x')
            page.wait_for_timeout(250)
            back_from_edit()
            open_settings()
            rg = mem + ' .mrow:has-text("字幕助手")'
            check(tag + ' 新加的 Agent 在设置里自动展开详情', page.is_visible(rg + ' [data-act=remove]') and 'http://127.0.0.1:8765/hook' in page.text_content(rg))
            page.click(rg + ' [data-act=remove]')
            page.wait_for_timeout(300)
            check(tag + ' 删除 Agent 有确认框', page.is_visible('#mask') and '删除 Agent' in page.text_content('#dlg'))
            page.click('#dlg button[type=submit]')
            page.wait_for_timeout(300)
            check(tag + ' 删除后列表里没有这个 Agent', '字幕助手' not in page.text_content(mem))
            back_home()
            # 主人被别人邀请进的剪辑：按级别有审阅条、能写意见，但没有成员设置与改时间
            page.fill('#m-q' if mobile else '#q', '访谈')
            page.wait_for_timeout(400)
            open_first_card()
            if not mobile:
                check('d 被邀请进的剪辑按级别显示审阅条', page.is_visible('#rbar') and 'guest' in (page.get_attribute('#edit', 'class') or ''))
                check('d 被邀请进的剪辑没有成员入口与改时间', not page.is_visible('#mem-open') and not page.locator('#shots .time input').first.is_visible())
            check(tag + ' 被邀请进的剪辑没有成员入口', not page.is_visible('#m-mem-open' if mobile else '#mem-open'))
            open_sheet3()
            check(tag + ' 被邀请进的剪辑按级别能写意见', page.locator('#m-full .mc-comp input').count() == 1)
            close_sheet()
            back_from_edit()
            page.fill('#m-q' if mobile else '#q', '')
            page.wait_for_timeout(400)

            # ---------- 布局契约：页面不滚动，只有列表区滚动；弹窗也不让页面滚动 ----------
            dims = page.evaluate('''() => ({
                bodyScroll: document.body.scrollHeight, inner: window.innerHeight,
                docScroll: document.documentElement.scrollHeight
            })''')
            check(tag + ' 页面本身不滚动', dims['bodyScroll'] <= dims['inner'] + 1 and dims['docScroll'] <= dims['inner'] + 1, str(dims))
            open_settings()
            sdim = page.evaluate('''(sel) => { const el = document.querySelector(sel); return { s: el.scrollHeight, c: el.clientHeight }; }''',
                                 '#m-settings .m-setbody' if mobile else '#settings .setbody')
            check(tag + ' 设置页只有列表区滚动', sdim['s'] > sdim['c'], str(sdim))
            page.click(box + ' [data-act=toggle][data-id=a1]')
            page.wait_for_timeout(250)
            mdim = page.evaluate('''() => ({ b: document.body.scrollHeight, i: window.innerHeight })''')
            check(tag + ' 展开详情后页面仍不滚动', mdim['b'] <= mdim['i'] + 1, str(mdim))
            back_home()
            open_first_card()
            page.click('#m-mem-open' if mobile else '#mem-open')
            page.wait_for_timeout(300)
            pdim = page.evaluate('''() => { const m = document.querySelector('#mem-mask .memcard').getBoundingClientRect(); return { top: m.top, bottom: m.bottom, h: window.innerHeight, b: document.body.scrollHeight }; }''')
            check(tag + ' 成员面板完整落在页面内', pdim['top'] >= 0 and pdim['bottom'] <= pdim['h'] and pdim['b'] <= pdim['h'] + 1, str(pdim))
            page.click('#mem-x')
            page.wait_for_timeout(200)
            back_from_edit()

            # ---------- 退出登录与重新登录仍可用 ----------
            open_menu()
            page.click('#m-logout' if mobile else '#logout')
            page.wait_for_timeout(500)
            check(tag + ' 退出登录回到登录页', page.is_visible(LOGIN) and not page.is_visible(HOME))
            page.click(LOGIN + ' button[type=submit]')
            page.wait_for_timeout(1100)
            check(tag + ' 登录后回到主人首页', page.is_visible(HOME) and cards_n() >= 3)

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
