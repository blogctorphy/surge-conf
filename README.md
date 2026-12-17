# Surge 海外用户配置（GitHub 托管）

一个 Surge 配置的发布仓库：用 GitHub Pages 托管，用 `#!MANAGED-CONFIG` 让 Surge 自动更新。

## 仓库结构

```
.github/workflows/build.yml   # 校验 + 生成 dist
scripts/build.py              # 生成 dist/surge.conf、index.html、SHA256
scripts/validate.py           # 静态校验（无需 Surge 即可跑）
src/surge.conf                # 唯一的源文件（改这个，别动 dist/）
dist/                         # 由 CI 生成，提交后发布到 Pages
```

## 首次部署（10 分钟）

1. 新建 GitHub 仓库（Public；GitHub Pages 需要 Public，或 Pro 的 Private Pages）。
2. 把本仓库文件推上去。
3. 仓库 → Settings → Pages → Build and deployment → Source 选 **GitHub Actions**。
4. 仓库 → Settings → Secrets and variables → Actions → Variables 新增 `SITE_URL` = 你的 Pages 地址（如 `https://USER.github.io/REPO`），否则 Build 会直接失败。
5. 打开 Actions 里最新一次 `Build & Deploy` 跑完。
6. 得到地址：`https://<user>.github.io/<repo>/surge.conf`

## 关于 dist/

`dist/` 已提交，Actions 跑通前地址即可用。改 `src/surge.conf` 后推 main，CI 会把新内容产出为 artifact 发布；
想让仓库里的 `dist/` 也始终与源一致，可在 workflow 最后加一步 commit 并 push（需 `contents: write`），
或者干脆不查看 `dist/`，以 CI 构建结果为准。

## 导入（iOS / Mac）

1. Surge → 配置 → 从 URL/文件导入，粘贴 `.../surge.conf` 的地址（或在 Safari 打开该地址后"导入配置"）。
2. 首次安装后每 `interval` 秒检查一次更新；`strict=true` 表示更新失败时保持旧配置。
3. 想立刻更新：Surge 配置页 → 配置 → 更新（或重启 App 让它重新拉取）。

手动导入（不走自动更新）：用 `dist/manual.conf`（同内容、无 MANAGED-CONFIG 头）。

## 更新

改 `src/surge.conf` → 推 main → Actions 自动重新生成并发布。
不需要在 App 里任何操作；下次更新检查时会拉取新版本。

## 注意

- **仓库是公开的**：配置里不放任何节点密码/订阅；节点订阅地址写在 `[Proxy]` 或 `[Proxy Group]` 里会被公开。
  想保密 → 自己建一个只含 `src/` 的私仓 + 自己托管（见下），或把订阅地址放到 Surge 里手动导入，配置里不写。
- GitHub Pages 的 URL 必须稳定（不能换仓库名/用户名），否则 MANAGED-CONFIG 指向 404。
- 每个请求都会命中 GitHub 的 CDN，别设极短的 `interval`（建议 ≥ 3600）。
- 只适合 Surge（配置语法是 Surge 专属）。其他客户端请用各自格式。