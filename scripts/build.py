#!/usr/bin/env python3
"""生成 dist/：surge.conf（managed）、manual.conf（无头）、index.html、SHA256SUMS。"""
import hashlib, os, pathlib, re, sys, urllib.parse

SRC = pathlib.Path("src/surge.conf")
OUT = pathlib.Path("dist")
SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")  # 例: https://user.github.io/repo

def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def main():
    if not SITE_URL:
        sys.exit("SITE_URL 环境变量未设置")
    src = SRC.read_text(encoding="utf-8")
    if any(l.startswith("#!MANAGED-CONFIG") for l in src.splitlines()):
        sys.exit("src/surge.conf 不应含 #!MANAGED-CONFIG 头（dist 脚本会加）")

    # ① 自动更新版：保留源内容，补 MANAGED-CONFIG 头（interval <= 86400）
    managed = (
        "#!MANAGED-CONFIG " + SITE_URL + "/surge.conf interval=21600 strict=true\n"
        "# 由 CI 生成，请修改 src/surge.conf\n"
    ) + (src if src.endswith(chr(10)) else src + chr(10))
    # ② 手动导入版：去掉任何 managed 头
    manual = re.sub(r"(?m)^#!MANAGED-CONFIG.*\n", "", src)
    if any(l.startswith("#!MANAGED-CONFIG") for l in manual.splitlines()):
        sys.exit("src/surge.conf 含多余的 #!MANAGED-CONFIG 头")

    OUT.mkdir(exist_ok=True)
    for name, content in (("surge.conf", managed), ("manual.conf", manual)):
        (OUT / name).write_text(content, encoding="utf-8")

    # ③ 索引页（纯 HTML，无 JS 依赖）
    page = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Surge 海外用户配置</title>
<style>
 body{{font:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"PingFang SC","Microsoft YaHei",sans-serif;
      max-width:640px;margin:0 auto;padding:32px 20px 64px;color:#1f2328;background:#fff}}
 h1{{font-size:22px;margin:0 0 4px}} p.sub{{color:#59636e;margin:0 0 24px}}
 h2{{font-size:16px;margin:28px 0 8px}}
 a.btn{{display:block;padding:14px 16px;border-radius:10px;background:#0969da;color:#fff;text-decoration:none;font-weight:600;margin:8px 0}}
 a.btn.secondary{{background:#eaeef2;color:#1f2328}}
 code{{background:#f6f8fa;padding:2px 5px;border-radius:5px;font-size:13px}}
 ol{{line-height:1.7}} .note{{background:#fff8c5;border:1px solid #d4a72c;border-radius:8px;padding:10px 12px;font-size:14px}}
 .url{{word-break:break-all;font-size:13px}}
</style></head><body>
<h1>Surge 海外用户配置</h1>
<p class="sub">默认直连 · 国区版权内容走回国线路 · 可选国际节点 · 自动更新</p>

<a class="btn" href="{SITE_URL}/surge.conf">自动更新版（推荐，Surge 导入）</a>
<a class="btn secondary" href="{SITE_URL}/manual.conf">手动导入版（不自动更新）</a>

<h2>导入步骤</h2>
<ol>
<li>Surge → 配置 → 导入配置 → 从 URL，粘贴上面的 <code>surge.conf</code> 地址。</li>
<li>首次安装后会每 6 小时检查一次更新（<code>strict=true</code>，更新失败保持旧配置）。</li>
<li>想立刻更新：配置页 → 该配置 → 更新，或重启 App。</li>
<li>用 <code>manual.conf</code> 导入则不会自动更新。</li>
</ol>

<h2>地址</h2>
<p class="url">{SITE_URL}/surge.conf<br>{SITE_URL}/manual.conf</p>

<div class="note">仓库是公开的：请勿在配置里写节点密码或订阅地址。订阅请导入到 Surge 内部的 [Proxy]，或自己托管。</div>

<p style="color:#59636e;font-size:13px;margin-top:32px">
SHA256(surge.conf): <code>{hashlib.sha256(managed.encode()).hexdigest()}</code>
</p>
</body></html>"""
    (OUT / "index.html").write_text(page, encoding="utf-8")

    sums = "".join(
        f"{sha256((OUT / n).read_bytes())}  {n}\n"
        for n in ("surge.conf", "manual.conf", "index.html")
    )
    (OUT / "SHA256SUMS").write_text(sums, encoding="utf-8")
    print(f"built: {len(managed)} bytes managed, {len(manual)} bytes manual")

if __name__ == "__main__":
    main()
