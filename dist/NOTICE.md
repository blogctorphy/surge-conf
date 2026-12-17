# NOTICE — 本仓库内嵌的第三方规则集

以下规则数据来自第三方项目，已镜像到 `rules/remote/`（构建时编译到 `dist/*.list`）。
使用前请遵循各自许可；这是数据镜像，不暗示作者与你有任何关系。

## Sukka's Ruleset (https://github.com/SukkaW/Surge, https://ruleset.skk.moe)
- `remote-reject.conf` / `remote-reject-drop.conf` / `remote-reject-no-drop.conf`
  / `remote-reject-domainset.list` / `remote-ai.conf` / `remote-stream.conf` /
  `remote-domestic.conf` / `remote-ip-reject.conf` / `remote-ip-stream.conf`
  许可：AGPL-3.0（`remote-ip-china.conf` 为 CC BY-SA 2.0）
- 数据源与生成时间见各文件顶部注释（含 `$content-hash-v1$`）。
- 若你分发基于这些规则的衍生作品，需遵守 AGPL-3.0 / CC BY-SA 的条款。

## blackmatrix7 / ios_rule_script (https://github.com/blackmatrix7/ios_rule_script)
- `remote-china-media.list`（ChinaMedia）
  许可：原项目许可（请查看该仓库 LICENSE），数据来源见文件顶部注释。

## 本仓库自建
- `rules/domains/*` 与 `rules/rules/china-media.conf` 之外的手动条目：由本仓库维护。
- `profile.template.conf` 的结构与注释：最初基于一份公开的 Surge 海外用户配置，
  现已删除订阅组并改为自建规则集；文字与结构的归属请以原作者/该配置的来源为准。
