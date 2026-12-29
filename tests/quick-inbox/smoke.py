"""Desktop and phone browser tests using synthetic data, never a real mailbox."""
import os, sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'mailbox-groups'))
import sidebar_smoke as base
requests=[]
def fixture(route):
    req=route.request; u=urlparse(req.url); api=u.path[5:]
    if u.netloc==urlparse(base.ORIGIN).netloc:
        if u.path=='/quick-inbox' or u.path=='/inbox/messages':
            return route.fulfill(path=str(base.DIST/'index.html'),content_type='text/html')
        if api=='my/loginUserInfo':
            value=dict(userId=1,account=base.BOXES[0],email=base.BOXES[0]['email'],name='Fixture',permKeys=['account:query','account:add'],role={'name':'Fixture'})
        elif api=='setting/websiteConfig':
            value=dict(domainList=['@example.com','@example.net'],title='Cloud Mail',manyEmail=0,addEmail=0,addEmailVerify=1,minEmailPrefix=3,autoRefresh=1)
        elif api=='account/add':
            data=req.post_data_json; requests.append(data)
            assert data['groupId'] in base.GROUPS
            box=dict(accountId=len(base.BOXES)+1,email=data['email'],name=data['email'].split('@')[0],allReceive=0,sort=0,addVerifyOpen=False)
            base.BOXES.append(box);base.MEMBERS[box['accountId']]=data['groupId']; value=box
        elif api=='email/list':
            q=parse_qs(u.query); aid=int(q['accountId'][0])
            assert q['allReceive']==['0']
            rows=[] if aid<=32 else [dict(emailId=101,subject='Synthetic verification',name='Demo',sendEmail='example@example.invalid',code='123456',createTime='2026-12-29 07:00:00',listText='Demo only',text='Demo only',recipient='[]',unread=1,attList=[],content='')]
            value=dict(list=rows,total=len(rows),latestEmail={})
        elif api=='email/read':
            value=None
        else:
            return base.fixture(route)
        return route.fulfill(json=dict(code=200,message='ok',data=value))
    return base.fixture(route)
def exercise(browser,width):
    base.BOXES[:]=[dict(accountId=i,email=f'box{i}@example.invalid',name=f'Box {i}',allReceive=0,sort=0) for i in range(1,33)]
    base.GROUPS.clear();base.MEMBERS.clear();base.GROUPS[1]='项目';requests.clear()
    ctx=browser.new_context(locale='zh-CN',viewport={'width':width,'height':850},service_workers='block')
    ctx.route('**/*',fixture)
    ctx.add_init_script("localStorage.setItem('token','synthetic-not-a-token')")
    page=ctx.new_page(); errors=[]; page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_default_timeout(10000)
    page.goto(base.ORIGIN+'/quick-inbox',wait_until='domcontentloaded')
    button=lambda s:page.get_by_role('button',name=s,exact=True)
    expect(page.get_by_role('heading',name='快捷收件')).to_be_visible()
    button('随机名称').click()
    inp=page.locator('.form-grid input').first
    assert inp.input_value().startswith('mail')
    inp.fill('demo-mail')
    page.locator('.form-grid .el-select').nth(0).click()
    page.get_by_role('option',name='@example.net',exact=True).click()
    page.locator('.setup button').filter(has_text='新建分组').click()
    prompt=page.locator('.el-message-box:visible')
    prompt.get_by_role('textbox').fill('学习')
    prompt.get_by_role('button',name='保存',exact=True).click()
    expect(page.locator('.form-grid .el-select').nth(1)).to_contain_text('学习')
    button('创建邮箱').click()
    expect(page.locator('.address strong')).to_have_text('demo-mail@example.net')
    expect(page.locator('.address')).to_contain_text('学习')
    assert requests[-1]['groupId']==2
    expect(page.get_by_text('Synthetic verification',exact=True)).to_be_visible()
    expect(button('123456')).to_be_visible()
    page.screenshot(path=f'/tmp/quick-inbox-{width}.png',full_page=True)
    button('查看原文').click()
    expect(page.locator('.email-title')).to_have_text('Synthetic verification')
    expect(page.get_by_text('Demo only',exact=True)).to_be_visible()
    page.go_back()
    expect(page.get_by_role('heading',name='快捷收件')).to_be_visible()
    expect(page.locator('.form-grid .el-select').nth(1)).to_contain_text('学习')
    assert not errors,errors
    ctx.close();print(f'{width}px quick inbox creation/group/code/original verified',flush=True)
if __name__=='__main__':
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
        for w in [1280,390]:exercise(b,w)
        b.close()
