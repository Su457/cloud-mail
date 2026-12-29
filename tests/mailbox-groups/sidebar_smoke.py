"""Run after building mail-vue. Requires Python Playwright + Chromium. No network services or credentials."""
import json, mimetypes, os, shutil
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect

DIST = Path(__file__).resolve().parents[2] / 'mail-worker/dist'
ORIGIN = 'http://mailbox-fixture.test'
BOXES = [dict(accountId=i, email=f'box{i}@example.invalid', name=f'Box {i}', allReceive=0, sort=0) for i in range(1, 33)]
GROUPS, MEMBERS = {}, {}

def fixture(route):
    req = route.request
    u = urlparse(req.url)
    if u.netloc != urlparse(ORIGIN).netloc:
        if u.path.endswith('.json') and 'icons' in parse_qs(u.query):
            icons = parse_qs(u.query)['icons'][0].split(',')
            return route.fulfill(json={'prefix':Path(u.path).stem, 'icons':{i:{'body':'<circle cx="8" cy="8" r="4"/>'} for i in icons}})
        return route.abort()
    if not u.path.startswith('/api/'):
        path = (DIST/u.path.lstrip('/')).resolve()
        if not path.is_relative_to(DIST):
            return route.abort()
        if u.path in ('/', '/inbox'): path = DIST/'index.html'
        return route.fulfill(path=str(path), content_type=mimetypes.guess_type(path.name)[0] or 'application/octet-stream') if path.is_file() else route.abort()
    api = u.path[5:]
    if api == 'my/loginUserInfo':
        value = dict(userId=1, account=BOXES[0], email=BOXES[0]['email'], name='Fixture', permKeys=['account:query'], role={'name':'Fixture'})
    elif api=='setting/websiteConfig':
        value = dict(domainList=['@example.invalid'],title='Synthetic Cloud Mail',manyEmail=0,autoRefresh=1)
    elif api=='account/list':
        offset=int(parse_qs(u.query)['accountId'][0])
        value=BOXES[offset:offset+30]
    elif api=='account/groups':
        if req.method=='PUT':
            data=req.post_data_json; action=data['action']; gid=data.get('groupId')
            if action=='create': GROUPS[max(GROUPS,default=0)+1]=data['name']
            elif action=='rename': GROUPS[gid]=data['name']
            elif action=='delete':
                del GROUPS[gid]
                for k in list(MEMBERS):
                    if MEMBERS[k]==gid: del MEMBERS[k]
            elif action=='move':
                if gid is None: MEMBERS.pop(data['accountId'],None)
                else: MEMBERS[data['accountId']]=gid
            else: raise AssertionError(data)
        value=dict(groups=[dict(id=k,name=v) for k,v in GROUPS.items()], membership=[dict(accountId=k,groupId=v) for k,v in MEMBERS.items()])
    elif api in ('email/list','email/latest'):
        value=dict(list=[], latestEmail={}, total=0) if api=='email/list' else []
    else:
        assert req.method=='GET', (req.method, api)
        value=[]
    return route.fulfill(json={'code':200,'message':'ok','data':value})

def exercise(browser, width):
    GROUPS.clear(); MEMBERS.clear()
    ctx=browser.new_context(locale='zh-CN',viewport={'width':width,'height':850},service_workers='block')
    ctx.route('**/*',fixture)
    ctx.add_init_script("localStorage.setItem('token','synthetic-not-a-token')")
    page=ctx.new_page()
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.set_default_timeout(8000)
    page.goto(ORIGIN+'/inbox',wait_until='domcontentloaded')
    def open_panel():
        if width < 768: page.locator('.more-icon').click()
        expect(page.locator('.account-box')).to_have_class(__import__('re').compile(r'\bshow\b'))
    def button(name): return page.get_by_role('button',name=name,exact=True)
    def menu(name): return page.get_by_role('menuitem',name=name,exact=True)
    def heading(name): return page.locator('.group-heading > button').filter(has_text=name)
    def name_dialog(name):
        dlg=page.locator('.el-message-box:visible')
        dlg.get_by_role('textbox').fill(name)
        dlg.get_by_role('button',name='保存',exact=True).click()
    def move(dest):
        button('box2@example.invalid 的操作').click()
        menu('移动到分组').click()
        dlg=page.get_by_role('dialog',name='移动到分组')
        dlg.get_by_role('combobox').select_option(label=dest)
        dlg.get_by_role('button',name='保存',exact=True).click()
        expect(dlg).not_to_be_visible()
    open_panel()
    expect(page.get_by_text('box2@example.invalid',exact=True).first).to_be_visible()
    button('新建分组').click(); name_dialog('Gmail 转发')
    expect(heading('Gmail 转发')).to_be_visible()
    move('Gmail 转发')
    heading('Gmail 转发').click()
    expect(button('box2@example.invalid 的操作')).to_have_count(0)
    heading('未分组').click()
    # Collapsing everything must not prevent retrieving page two.
    more=button('加载更多邮箱')
    if more.count(): more.click()
    heading('未分组').click()
    expect(button('box32@example.invalid 的操作')).to_have_count(1)
    page.reload(wait_until='domcontentloaded'); open_panel()
    expect(heading('Gmail 转发')).to_have_attribute('aria-expanded','false')
    heading('Gmail 转发').click()
    expect(button('box2@example.invalid 的操作')).to_have_count(1)
    button('Gmail 转发 的操作').click(); menu('重命名分组').click(); name_dialog('日常使用')
    expect(heading('日常使用')).to_be_visible()
    move('未分组'); move('日常使用')
    button('日常使用 的操作').click(); menu('删除分组').click()
    prompt=page.locator('.el-message-box:visible')
    expect(prompt).to_contain_text('不会删除邮箱或邮件')
    prompt.get_by_role('button',name='取消',exact=True).click()
    expect(heading('日常使用')).to_be_visible()
    button('日常使用 的操作').click(); menu('删除分组').click()
    page.locator('.el-message-box:visible').get_by_role('button',name='确定',exact=True).click()
    expect(heading('日常使用')).to_have_count(0)
    expect(button('box2@example.invalid 的操作')).to_have_count(1)
    assert not GROUPS and not MEMBERS
    assert not errors, errors
    ctx.close()
    print(f'{width}px: all account sidebar checks passed', flush=True)

if __name__=='__main__':
    assert (DIST/'index.html').is_file(), 'Build mail-vue first'
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM'),headless=True)
        for width in [1280,390]: exercise(b,width)
        b.close()
