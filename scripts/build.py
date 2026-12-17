#!/usr/bin/env python3
"""Compile the lists in rules/ into dist/*.list and generate dist/surge.conf from profile.template.conf.

Usage:
  SITE_URL=https://USER.github.io/REPO python3 scripts/build.py
  python3 scripts/build.py            # without SITE_URL, produce relative paths (local preview)
"""
import hashlib, os, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RULES = ROOT / "rules"
DIST = ROOT / "dist"
TEMPLATE = ROOT / "profile.template.conf"

# source -> (output name, type)
#   domains: one domain per line (leading "." includes subdomains) -> used by DOMAIN-SET
#   rules:   full rule lines (TYPE,VALUE[,POLICY])   -> used by RULE-SET
MANIFEST = [
    ("remote/reject-drop.conf",     "reject-drop.list",         "rules"),
    ("remote/reject-domainset.list", "reject-domainset.list",   "domainset-plain"),
    ("remote/reject.conf",           "reject.list",              "rules"),
    ("remote/reject-no-drop.conf",   "reject-no-drop.list",      "rules"),
    ("remote/ai.conf",               "ai.list",                  "rules"),
    ("remote/stream.conf",           "stream.list",              "rules"),
    ("remote/domestic.conf",         "domestic.list",            "rules"),
    ("remote/ip-reject.conf",        "ip-reject.list",           "rules"),
    ("remote/ip-stream.conf",        "ip-stream.list",           "rules"),
    ("remote/ip-china.conf",         "ip-china.list",            "rules"),
    ("remote/china-media.list",      "china-media.list",         "rules"),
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
            sys.exit(f"{path}:{lineno}: domain list lines must not contain , or = : {line!r}")
        d = line.lstrip(".")
        if not DOMAIN_RE.match(d):
            sys.exit(f"{path}:{lineno}: not a valid domain: {line!r}")
        key = d.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append("." + d if line.startswith(".") else d)
    return out


def compile_domainset(path: pathlib.Path) -> list[str]:
    """Plain domain list (Sukka domainset format) -> DOMAIN / DOMAIN-SUFFIX rule lines."""
    out, seen = [], set()
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        if "," in line or "=" in line:
            sys.exit(f"{path}:{lineno}: domain set lines must not contain , or = : {line!r}")
        d = line.lstrip(".")
        if not DOMAIN_RE.match(d):
            sys.exit(f"{path}:{lineno}: not a valid domain: {line!r}")
        key = d.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(("DOMAIN-SUFFIX," if line.startswith(".") else "DOMAIN,") + d)
    return out


def compile_domainset_plain(path: pathlib.Path) -> list[str]:
    """Plain domain list, kept as-is (for DOMAIN-SET URLs; no prefixes, no rule names)."""
    out, seen = [], set()
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        if "," in line or "=" in line:
            sys.exit(f"{path}:{lineno}: domain set lines must not contain , or = : {line!r}")
        d = line.lstrip(".")
        if not DOMAIN_RE.match(d):
            sys.exit(f"{path}:{lineno}: not a valid domain: {line!r}")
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
            sys.exit(f"{path}:{lineno}: rule sets must not contain FINAL")
        if line.count(",") < 1:
            sys.exit(f"{path}:{lineno}: rule lines must be TYPE,VALUE[,POLICY]: {line!r}")
        out.append(line)
    return out


def template_policies() -> set[str]:
    """Collect policy names from the template's [Proxy Group] section (for reference checks)."""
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
        print("Note: SITE_URL not set; generating relative paths (local preview only)", file=sys.stderr)

    DIST.mkdir(exist_ok=True)
    built = {}
    for src, name, kind in MANIFEST:
        path = RULES / src
        if not path.exists():
            sys.exit(f"missing rule file: {path}")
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
        print(f"{src} -> dist/{name} ({len(lines)} entries, {kind})")

    tpl_text = TEMPLATE.read_text(encoding="utf-8")
    if "__RULES_BASE__" not in tpl_text:
        sys.exit("template is missing the __RULES_BASE__ placeholder")
    if "#!MANAGED-CONFIG" in tpl_text:
        sys.exit("template must not contain #!MANAGED-CONFIG (injected by the build)")

    # Policies referenced by rule files must exist in the template's [Proxy Group]
    allowed = template_policies() | BUILTIN
    for src, name, kind in MANIFEST:
        if kind != "rules":
            continue
        for lineno, raw in enumerate((RULES / src).read_text(encoding="utf-8").splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith(("#", ";", "//")):
                continue
            line = line.split(" #")[0].rstrip()
            # Compound rules (AND/OR/...) do not use a policy slot; skip trailing hash comments too
            if line.startswith(("AND", "OR", "(")) or "$content-hash-v1$" in line:
                continue
            parts = [p.strip() for p in line.split(",")]
            # Surge rule parameters do not occupy the policy slot: no-resolve / extended-matching / pre-matching
            policy = parts[2] if len(parts) >= 3 else ""
            if policy in {"no-resolve", "extended-matching", "pre-matching"} and len(parts) >= 3:
                policy = parts[3] if len(parts) >= 4 else ""
            if policy and policy not in allowed and policy not in {"dns-failed"}:
                sys.exit(f"{RULES / src}:{lineno}: rule references a policy that does not exist in the template: {policy!r}")

    profile = tpl_text.replace("__RULES_BASE__", base_url)
    if site:
        header = f"#!MANAGED-CONFIG {site}/surge.conf interval=21600 strict=true\n"
        profile = header + "# Generated by CI: profile.template.conf + rules/*\n" + profile
    (DIST / "surge.conf").write_text(profile, encoding="utf-8")

    lines = ["# rules build manifest", ""]
    for src, name, kind in MANIFEST:
        lines.append(f"{src}\t{name}\t{kind}\t{built[name]}")
    (DIST / "manifest.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Entry page
    def esc(s: str) -> str:
        return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    kind_label = {"domains": "Domain", "domainset-plain": "Domain set", "rules": "Rules"}
    rows = []
    for src, name, kind in MANIFEST:
        size = (DIST / name).stat().st_size
        label = kind_label.get(kind, kind)
        rows.append(
            "<tr>"
            + f"<td>{esc(label)}</td>"
            + f"<td><code>{esc(name)}</code></td>"
            + f"<td>{esc(src)}</td>"
            + f'<td class="n">{size:,} B</td>'
            + f'<td class="n">{built[name][:12]}</td>'
            + "</tr>"
        )
    managed_url = f"{site}/surge.conf" if site else "/surge.conf"
    if site:
        manual_url = site + "/manual.conf"
        notice_url = site + "/NOTICE.md"
        sums_url = site + "/SHA256SUMS"
    else:
        manual_url = "/manual.conf"
        notice_url = "/NOTICE.md"
        sums_url = "/SHA256SUMS"
    page = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Surge Overseas Configuration</title>
<style>
 :root{{color-scheme:light dark}}
 body{{font:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"PingFang SC","Microsoft YaHei",sans-serif;
      max-width:760px;margin:0 auto;padding:32px 20px 64px;line-height:1.6}}
 h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:17px;margin:32px 0 10px}}
 p.sub{{color:#6b7280;margin:0 0 24px}}
 a.btn{{display:block;padding:14px 16px;border-radius:10px;background:#0969da;color:#fff;
      text-decoration:none;font-weight:600;margin:10px 0}}
 a.btn.secondary{{background:#eaeef2;color:#1f2328}}
 code,.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:13px}}
 .url{{word-break:break-all;font-size:13px}}
 table{{width:100%;border-collapse:collapse;font-size:13px;margin:12px 0}}
 th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid rgba(128,128,128,.25);vertical-align:top}}
 th{{position:sticky;top:0;background:inherit}}
 td.n,th:nth-child(-n+2){{white-space:nowrap}}
 .note{{background:rgba(214,158,46,.14);border:1px solid rgba(214,158,46,.5);border-radius:8px;padding:10px 12px;font-size:14px}}
 .muted{{color:#6b7280;font-size:13px}}
</style></head><body>
<h1>Surge Overseas Configuration</h1>
<p class="sub">Default direct · ads/tracking blocking and routing by this site's rule sets · no subscription nodes</p>

<a class="btn" href="{esc(managed_url)}">Import configuration (auto-update, recommended)</a>
<p class="muted">There is no separate manual-import artifact: the configuration itself contains a <code>#!MANAGED-CONFIG</code> header; if you need a headerless version, delete the first line before importing.</p>

<h2>Import</h2>
<ol>
<li>Surge → Configuration → Import configuration → From URL, paste the <code>surge.conf</code> URL above.</li>
<li>After the first install it checks for updates about every 6 hours (<code>strict=true</code>, keeps the old configuration on failure).</li>
<li>To update immediately: configuration page → this configuration → Update, or restart the app.</li>
<li>After rule sets change, Surge re-downloads them on their update interval; update the configuration or restart the app if needed.</li>
</ol>

<h2>Rule sets ({len(MANIFEST)}, all built by CI)</h2>
<table>
<thead><tr><th>Type</th><th>File</th><th>Source</th><th>Size</th><th>SHA256 (first 12)</th></tr></thead>
<tbody>
{''.join(rows)}
</tbody>
</table>
<p class="muted">Licenses and third-party sources: <a href="{esc(notice_url)}">NOTICE.md</a>. 
<a href="{esc(managed_url)}">surge.conf</a> · <a href="{esc(sums_url)}">SHA256SUMS</a></p>

<div class="note">No subscription or manual nodes right now: all traffic goes to DIRECT. To use a proxy, change
<code>[Proxy]</code> and the group members in <code>profile.template.conf</code>, then push main; CI rebuilds.</div>

<p class="muted" style="margin-top:32px">
Managed: <span class="mono">{esc(managed_url)}</span><br>
Generated by CI build · template: <code>profile.template.conf</code>
</p>
</body></html>
"""
    (DIST / "index.html").write_text(page, encoding="utf-8")

    sums = "".join(
        f"{hashlib.sha256((DIST / n).read_bytes()).hexdigest()}  {n}\n"
        for n in ["surge.conf"] + [name for _, name, _ in MANIFEST] + ["index.html"]
    )
    (DIST / "SHA256SUMS").write_text(sums, encoding="utf-8")
    # Also publish the license/source notice to Pages
    notice = ROOT / "NOTICE.md"
    if notice.exists():
        (DIST / "NOTICE.md").write_text(notice.read_text(encoding="utf-8"), encoding="utf-8")

    refs = set(re.findall(r"RULE-SET,(https?://[^,\s]+)", profile))
    for url in sorted(refs):
        if url.rstrip("/").split("/")[-1] not in built:
            sys.exit(f"profile references a rule set that was not generated: {url}")
    print(f"built: dist/surge.conf ({len(profile)} bytes), {len(built)} rule files")


if __name__ == "__main__":
    main()
