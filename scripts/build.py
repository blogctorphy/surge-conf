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
#   domains: 每行一个域名（可加前导 "." 表示含子域） -> 供 DOMAIN-SET 使用
#   rules:   完整规则行 (TYPE,VALUE[,POLICY])        -> 供 RULE-SET 使用
MANIFEST = [
    ("domains/ads.txt",              "ads.list",                  "domains"),
    ("domains/tracking.txt",         "tracking.list",             "domains"),
    ("domains/streaming.txt",        "streaming.list",            "domains"),
    ("domains/ai.txt",               "ai.list",                   "domains"),
    ("rules/china-media.conf",       "china-media.list",          "rules"),
    ("remote/remote-reject-drop.conf",    "remote-reject-drop.list",    "rules"),
    ("remote/remote-reject-domainset.list", "remote-reject-domainset.list", "domainset-plain"),
    ("remote/remote-reject.conf",          "remote-reject.list",         "rules"),
    ("remote/remote-reject-no-drop.conf",  "remote-reject-no-drop.list", "rules"),
    ("remote/remote-ai.conf",              "remote-ai.list",             "rules"),
    ("remote/remote-stream.conf",           "remote-stream.list",         "rules"),
    ("remote/remote-domestic.conf",         "remote-domestic.list",       "rules"),
    ("remote/remote-ip-reject.conf",        "remote-ip-reject.list",      "rules"),
    ("remote/remote-ip-stream.conf",        "remote-ip-stream.list",      "rules"),
    ("remote/remote-ip-china.conf",         "remote-ip-china.list",       "rules"),
    ("remote/remote-china-media.list",      "remote-china-media.list",    "rules"),
]

DOMAIN_RE = re.compile(
    r"^\.?([a-z0-9_\u4e00-\u9fa5]([a-z0-9_\u4e00-\u9fa5-]*[a-z0-9_\u4e00-\u9fa5])?\.)*"
    r"[a-z0-9_\u4e00-\u9fa5-]{1,63}$", re.I)

BUILTIN = {"DIRECT", "REJECT", "REJECT-DROP", "REJECT-NO-DROP", "REJECT-TINYGIF"}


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


def compile_domainset(path: pathlib.Path) -> list[str]:
    """纯域名列表（Sukka domainset 格式） -> DOMAIN / DOMAIN-SUFFIX 规则行。"""
    out, seen = [], set()
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        if "," in line or "=" in line:
            sys.exit(f"{path}:{lineno}: 域名集合行不应包含 , 或 = : {line!r}")
        d = line.lstrip(".")
        if not DOMAIN_RE.match(d):
            sys.exit(f"{path}:{lineno}: 不是合法域名: {line!r}")
        key = d.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(("DOMAIN-SUFFIX," if line.startswith(".") else "DOMAIN,") + d)
    return out


def compile_domainset_plain(path: pathlib.Path) -> list[str]:
    """纯域名列表，保持原样（供 DOMAIN-SET URL 使用；不加前缀、不加规则名）。"""
    out, seen = [], set()
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        if "," in line or "=" in line:
            sys.exit(f"{path}:{lineno}: 域名集合行不应包含 , 或 = : {line!r}")
        d = line.lstrip(".")
        if not DOMAIN_RE.match(d):
            sys.exit(f"{path}:{lineno}: 不是合法域名: {line!r}")
        key = ("." + d.lower()) if line.startswith(".") else d.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(line)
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


def template_policies() -> set[str]:
    """从模板的 [Proxy Group] 段收集策略名（用于校验规则引用）。"""
    names, cur = set(), None
    for raw in TEMPLATE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        m = re.match(r"^\[(.*)\]$", line)
        if m:
            cur = m.group(1)
            continue
        if cur == "Proxy Group" and "=" in line:
            names.add(line.split("=", 1)[0].strip())
    return names


def main():
    site = (os.environ.get("SITE_URL") or "").rstrip("/")
    base_url = site + "/" if site else ""
    if not site:
        print("提示: 未设置 SITE_URL，生成相对路径版本（仅本地预览）", file=sys.stderr)

    DIST.mkdir(exist_ok=True)
    built = {}
    for src, name, kind in MANIFEST:
        path = RULES / src
        if not path.exists():
            sys.exit(f"缺少规则文件: {path}")
        if kind == "domains":
            lines = compile_domains(path)
        elif kind == "domainset":
            lines = compile_domainset(path)
        elif kind == "domainset-plain":
            lines = compile_domainset_plain(path)
        else:
            lines = compile_rules(path)
        body = "".join(l + "\n" for l in lines)
        (DIST / name).write_text(body, encoding="utf-8")
        built[name] = hashlib.sha256(body.encode()).hexdigest()[:16]
        print(f"{src} -> dist/{name} ({len(lines)} 条, {kind})")

    tpl_text = TEMPLATE.read_text(encoding="utf-8")
    if "__RULES_BASE__" not in tpl_text:
        sys.exit("模板缺少占位符 __RULES_BASE__")
    if "#!MANAGED-CONFIG" in tpl_text:
        sys.exit("模板不应含 #!MANAGED-CONFIG（由构建注入）")

    # 规则文件里引用的策略必须存在于模板的 [Proxy Group]
    allowed = template_policies() | BUILTIN
    for src, name, kind in MANIFEST:
        if kind != "rules":
            continue
        for lineno, raw in enumerate((RULES / src).read_text(encoding="utf-8").splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith(("#", ";", "//")):
                continue
            line = line.split(" #")[0].rstrip()
            # 复合规则 (AND/OR/...) 不走策略位；尾部内容哈希注释也跳过
            if line.startswith(("AND", "OR", "(")) or "$content-hash-v1$" in line:
                continue
            parts = [p.strip() for p in line.split(",")]
            # Surge 规则参数不占策略位：no-resolve / extended-matching / pre-matching
            policy = parts[2] if len(parts) >= 3 else ""
            if policy in {"no-resolve", "extended-matching", "pre-matching"} and len(parts) >= 3:
                policy = parts[3] if len(parts) >= 4 else ""
            if policy and policy not in allowed and policy not in {"dns-failed"}:
                sys.exit(f"{RULES / src}:{lineno}: 规则引用了模板中不存在的策略 {policy!r}")

    profile = tpl_text.replace("__RULES_BASE__", base_url)
    if site:
        header = f"#!MANAGED-CONFIG {site}/surge.conf interval=21600 strict=true\n"
        profile = header + "# 由 CI 生成：profile.template.conf + rules/*\n" + profile
    (DIST / "surge.conf").write_text(profile, encoding="utf-8")

    lines = ["# rules build manifest", ""]
    for src, name, kind in MANIFEST:
        lines.append(f"{src}\t{name}\t{kind}\t{built[name]}")
    (DIST / "manifest.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    refs = set(re.findall(r"RULE-SET,(https?://[^,\s]+)", profile))
    for url in sorted(refs):
        if url.rstrip("/").split("/")[-1] not in built:
            sys.exit(f"profile 引用了未生成的规则集: {url}")
    print(f"built: dist/surge.conf ({len(profile)} bytes), {len(built)} rule files")


if __name__ == "__main__":
    main()
