# 快捷收件 / Quick inbox

## 使用流程
登录 Cloud Mail 后，从侧边栏进入「快捷收件」（`/quick-inbox`）。
填写邮箱名称，或者点击随机名称；从系统已配置的域名中选择后缀，再选择已有分组（或当场新建）。
点击创建后，邮箱地址和分组一次性保存，并切换至该地址的收件箱。
可复制地址、切换已有邮箱、查看邮件原文，以及复制系统原有验证码识别功能生成的验证码。
普通收件箱的创建邮箱窗口也支持选择分组。

## 设计与权限
- 沿用已登录用户的权限、域名白名单、邮箱数量限制、邮件接收规则及 Turnstile 设置。
- 不新增公开接口，不自动注册第三方服务，不引入新的邮件转发通道。
- 使用现有 D1 账号、分组及邮件记录。创建到分组时使用 D1 batch 的事务保证：若目标分组消失或不属于当前用户，邮箱创建与分组写入不会出现部分成功。
- 每次只创建一个用户明确选择的邮箱；随机按钮只生成名称，不发起请求。
- 分组和域名偏好按 Cloud Mail 用户存储在本地浏览器，分组实际成员关系仍存储在 D1。
- 收件列表明确限定所选邮箱，不使用「全部收取」；原文字段由已有邮件详情界面安全渲染。
- 刷新使用原有 WebSocket 服务，遵守系统自动刷新开关；支持手动刷新。验证码显示已有识别结果，不发起额外 AI 请求。
- 不修改现有域名、DNS、Telegram、Resend、生产数据库表结构或部署配置。

## 验证
在项目根目录执行：
```sh
node --test tests/mailbox-groups/backend.test.mjs
(cd mail-vue && npm run build)
CHROMIUM=/path/to/chromium python tests/mailbox-groups/sidebar_smoke.py
CHROMIUM=/path/to/chromium python tests/quick-inbox/smoke.py
(cd mail-worker && pnpm wrangler deploy --dry-run)
```
浏览器测试采用虚拟邮件与分组，不接触生产邮箱。
部署时在 GitHub Actions 手动选择此分支；不会因推送此分支而自动发布生产。

## 独立 QuickMail 网站

当主站自定义域名称为 `mail.<domain>`，本分支的部署工作流同时声明同一 Worker 的 `quickmail.<domain>` 自定义域。独立入口通过同源 API 访问原邮箱数据库，使用原有账号登录（不同站点各自保留登录态），主页不显示 Cloud Mail 的导航、管理页面或写信模块。独立入口可以选择已有邮箱或按分组新建邮箱、复制地址/验证码、在独立弹窗阅读原文；自动刷新开关只影响独立站本地偏好，不改变系统设置。它不是公开临时邮箱服务。
