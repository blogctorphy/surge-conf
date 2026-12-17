# Surge 海外用户配置（自建远程规则集 · GitHub Pages）

一个 Surge 配置 + 一套**自己维护**的远程规则集：规则写在 `rules/`，CI 编译成 `.list` 并发布到 Pages，
配置里只写稳定 URL，更新规则不需要改配置。

当前**无节点订阅**：所有流量直连（回国/国际组都只有 DIRECT）。以后加入手动节点，写在 `[Proxy]`，
再把对应组成员改成 `节点名, DIRECT`；或自行添加订阅组。

## 目录

```
rules/remote/*             第三方规则集镜像（Sukka / blackmatrix7），见 NOTICE.md 与许可
                          （这是本配置唯一的规则来源；构建只生成被配置引用的 11 個文件）
profile.template.conf      配置模板（__RULES_BASE__ 占位符由构建替换）
scripts/build.py           编译 rules -> dist/*.list，生成 dist/surge.conf + manifest.txt
scripts/validate.py        校验生成的配置（区段、策略组引用、FINAL、规则集存在性）
.github/workflows/build.yml  push 到 main：构建 + 校验 + Pages 发布
dist/                      构建产物（已提交，CI 跑通前可用）
```

## 首次部署

1. 新建 Public 仓库，推上去。
2. Settings → Pages → Source 选 **GitHub Actions**。
3. Settings → Secrets and variables → Actions → Variables 新增 `SITE_URL` =
   你的 Pages 地址（如 `https://USER.github.io/REPO`，不含结尾斜杠）。没有它 Build 会失败。
4. Actions 跑 `Build & Deploy` 成功后，地址是 `https://USER.github.io/REPO/surge.conf`。

## 入口页

Pages 根目录 `index.html` 由 CI 生成（`scripts/build.py`），包含导入链接、11 个规则表的大小与 SHA256 前缀、
以及 `NOTICE.md` / `SHA256SUMS` 链接。无需手动编辑。

## 导入 / 更新

- 导入：Surge → 配置 → 从 URL 导入 `.../surge.conf`（含 `#!MANAGED-CONFIG`，约 6 小时自动更新）。
- 更新规则：改 `rules/` 里文件 → 推 main → CI 重新编译发布。Surge 按 RULE-SET 的更新间隔（默认 24 小时）
  重新下载；想立刻生效，更新配置或重启 App。
- 想更快拿到新规则：把模板里对应 RULE-SET 行的 `update-interval` 改小（如 3600），或手动更新。

## 内嵌第三方规则（不再远程拉取）

`rules/remote/` 里是 Sukka's Ruleset 与 blackmatrix7 ChinaMedia 的镜像，CI 编译后由本站服务，
配置不再指向 ruleset.skk.moe / raw.githubusercontent.com。许可与来源见 `NOTICE.md`。
其中 `remote-reject-domainset.list` 约 3.3 MB（纯域名，供 DOMAIN-SET），是整个规则集的主要体积；
如果你想减小体积，可删掉对应的 RULE-SET 行或替换为更小的自建列表。

## 写规则的注意事项

- 域名列表（`rules/domains/*.txt`）：编译后作为 `DOMAIN-SET` 使用，纯域名，无需 DNS 解析；
  配置中通常加 `extended-matching`（也匹配 TLS SNI / Host）。用 `DOMAIN-SET` 适合海量纯域名。
- 规则列表（`rules/rules/*.conf`）：原样输出作为 `RULE-SET`，可含 `IP-CIDR`、`USER-AGENT`、
  `PROCESS-NAME`（Mac）等；含 IP 规则时**不要**加 `no-resolve`，否则这些规则对域名请求不会生效。
- 规则集里不能出现 `FINAL`（构建会报错）。
- 域名列表行不允许逗号/等号；构建会校验域名格式并去重（保留顺序）。
- 策略名必须与 `profile.template.conf` 中的 `[Proxy Group]` 完全一致（含 emoji/空格），
  改策略名要同步改模板和规则行。

## 安全

- 仓库公开 → 配置里不要放节点密码；订阅地址同理。节点用你自己的订阅服务或私有化部署。
- `dist/` 是构建产物，CI 会覆盖；本地 `SITE_URL=... python3 scripts/build.py` 可预览。

## 本地预览 / 校验

```bash
SITE_URL=https://USER.github.io/REPO python3 scripts/build.py
python scripts/validate.py dist/surge.conf
```
