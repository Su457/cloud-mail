# 邮箱账号分组（自定义分支）

维护分支：`custom/mail-groups`。基线为 `Su457/cloud-mail` 的 v3.6.1（`b7d048a`）。这是**邮箱账号**分组，不是给一封封邮件打标签；也不按主题或发件人自动分类。

在收件箱左侧的邮箱列表点「新建分组」，可自行建立「Gmail 转发」「日常使用」等分类。点某个邮箱的齿轮 →「移动到分组」，选择目标或「未分组」。点组名可折叠/展开，右边的「⋯」可重命名或删除。在手机窄屏先打开收件箱上方的邮箱列表按钮。空组也可见。没有分组时保留原有的平铺视图。

- 分组和归属由登录用户独立管理，保存在 D1，可在其他设备刷新后看到；折叠偏好只保存在各浏览器本地。每人最多 64 组，组名为 1–48 个字符。
- 现有邮箱默认不分组，删除分组始终只删除**分类信息**，不会删除邮箱或邮件；同一邮箱一次属于一个组。
- 要使用自定义版本，须发布配套前、后端并执行本项目已有的数据库初始化步骤。初始化幂等，只为本功能添加两个 `custom_mailbox_*` 表，不会改写原邮箱与邮件。建议先用独立测试 Worker/D1 验证，不与线上共用资源。
- 后续先按正常流程升级干净的主分支，再把该稳定提交合入本自定义分支，在隔离环境复跑下述检查。若上游改了账号侧栏、权限映射或初始化入口，重点审阅这些文件的冲突。切回原版不会识别自定义分组；保留自定义表可留存原分组。备份 D1 时包含这两张表。
- 现有 Cloudflare 部署 workflow 自动触发仅监听 main；本分支没有新增自动发布或数据库远程命令。不要在本分支手动用生产凭证运行部署 workflow，除非确实计划部署。

## 本地验证（无真实邮箱或线上凭证）

从仓库根目录运行：
1. Node 22.13+：`node --test tests/mailbox-groups/backend.test.mjs`。对内存 SQLite 验证分组操作、账号隔离、限制和删除安全性。
2. `pnpm --dir mail-vue install --frozen-lockfile`，`pnpm --dir mail-vue run build`。
3. 安装 Python Playwright 及 Chromium（或用环境变量 `CHROMIUM` 指定现有 Chromium 二进制），运行 `python tests/mailbox-groups/sidebar_smoke.py`。使用正式构建出的收件箱页面、32 个虚构邮箱与本地拦截的请求，检查桌面和手机宽度。不会打开线上页面。
4. 可选：在 mail-worker 安装依赖后运行 `pnpm --dir mail-worker exec wrangler deploy --dry-run --config wrangler-dev.toml` 离线打包。**不要执行 mail-worker 的 npm test**，上游这个脚本实际是部署命令。
