#!/usr/bin/env python3
"""把 rules/ 里的列表编译成 dist/*.list，并用 profile.template.conf 生成 dist/surge.conf。

用法:
  SITE_URL=https://USER.github.io/REPO python3 scripts/build.py
  python3 scripts/build.py            # 不设 SITE_URL 则生成相对路径版本（本地预览）
"""
import hashlib, os, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RULES = ROOT / "rules"
DIST = ROOT / "dist"
TEMPLATE = ROOT / "profile.template.conf"

# source -> (输出名, 类型)
#   domains: 每行一个域名（可加前导 "." 表示含子域） -> DOMAIN-SET 用的纯域名列表
#   rules:   完整规则行 (TYPE,VALUE[,POLICY])       -> 供 RULE-SET 使用
MANIFEST = [
    ("domains/ads.txt",         "ads.list",         "domains"),
    ("domains/tracking.txt",    "tracking.list",    "domains"),
    ("domains/streaming.txt",   "streaming.list",   "domains"),
    ("domains/ai.txt",          "ai.list",          "domains"),
    ("rules/china-media.conf",  "china-media.list", "rules"),
]

DOMAIN_RE = re.compile(
    r"^\.?([a-z0-9_\u4e00-\u9fa5]([a-z0-9_\u4e00-\u9fa5-]*[a-z0-9_\u4e00-\u9fa5])?\.)*"
    r"[a-z0-9_\u4e00-\u9fa5-]{1,63}$", re.I)


def compile_domains(path: pathlib.Path) -> list[str]:
    out, seen = [], set()
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        if "," in line or "=" in line:
            sys.exit(f"{path}:{lineno}: 域名列表行不应包含 , 或 = : {line!r}")
        d = line.lstrip(".")
        if not DOMAIN_RE.match(d):
            sys.exit(f"{path}:{lineno}: 不是合法域名: {line!r}")
        key = d.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append("." + d if line.startswith(".") else d)
    return out


def compile_rules(path: pathlib.Path) -> list[str]:
    out = []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        if line.startswith("FINAL"):
            sys.exit(f"{path}:{lineno}: 规则集里不能含 FINAL")
        if line.count(",") < 1:
            sys.exit(f"{path}:{lineno}: 规则行需为 TYPE,VALUE[,POLICY]: {line!r}")
        out.append(line)
    return out


def main():
    site = (os.environ.get("SITE_URL") or "").rstrip("/")
    base_url = site + "/" if site else ""  # 模板占位符含结尾斜杠
    if not site:
        print("提示: 未设置 SITE_URL，生成相对路径版本（仅本地预览）", file=sys.stderr)

    DIST.mkdir(exist_ok=True)
    built = {}
    for src, name, kind in MANIFEST:
        path = RULES / src
        if not path.exists():
            sys.exit(f"缺少规则文件: {path}")
        lines = compile_domains(path) if kind == "domains" else compile_rules(path)
        body = "".join(l + "\n" for l in lines)
        (DIST / name).write_text(body, encoding="utf-8")
        built[name] = hashlib.sha256(body.encode()).hexdigest()[:16]
        print(f"{src} -> dist/{name} ({len(lines)} 条, {kind})")

    tpl = TEMPLATE.read_text(encoding="utf-8")
    if "__RULES_BASE__" not in tpl:
        sys.exit("模板缺少占位符 __RULES_BASE__")
    if "#!MANAGED-CONFIG" in tpl:
        sys.exit("模板不应含 #!MANAGED-CONFIG（由构建注入）")

    profile = tpl.replace("__RULES_BASE__", base_url)
    if site:
        header = f"#!MANAGED-CONFIG {site}/surge.conf interval=21600 strict=true\n"
        profile = header + "# 由 CI 生成：profile.template.conf + rules/*\n" + profile
    (DIST / "surge.conf").write_text(profile, encoding="utf-8")

    lines = ["# rules build manifest", ""]
    for src, name, kind in MANIFEST:
        lines.append(f"{src}\t{name}\t{kind}\t{built[name]}")
    (DIST / "manifest.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 校验：规则文件里引用的策略必须存在于配置模板
    tpl_policies = set(re.findall(r"^[^=#
][^=]*= .*?", TEMPLATE.read_text(encoding="utf-8"), re.M))
    tpl_names = set()
    for line in TEMPLATE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith(("#", ";", "//")) or "=" not in s:
            continue
        if s.startswith("["):
            continue
        # 只处理 [Proxy Group] 段内的策略名
        tpl_names.add(s.split("=", 1)[0].strip())
    for src, name, kind in MANIFEST:
        if kind != "rules":
            continue
        for line in (RULES / src).read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith(("#", ";", "//")):
                continue
            parts = [p.strip() for p in s.split(",")]
            if len(parts) >= 3 and parts[2] not in tpl_names and parts[2] not in (
                    "DIRECT", "REJECT", "REJECT-DROP", "REJECT-NO-DROP", "REJECT-TINYGIF"):
                sys.exit(f"{src}: 规则引用了模板中不存在的策略 {parts[2]!r}")

    refs = set(re.findall(r"RULE-SET,(https?://[^,\s]+)", profile))
    for url in sorted(refs):
        name = url.rstrip("/").split("/")[-1]
        if name not in built:
            sys.exit(f"profile 引用了未生成的规则集: {url}")
    print(f"built: dist/surge.conf ({len(profile)} bytes), {len(built)} rule files")


if __name__ == "__main__":
    main()
