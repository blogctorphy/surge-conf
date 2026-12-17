# 部署到 GitHub Pages（blogctorphy 账号）

前提：仓库 **Public**（免费账号 Pages 要求 Public；配置里不含任何节点密码）。

## 1. 创建仓库

GitHub → New repository → Owner: `blogctorphy` → Name: 例如 `surge-conf` → Public → 创建（不要初始化 README）。

## 2. 推本仓库

```bash
cd /path/to/this/repo
git remote add origin https://github.com/blogctorphy/surge-conf.git
git push -u origin main
```

如果提示需要认证：用 Personal Access Token 替代密码（Fine-grained，授权
`Contents: Read and write` 给该仓库），或配置 SSH key。

## 3. 配置 Pages

1. 仓库 → Settings → Pages → Build and deployment → Source: **GitHub Actions**。
2. Settings → Secrets and variables → Actions → Variables → New repository variable:
   - `SITE_URL` = `https://blogctorphy.github.io/surge-conf`（**不含**结尾斜杠）
3. Actions → `Build & Deploy` → Run workflow（或等下次 push）。

## 4. 确认

- Actions 两 job 都绿：`build`（build + validate）与 `deploy`。
- 浏览器打开 `https://blogctorphy.github.io/surge-conf`，首行应为：
  `#!MANAGED-CONFIG https://blogctorphy.github.io/surge-conf/surge.conf interval=21600 strict=true`
- 打开 `.../ads.list`，应是纯域名列表（不是 404 / HTML 错误页）。
- 校验 SHA256：`shasum -a 256 surge.conf` 与 `dist/SHA256SUMS` 比对（build.py 会写 manifest.txt）。

## 5. 导入 Surge

Surge → 配置 → 导入配置 → 从 URL → 粘贴 `.../surge.conf`。
首次安装后约 6 小时自动更新；立即更新在配置页点"更新"。

## 6. 节点（当前无）

配置里没有订阅组，全部直连。若要走代理：

- 手动节点：在 `profile.template.conf` 的 `[Proxy]` 增加一行 `名称 = protocol, host, port, params`，
  再把 `🇨🇳 回国线路` / `🌍 国际线路` 改成 `select, 名称, DIRECT`（或加智能组），推 main 后生效。
- 订阅：在 `[Proxy Group]` 增加 `📥 订阅 = select, DIRECT, policy-path=<地址>, hidden=true`，
  并在目标组里 `include-other-group="📥 订阅"`。

## 7. 后续更新规则

编辑 `rules/` → 推 main → CI 重新编译发布。Surge 默认 24 小时后重下载规则；
想更快：在模板对应 RULE-SET 行加 `update-interval=3600`，或手动更新配置。

## 注意

- URL 一旦下发就不能改（用户名/仓库名/页面路径改了，旧安装会 404 并保持旧配置）。
- 仓库公开 = 配置公开。`[Proxy]` 只能放节点说明，订阅地址请用你自己的私有入口或导入到 Surge 内部。
- 提交前请确认不含任何密码/ token：`git grep -nE 'password|passwd|token|secret'`。
