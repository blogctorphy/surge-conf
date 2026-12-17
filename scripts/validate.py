#!/usr/bin/env python3
"""Static validation of a Surge configuration: sections, rule references, group members, rule set names. Does not require Surge."""
import re, sys, pathlib

BUILTIN = {"DIRECT", "REJECT", "REJECT-DROP", "REJECT-NO-DROP", "REJECT-TINYGIF"}
KEY_VALUE_SECTIONS = {"General", "MITM", "Keystore", "Script", "Panel", "Ponte", "Testing",
                      "DHCP", "Snell Server", "MTProto", "SSID Setting"}
ERRORS, WARNS = [], []

def check(path):
    text = pathlib.Path(path).read_text(encoding="utf-8")
    lines = text.splitlines()
    if not text.strip():
        ERRORS.append(f"{path}: file is empty"); return
    if not lines[0].startswith("#!"):
        WARNS.append(f"{path}: first line is not a #! comment (managed profiles need #!MANAGED-CONFIG)")

    cur = None
    groups, rulesets, final_line = {}, {}, None
    # pass 1: collect group names (forward references allowed)
    for i, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        m = re.match(r"^\[(.*)\]$", line)
        if m:
            cur = m.group(1); continue
        if cur == "Proxy Group" and "=" in line:
            groups[line.split("=", 1)[0].strip()] = True
    cur = None
    for i, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        m = re.match(r"^\[(.*)\]$", line)
        if m:
            cur = m.group(1)
            continue
        if cur is None:
            ERRORS.append(f"{path}:{i}: line outside any section: {line[:60]}"); continue
        if cur == "Proxy Group":
            if "=" not in line:
                ERRORS.append(f"{path}:{i}: group line is missing '=': {line[:60]}"); continue
            name, rhs = [x.strip() for x in line.split("=", 1)]
            # Split on commas, but ignore commas inside quotes/parentheses (regex filters may contain commas)
            parts, buf, q, depth = [], [], None, 0
            for ch in rhs:
                if q:
                    buf.append(ch)
                    if ch == q:
                        q = None
                elif ch in ('"', "'"):
                    q = ch; buf.append(ch)
                elif ch == "(":
                    depth += 1; buf.append(ch)
                elif ch == ")":
                    depth -= 1; buf.append(ch)
                elif ch == "," and depth == 0:
                    parts.append("".join(buf).strip()); buf = []
                else:
                    buf.append(ch)
            if buf:
                parts.append("".join(buf).strip())
            if parts and parts[0] in ("select", "url-test", "fallback", "load-balance",
                                     "smart", "subnet", "ssid"):
                parts = parts[1:]
            params, plain = [], []
            for x in parts:
                if "=" in x and not x.startswith("REJECT"):
                    params.append(x)
                else:
                    plain.append(x)
            groups[name] = plain
            for x in plain:
                if x not in groups and x not in BUILTIN:
                    ERRORS.append(f"{path}:{i}: group {name} references a missing policy {x!r}")
            for x in params:
                if x.startswith("include-other-group="):
                    for g in [y.strip() for y in x.split("=", 1)[1].strip('"').split(",")]:
                        if g not in groups:
                            ERRORS.append(f"{path}:{i}: include-other-group references a missing group {g!r}")
                if x.startswith("policy-regex-filter="):
                    try:
                        re.compile(x.split("=", 1)[1].strip('"'))
                    except re.error as e:
                        ERRORS.append(f"{path}:{i}: invalid policy-regex-filter regex: {e}")

        elif cur == "Rule":
            f = [x.strip() for x in line.split(",")]
            if f[0] == "FINAL":
                final_line = i
                continue
            if final_line:
                ERRORS.append(f"{path}:{i}: rules after FINAL (line {final_line})")
            if len(f) < 3:
                ERRORS.append(f"{path}:{i}: rule has too few fields: {line[:60]}"); continue
            if f[2] not in groups and f[2] not in BUILTIN:
                ERRORS.append(f"{path}:{i}: rule references a missing policy {f[2]!r}")
            if f[0] in ("RULE-SET", "DOMAIN-SET") and not f[1].startswith(("http://", "https://")):
                name = f[1]
                if f[0] == "RULE-SET":
                    if name not in rulesets and name not in ("SYSTEM", "LAN"):
                        ERRORS.append(f"{path}:{i}: RULE-SET is not a URL / inline set / builtin: {name!r}")
                else:
                    if name not in rulesets:
                        ERRORS.append(f"{path}:{i}: DOMAIN-SET is not a URL / inline set: {name!r}")
            if "pre-matching" in line and not re.search(r",REJECT(-NO-DROP|-DROP|-TINYGIF)?(,|$)", line):
                WARNS.append(f"{path}:{i}: pre-matching should be paired with a REJECT policy")
        elif cur.startswith("Ruleset "):
            rulesets[cur[len("Ruleset "):]] = True

    if final_line is None:
        ERRORS.append(f"{path}: missing FINAL rule")

if __name__ == "__main__":
    ok = True
    for p in sys.argv[1:]:
        check(p)
    for w in WARNS:
        print("WARN ", w)
    for e in ERRORS:
        print("ERROR", e); ok = False
    print("OK" if ok else "FAILED")
    sys.exit(0 if ok else 1)
