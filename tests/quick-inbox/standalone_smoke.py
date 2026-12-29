"""Verify independent QuickMail with synthetic accounts, no live messages."""
import os
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect
import smoke
base=smoke.base
base.ORIGIN='https://quickmail.example.test'
def fixture(route):
    req=route.request; path=urlparse(req.url).path
    if path in ('/login','/settings'):
        return route.fulfill(path=str(base.DIST/'index.html'),content_type='text/html')
    if path=='/api/login':
        return route.fulfill(json=dict(code=200,data=dict(token='fixture-token')))
    if path=='/api/logout':
        return route.fulfill(json=dict(code=200,data=None))
    if path=='/api/my/loginUserInfo' and req.headers.get('authorization') not in ('fixture-token','synthetic-not-a-token'):
        return route.fulfill(json=dict(code=401,message='Unauthorized'))
    return smoke.fixture(route)
def run(browser,w):
    base.BOXES[:]=[dict(accountId=i,email=f'box{i}@example.invalid',name=f'Box {i}',allReceive=0,sort=0) for i in range(1,33)]
    base.GROUPS.clear();base.MEMBERS.clear();base.GROUPS[1]='项目'
    ctx=browser.new_context(locale='zh-CN',viewport={'width':w,'height':850},service_workers='block')
    ctx.route('**/*',fixture)
    page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(base.ORIGIN+'/',wait_until='domcontentloaded')
    expect(page.locator('.form-title')).to_have_text('QuickMail')
    expect(page.locator('.quick-page')).to_have_count(0)
    page.evaluate("localStorage.setItem('token','fixture-token')")
    page.goto(base.ORIGIN+'/',wait_until='domcontentloaded')
    btn=lambda name: page.get_by_role('button',name=name,exact=True)
    expect(page.get_by_role('heading',name='我的快捷邮箱')).to_be_visible()
    expect(page.locator('.layout')).to_have_count(0)
    page.locator('.form-grid input').first.fill('demo-mail')
    page.locator('.form-grid .el-select').nth(1).click()
    page.get_by_role('option',name='项目',exact=True).click()
    btn('创建邮箱').click()
    expect(page.locator('.address strong')).to_have_text('demo-mail@example.com')
    expect(btn('123456')).to_be_visible()
    btn('查看原文').click()
    expect(page.get_by_role('dialog')).to_be_visible()
    expect(page.get_by_role('dialog')).to_contain_text('Demo only')
    page.keyboard.press('Escape')
    expect(page.get_by_role('dialog')).to_have_count(0)
    page.screenshot(path=f'/tmp/standalone-quickmail-{w}.png',full_page=True)
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    page.reload(wait_until='domcontentloaded')
    expect(page.locator('.address strong')).to_have_text('demo-mail@example.com')
    mine=page.locator('.mine .el-select')
    mine.click()
    mine.locator('input').fill('demo-mail')
    expect(page.get_by_role('option',name='demo-mail@example.com · 项目')).to_be_visible()
    page.get_by_role('option',name='demo-mail@example.com · 项目').click()
    base.BOXES.append(dict(accountId=34,email='external@example.com',name='external',allReceive=0,sort=0))
    base.MEMBERS[34]=1
    btn('刷新邮箱').click()
    expect(btn('刷新邮箱')).to_be_enabled()
    mine.click()
    mine.locator('input').fill('external')
    page.get_by_role('option',name='external@example.com · 项目').click()
    expect(page.locator('.address strong')).to_have_text('external@example.com')
    btn('退出').click()
    expect(page.locator('.form-title')).to_have_text('QuickMail')
    assert page.evaluate("localStorage.getItem('token')") is None
    assert not errors,errors
    ctx.close()
    print(f'{w}px independent page, auth gate, grouped creation, code and message confirmed')
if __name__=='__main__':
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
        for w in (1280,390):run(b,w)
        b.close()
