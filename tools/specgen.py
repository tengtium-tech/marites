"""Build generated/ and run the lint checks of DOC-CONV §10.

Run from anywhere:  python tools/specgen.py [--no-write] [--selftest]
  --no-write  run the checks only; do not rewrite README.md or generated/
  --selftest  run the parser self-checks and exit
Exit code 1 when any check reports an error. Warnings never fail the run.

Outputs (DOC-CONV §10): README.md, generated/traceability.md, generated/id-registry.json.
Python 3.10+, PyYAML. The enum blocks (check 7) are still filled by tools/specgen_enums.py.
"""
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {"_working", "generated", "tools", "conformance"}
DOC_ORDER = sorted(p.name for p in ROOT.glob("[0-9][0-9]-*.md"))

# ID prefixes this tool knows (DOC-CONV §4). Old-set prefixes are handled by check 10.
ID_RE = re.compile(
    r"(?<![\w-])("
    r"(?:N?FR-[A-Z0-9]+-\d{3}(?:\.AC\d+)?)"
    r"|(?:PRM-[A-Z0-9-]+[A-Z0-9])"
    r"|(?:TC-[A-Z0-9]+-\d{3})"
    r"|(?:ERR-[A-Z0-9]+-\d{3})"
    r"|(?:SM-[A-Z-]+[A-Z](?:\.T\d{2})?)"
    r"|(?:PCAP-[A-Z]{3}-[A-Za-z-]+[A-Za-z])"
    r"|(?:PERM-[A-Z]{3}-\d{3})"
    r"|(?:(?:SEC|THR|INV|CONV|UXT|DR|OQ)-\d{3})"
    r"|(?:ENT-[A-Za-z]+)"
    r"|(?:SCR-[A-Z-]+[A-Z])"
    r"|(?:N?G-\d+)"
    r")(?![\w-])"
)
OLD_ID_RE = re.compile(r"(?<![\w-])(ADR-\d{3}|DEC-\d{3}|FR-0\d\d|TC-0\d\d|DOC-[A-Z]+-\d{3})(?![\w-])")
KEYWORD_RE = re.compile(r"\b(MUST NOT|MUST|SHOULD NOT|SHOULD|MAY)\b")
LOWER_KEYWORD_RE = re.compile(r"\b(must|should|shall|required)\b")
EVIDENCE_RE = re.compile(r"\b(measured|tested|proven|confirmed|observed)\b", re.I)
# Uses of the evidence words that are not claims about behaviour (CONV-014):
# domain terms, a human confirming, time "measured from", and statements of what is still to be measured.
EVIDENCE_OK = re.compile(
    r"observed (queue state|event|body hash|state|by|count)|is confirmed|was confirmed|be confirmed|"
    r"confirmed (request|replay|discard|purge|publish|operation|run)|human confirmed|confirmed by the human|"
    r"measured from|until measured|must be measured|to be measured|be measured|tested by the conformance|"
    r"tested build|source: observed|\*\*observed\*\*|\| observed \||observed (message|event)|not observed|"
    r"confirmed send|cannot be confirmed|not confirmed|never confirmed|its dry run observed|Marites observed",
    re.I,
)
COUNT_RE = re.compile(
    r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+) "
    r"(requirements|operations|screens|tables|entities|decisions|roles|states|threats|test cases|cases|tasks|goals|"
    r"parameters|errors|error codes|capabilities|machines|transitions)\b",
    re.I,
)
RANGE_RE = re.compile(r"(?<![\w-])([A-Z]{1,5}(?:-[A-Z0-9]+)*-\d+)\s*(?:to|–|-|…|\.\.)\s*([A-Z]{1,5}(?:-[A-Z0-9]+)*-\d+)(?![\w-])")
MECHANISM_DOCS = {"05-providers.md", "09-architecture.md", "10-verification.md"}


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def err(self, check, where, msg):
        self.errors.append(f"[{check}] {where}: {msg}")

    def warn(self, check, where, msg):
        self.warnings.append(f"[{check}] {where}: {msg}")


def spec_files():
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if p.is_file() and p.suffix in (".md", ".yaml", ".json") and not (set(rel.parts) & SKIP_DIRS) \
                and rel.as_posix() != "README.md":
            yield rel.as_posix(), p.read_text(encoding="utf-8")


def strip_code(line):
    return re.sub(r"`[^`]*`", "", line)


def table_cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


# ---------------------------------------------------------------- definitions

def collect_definitions(files):
    """Return {id: [(file, line)]}. Decision records quote text they add elsewhere, so they define only DR IDs."""
    defs = defaultdict(list)

    def add(i, f, n):
        defs[i].append((f, n))

    for f, text in files.items():
        if f.startswith("decisions/"):
            m = re.match(r"decisions/(DR-\d{3})-", f)
            if m:
                add(m.group(1), f, 1)
            if m and m.group(1) == "DR-022":  # retired OQ IDs resolve to DR-022's table and its moved entries
                for oq in sorted(set(re.findall(r"OQ-\d{3}", text))):
                    add(oq, f, 1)
            continue
        fm = re.match(r"---\nid: (\S+)", text)
        if fm and f.endswith(".md"):
            add(fm.group(1), f, 2)
        for n, line in enumerate(text.splitlines(), 1):
            if f == "03-requirements.md":
                if m := re.match(r"### (N?FR-[A-Z0-9]+-\d{3}) — ", line):
                    add(m.group(1), f, n)
                if m := re.match(r"- \*\*(N?FR-[A-Z0-9]+-\d{3}\.AC\d+)\*\*", line):
                    add(m.group(1), f, n)
            if line.startswith("| ") and f.endswith(".md"):
                first = table_cells(line)[0]
                owners = {
                    "03-requirements.md": r"PRM-", "02-product.md": r"N?G-\d", "04-domain-and-data.md": r"ENT-",
                    "06-security.md": r"THR-", "08-experience.md": r"(SCR-|UXT-)", "10-verification.md": r"TC-",
                }
                cells = table_cells(line)
                if f in owners and re.fullmatch(owners[f] + r"[A-Za-z0-9-]*", first) \
                        and (f != "04-domain-and-data.md" or cells[1].startswith("`")):
                    add(first, f, n)
            for m in re.finditer(r"\*\*((?:SEC|INV|CONV)-\d{3})\b(?:\*\* —| — )", line):
                add(m.group(1), f, n)
            if f == "model/providers.yaml" and (m := re.match(r"\s*- \{?id: ([^,\s}]+)", line)):
                add(m.group(1), f, n)
            if f == "contract/errors.yaml" and (m := re.match(r"\s+(ERR-[A-Z0-9]+-\d{3}):", line)):
                add(m.group(1), f, n)
            if f == "model/state-machines.yaml" and (m := re.match(r"\s+(SM-[A-Z-]+):\s*$", line)):
                add(m.group(1), f, n)
            if f == "model/state-machines.yaml" and (m := re.match(r"\s*- \{?id: (SM-[^,\s}]+)", line)):
                add(m.group(1), f, n)
            if f == "contract/openapi.yaml" and (m := re.match(r"\s+operationId: (\w+)", line)):
                add(m.group(1), f, n)
    return defs


# ---------------------------------------------------------------- checks

def check_ids(files, defs, rep):
    """1: defined once; every reference resolves."""
    for i, where in defs.items():
        if len(where) > 1:
            rep.err(1, i, "defined more than once: " + ", ".join(f"{f}:{n}" for f, n in where))
    for f, text in files.items():
        for n, line in enumerate(text.splitlines(), 1):
            for m in ID_RE.finditer(line):
                i = m.group(1)
                if i in defs or i.startswith(("G-", "NG-")) and line.lstrip().startswith("#"):
                    continue
                rep.err(1, f"{f}:{n}", f"unresolved reference {i}")


def requirements(files):
    """{FR id: {'line': n, 'acs': [...], 'goals': [...], 'body': str}} from DOC-REQ."""
    reqs, cur = {}, None
    for n, line in enumerate(files["03-requirements.md"].splitlines(), 1):
        if m := re.match(r"### (N?FR-[A-Z0-9]+-\d{3}) — ", line):
            cur = reqs[m.group(1)] = {"line": n, "acs": [], "goals": [], "status": ""}
        elif line.startswith("## "):
            cur = None
        elif cur is not None:
            if line.startswith("Status:"):
                cur["status"] = line
                g = re.search(r"Goals: ([^·]+)", line)
                cur["goals"] = re.findall(r"G-\d+", g.group(1)) if g else []
            if m := re.match(r"- \*\*(N?FR-[A-Z0-9]+-\d{3}\.AC\d+)\*\*", line):
                cur["acs"].append(m.group(1))
    return reqs


def case_coverage(files):
    """{TC id: {'row': str, 'covers': set of AC/ID strings, 'levels': str}}."""
    cases = {}
    for line in files["10-verification.md"].splitlines():
        if not line.startswith("| TC-"):
            continue
        cells = table_cells(line)
        covers = set()
        for req, acs in re.findall(r"(N?FR-[A-Z0-9]+-\d{3}): (AC\d+(?:, AC\d+)*)", line):
            covers.update(f"{req}.{a}" for a in acs.split(", "))
        covers.update(re.findall(r"N?FR-[A-Z0-9]+-\d{3}\.AC\d+", line))
        covers.update(re.findall(r"(?:SEC|UXT)-\d{3}", line))
        covers.update(re.findall(r"(?<![\w-])(?:N?FR-[A-Z0-9]+-\d{3})(?![\w.-])", line))
        cases[cells[0]] = {"row": line, "covers": covers, "levels": cells[2] if len(cells) > 2 else ""}
    return cases


def check_coverage(reqs, cases, rep):
    """2: every requirement has a criterion; every criterion is covered by a case."""
    covered = set().union(*(c["covers"] for c in cases.values())) if cases else set()
    for r, info in reqs.items():
        if not info["acs"]:
            rep.err(2, f"03-requirements.md:{info['line']}", f"{r} has no acceptance criterion")
        for ac in info["acs"]:
            if ac not in covered:
                rep.err(2, f"03-requirements.md:{info['line']}", f"{ac} is covered by no test case")


def check_keywords(files, rep):
    """3: keywords upper case, only in requirement statements, ID'd rules, DOC-VERIFY criteria (CONV-015..018)."""
    for f, text in files.items():
        if not f.endswith(".md"):
            continue
        in_code = False
        for n, line in enumerate(text.splitlines(), 1):
            if line.startswith("```"):
                in_code = not in_code
            if in_code:
                continue
            plain = strip_code(line)
            if f == "03-requirements.md" and LOWER_KEYWORD_RE.search(plain):
                rep.err(3, f"{f}:{n}", f"lower-case '{LOWER_KEYWORD_RE.search(plain).group(1)}' in DOC-REQ (CONV-018)")
            if not KEYWORD_RE.search(plain):
                continue
            allowed = (
                f in ("03-requirements.md", "10-verification.md")
                or (f.startswith("decisions/") and line.lstrip().startswith(">"))
                or re.match(r"\*\*(SEC|INV|CONV)-\d{3}", line)
                or "**CONV-" in line
            )
            if not allowed:
                rep.err(3, f"{f}:{n}", f"normative keyword '{KEYWORD_RE.search(plain).group(1)}' outside a requirement or ID'd rule")


def check_verified(files, rep):
    """4: Verified items name a test case with a recorded passing run. No runs are recorded yet, so any Verified item fails."""
    for f, text in files.items():
        for n, line in enumerate(text.splitlines(), 1):
            if re.search(r"(Status: Verified|\| Verified \||status: Verified)", line):
                if "Verified-by:" not in line:
                    rep.err(4, f"{f}:{n}", "Verified without Verified-by")
                else:
                    rep.err(4, f"{f}:{n}", "Verified-by names a case, but no recorded run exists yet (DOC-VERIFY §9)")


def glossary_bans(files):
    bans, mechanism = {}, set()
    section = ""
    for line in files["01-glossary.md"].splitlines():
        if line.startswith("## "):
            section = line
        cells = table_cells(line) if line.startswith("| **") else []
        if len(cells) >= 3:
            term = cells[0].strip("*")
            if "Mechanism" in section:
                mechanism.add(term)
            for s in cells[2].split(","):
                if "*(" in s:
                    continue  # a qualified ban depends on meaning; left to review
                s = s.strip(" *`")
                if s and s not in ("—", "-", "none"):
                    bans[s] = term
    return bans, mechanism


def check_terms(files, rep):
    """5: banned synonyms do not appear; mechanism terms only where DOC-GLOSSARY §10 allows."""
    bans, mechanism = glossary_bans(files)
    ban_res = [(re.compile(r"(?<![\w-])" + re.escape(b) + r"(?![\w-])", re.I), b, t) for b, t in bans.items()]
    mech_res = [(re.compile(r"(?<![\w-])" + re.escape(t) + r"s?(?![\w-])", re.I), t) for t in mechanism]
    for f, text in files.items():
        if not f.endswith(".md") or f == "01-glossary.md":
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if "Supersedes" in line or line.startswith("| 0."):
                continue
            plain = strip_code(line)
            for rx, b, t in ban_res:
                if rx.search(plain):
                    rep.err(5, f"{f}:{n}", f"banned synonym '{b}' (use '{t}')")
            if f not in MECHANISM_DOCS and not f.startswith("decisions/") and not f.startswith("model/providers"):
                for rx, t in mech_res:
                    if rx.search(plain):
                        rep.err(5, f"{f}:{n}", f"mechanism term '{t}' outside DOC-PROVIDERS, DOC-ARCH, DOC-VERIFY and decision records")


def check_counts(files, rep):
    """6: no hand-written counts or ranges of IDs in prose."""
    for f, text in files.items():
        if not f.endswith(".md") or f.startswith("decisions/"):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            plain = strip_code(line)
            if line.startswith("| 0.") or "**CONV-" in line:
                continue
            for m in RANGE_RE.finditer(plain):
                if m.group(1).rsplit("-", 1)[0] == m.group(2).rsplit("-", 1)[0]:
                    rep.err(6, f"{f}:{n}", f"range of IDs '{m.group(0)}'")
            if not line.startswith("#") and (m := COUNT_RE.search(plain)) and plain[max(0, m.start() - 1)] != "§":
                rep.warn(6, f"{f}:{n}", f"hand-written count? '{m.group(0)}'")


def check_generated(rep):
    """7: generated fragments match their sources."""
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "specgen_enums.py"), "--check"], capture_output=True, text=True)
    if r.returncode:
        rep.err(7, "contract/openapi.yaml", "enum blocks are stale; run tools/specgen_enums.py\n" + r.stdout + r.stderr)


def check_doc_shape(files, rep):
    """8: each doc starts with Purpose, Depends on, Facts owned here."""
    want = ["## Purpose", "## Depends on", "## Facts owned here"]
    for f, text in files.items():
        if f.startswith("decisions/") or not f.endswith(".md"):
            continue
        heads = [l.strip() for l in text.splitlines() if l.startswith("## ")][:3]
        if heads != want:
            rep.err(8, f, f"first sections are {heads}, expected {want}")


def check_old_ids(files, rep):
    """10: old-set IDs only in 'Supersedes (old set)' sections."""
    for f, text in files.items():
        in_supersedes = False
        for n, line in enumerate(text.splitlines(), 1):
            if line.startswith("## "):
                in_supersedes = line.startswith("## Supersedes")
            if not in_supersedes and (m := OLD_ID_RE.search(line)):
                rep.err(10, f"{f}:{n}", f"old-set ID {m.group(1)}")


def check_evidence(files, rep):
    """11: evidence words only in Verified items (CONV-014). Conventions and decision titles are exempt."""
    for f, text in files.items():
        if f == "00-conventions.md":
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if "Verified" in line or line.startswith("title:"):
                continue
            plain = EVIDENCE_OK.sub("", strip_code(line))
            if m := EVIDENCE_RE.search(plain):
                rep.warn(11, f"{f}:{n}", f"evidence word '{m.group(1)}'")


def check_goals(files, reqs, rep):
    """12: every requirement names a goal; every goal is served."""
    goals = {table_cells(l)[0] for l in files["02-product.md"].splitlines() if re.match(r"\| G-\d+ \|", l)}
    served = set()
    for r, info in reqs.items():
        if not info["goals"]:
            rep.err(12, f"03-requirements.md:{info['line']}", f"{r} names no goal")
        for g in info["goals"]:
            if g not in goals:
                rep.err(12, f"03-requirements.md:{info['line']}", f"{r} names unknown goal {g}")
            served.add(g)
    for g in sorted(goals - served):
        rep.err(12, "02-product.md", f"goal {g} is served by no requirement")


def check_ux_tasks(files, cases, rep):
    """13: every UX task names a screen and a requirement, and a frontend-e2e case covers it."""
    for n, line in enumerate(files["08-experience.md"].splitlines(), 1):
        if not line.startswith("| UXT-"):
            continue
        c = table_cells(line)
        uxt = c[0]
        if not re.search(r"SCR-", c[2] if len(c) > 2 else ""):
            rep.err(13, f"08-experience.md:{n}", f"{uxt} names no screen")
        if not re.search(r"N?FR-", c[3] if len(c) > 3 else ""):
            rep.err(13, f"08-experience.md:{n}", f"{uxt} names no requirement")
        if not any(uxt in cs["covers"] for cs in cases.values()):
            rep.err(13, f"08-experience.md:{n}", f"{uxt} is covered by no frontend end-to-end case")


def check_operation_map(files, rep):
    """SEC-005: every operationId appears exactly once in model/roles.yaml operations or signInOperations."""
    spec = yaml.safe_load(files["contract/openapi.yaml"])
    ops = [op["operationId"] for item in spec["paths"].values() for op in item.values()
           if isinstance(op, dict) and "operationId" in op]
    roles = yaml.safe_load(files["model/roles.yaml"])
    mapped = list(roles["operations"]) + list(roles["signInOperations"])
    for o in sorted(set(ops) - set(mapped)):
        rep.err("SEC-005", "model/roles.yaml", f"operation {o} has no capability")
    for o in sorted(set(mapped) - set(ops)):
        rep.err("SEC-005", "model/roles.yaml", f"{o} is not an operation in contract/openapi.yaml")
    for o in sorted({o for o in mapped if mapped.count(o) > 1}):
        rep.err("SEC-005", "model/roles.yaml", f"{o} is mapped more than once")


def check_versions(files, rep):
    """DOC-CONV §9: one version covers the whole spec, equal to the contract's info.version."""
    spec = yaml.safe_load(files["contract/openapi.yaml"])["info"]["version"]
    for f, text in files.items():
        if f.endswith(".md") and not f.startswith("decisions/"):
            m = re.search(r"^version: (\S+)", text, re.M)
            if m and m.group(1) != spec:
                rep.err("9v", f, f"version {m.group(1)} differs from the spec version {spec}")


# ---------------------------------------------------------------- outputs

def write_outputs(files, defs, reqs, cases):
    # README: reading order and doc map.
    out = ["# Marites specification", "", "Generated by `tools/specgen.py`. Do not edit.", "",
           "## Reading order", "", "| Doc | ID | Purpose |", "|---|---|---|"]
    facts = []
    for f in DOC_ORDER:
        text = files[f]
        doc_id = re.search(r"^id: (\S+)", text, re.M).group(1)
        title = re.search(r"^title: (.+)$", text, re.M).group(1)
        purpose = re.search(r"## Purpose\n\n(.+?)\n\n", text, re.S)
        first = re.split(r"(?<=\.) ", purpose.group(1).replace("\n", " "))[0] if purpose else ""
        out.append(f"| [{title}]({f}) | {doc_id} | {first} |")
        owned = re.search(r"## Facts owned here\n\n(.+?)\n\n", text, re.S)
        if owned:
            facts += [f"### {doc_id}", "", owned.group(1), ""]
    out += ["", "Also: [developer guide](DEVELOPER.md), [design baseline](design/README.md), [decision records](decisions/), [variants](variants/).",
            "", "## Doc map: facts owned here", ""] + facts
    (ROOT / "README.md").write_text("\n".join(out), encoding="utf-8", newline="\n")

    # Traceability: requirement -> design (where else it is cited) -> test cases.
    gen = ROOT / "generated"
    gen.mkdir(exist_ok=True)
    cited = defaultdict(set)
    for f, text in files.items():
        if f in ("03-requirements.md", "10-verification.md"):
            continue
        for r in set(re.findall(r"(?<![\w-])N?FR-[A-Z0-9]+-\d{3}", text)):
            cited[r].add(f)
    rows = ["# Traceability", "", "Generated by `tools/specgen.py`. Do not edit.", "",
            "| Requirement | Goals | Design (cited in) | Test cases |", "|---|---|---|---|"]
    for r, info in reqs.items():
        tcs = sorted(t for t, c in cases.items() if r in c["covers"] or any(a in c["covers"] for a in info["acs"]))
        rows.append(f"| {r} | {', '.join(info['goals'])} | {', '.join(sorted(cited[r])) or '—'} | {', '.join(tcs) or '—'} |")
    (gen / "traceability.md").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")

    registry = {i: {"file": w[0][0], "line": w[0][1]} for i, w in sorted(defs.items())}
    (gen / "id-registry.json").write_text(json.dumps(registry, indent=1) + "\n", encoding="utf-8", newline="\n")



# ---------------------------------------------------------------- milestones (DR-019)

def build_milestones(files, reqs, cases, rep, write):
    """Check 14: every requirement, control, UX task and case is in exactly one milestone; write the issue files."""
    plan = yaml.safe_load(files["delivery/milestones.yaml"])["milestones"]
    titles = {m.group(1): m.group(2) for m in re.finditer(r"^### (N?FR-[A-Z0-9]+-\d{3}) — (.+)$", files["03-requirements.md"], re.M)}
    stage = {r: re.search(r"Stage: (S\d)", i["status"]).group(1) for r, i in reqs.items()}
    secs = {m.group(1): m.group(2) for m in re.finditer(r"^\*\*(SEC-\d{3}) — (.+?)\.\*\*", files["06-security.md"], re.M)}
    uxts = {}
    for line in files["08-experience.md"].splitlines():
        if line.startswith("| UXT-"):
            c = table_cells(line)
            uxts[c[0]] = {"task": c[1], "screens": re.findall(r"SCR-[A-Z-]+[A-Z]", c[2]), "reqs": re.findall(r"N?FR-[A-Z0-9]+-\d{3}", c[3])}
    owner = defaultdict(list)  # item -> milestone ids
    explicit = {r for m in plan for r in m.get("requirements", [])}
    for m in plan:
        for r in m.get("requirements", []):
            owner[r].append(m["id"])
        for r in reqs:
            if r not in explicit and stage[r] == m["stage"] and r.split("-")[1] in m.get("areas", []):
                owner[r].append(m["id"])
        for s in m.get("security", []):
            owner[s].append(m["id"])
    for u, info in uxts.items():
        first = next((owner[r][0] for r in info["reqs"] if owner.get(r)), None)
        if first:
            owner[u].append(first)
    explicit_cases = {c for m in plan for c in m.get("cases", [])}
    for m in plan:
        for c in m.get("cases", []):
            owner[c].append(m["id"])
    for c, info in cases.items():
        if c in explicit_cases:
            continue
        ids = re.findall(r"N?FR-[A-Z0-9]+-\d{3}|SEC-\d{3}|UXT-\d{3}", " ".join(table_cells(info["row"])[2:]))
        first = next((owner[i][0] for i in ids if owner.get(i)), None)
        if first:
            owner[c].append(first)
    for item in list(reqs) + list(secs) + list(uxts) + list(cases):
        if len(owner.get(item, [])) != 1:
            rep.err(14, "delivery/milestones.yaml", f"{item} is in {len(owner.get(item, []))} milestones: {owner.get(item, [])}")
    if not write:
        return
    spec_version = yaml.safe_load(files["contract/openapi.yaml"])["info"]["version"]
    out = ROOT / "generated" / "milestones"
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.md"):
        f.unlink()
    index = ["# Milestones", "", "Generated by `tools/specgen.py` from `delivery/milestones.yaml`. Do not edit.", "",
             "| Milestone | Stage | Requirements | Cases |", "|---|---|---|---|"]
    seen_screens = set()
    for m in plan:
        mine = lambda pool: [i for i in pool if owner.get(i) == [m["id"]]]
        r_ids, s_ids, u_ids, c_ids = mine(reqs), mine(secs), mine(uxts), mine(cases)
        screens = []
        for u in u_ids:
            screens += [s for s in uxts[u]["screens"] if s not in seen_screens and s not in screens]
        seen_screens.update(screens)
        slug = re.sub(r"[^a-z0-9]+", "-", m["title"].lower()).strip("-")
        name = f"{m['id']}-{slug}.md"
        body = [f"# {m['id']} — {m['title']}", "",
                f"Stage {m['stage']} · spec {spec_version} · generated by `tools/specgen.py` from `delivery/milestones.yaml`. Do not edit.", "",
                "Read `DEVELOPER.md` first. Every ID below is defined in the spec; read its owner doc before building it.", "",
                "## Goal", "", m["goal"].strip(), ""]
        if r_ids:
            body += ["## Requirements", ""] + [f"- [ ] {r} — {titles[r]}" for r in r_ids] + [""]
        if s_ids:
            body += ["## Security controls (DOC-SECURITY §2)", ""] + [f"- [ ] {s} — {secs[s]}" for s in s_ids] + [""]
        if u_ids:
            body += ["## UX tasks (DOC-UX §7)", ""] + [f"- [ ] {u} — {uxts[u]['task']}" for u in u_ids] + [""]
        if screens:
            body += ["## Screens first built here (DOC-UX §2, §3)", ""] + [f"- [ ] {s}" for s in screens] + [""]
        if c_ids:
            body += ["## Test cases (DOC-VERIFY)", ""] + [f"- [ ] {c} — {table_cells(cases[c]['row'])[1]} ({cases[c]['levels']})" for c in c_ids] + [""]
        if m.get("rerun"):
            rr = m["rerun"]
            again = [c for c, i in cases.items() if any(l in i["levels"] for l in rr["levels"]) and not c.endswith(("901", "902", "903"))]
            body += [f"## Run again against `{rr['provider']}` (DOC-VERIFY §4)", ""] + [f"- [ ] {c} — {table_cells(cases[c]['row'])[1]}" for c in again] + [""]
        body += ["## Done when", "",
                 "- One recorded run (DOC-VERIFY §9) shows `pass` for every case above, and for every case of every earlier milestone.",
                 "- `python tools/specgen.py` in the spec still reports 0 errors, and the variant pins the spec version above.",
                 "- Nothing in the repository breaks the hygiene rules in `DEVELOPER.md`.", ""]
        (out / name).write_text("\n".join(body), encoding="utf-8", newline="\n")
        index.append(f"| [{m['id']} — {m['title']}]({name}) | {m['stage']} | {len(r_ids)} | {len(c_ids)} |")
    (out / "README.md").write_text("\n".join(index) + "\n", encoding="utf-8", newline="\n")

# ---------------------------------------------------------------- main

def selftest():
    row = "| TC-X-001 | t | backend-http | FR-OPR-011: AC1, AC3; NFR-A11Y-002.AC1; UXT-004 | core |"
    files = {"10-verification.md": row}
    c = case_coverage(files)["TC-X-001"]["covers"]
    assert {"FR-OPR-011.AC1", "FR-OPR-011.AC3", "NFR-A11Y-002.AC1", "UXT-004"} <= c, c
    assert "FR-OPR-011.AC2" not in c
    assert RANGE_RE.search("G-1 to G-4") and not RANGE_RE.search("FR-OPR-001 and TC-OPR-002")
    assert ID_RE.fullmatch("SM-OPERATION.T03") and ID_RE.fullmatch("PCAP-RMQ-peek") and not ID_RE.fullmatch("FR-012")
    print("selftest ok")


def main(argv):
    if "--selftest" in argv:
        selftest()
        return 0
    files = dict(spec_files())
    rep = Report()
    defs = collect_definitions(files)
    reqs = requirements(files)
    cases = case_coverage(files)
    check_ids(files, defs, rep)
    check_coverage(reqs, cases, rep)
    check_keywords(files, rep)
    check_verified(files, rep)
    check_terms(files, rep)
    check_counts(files, rep)
    check_generated(rep)
    check_doc_shape(files, rep)
    check_old_ids(files, rep)
    check_evidence(files, rep)
    check_goals(files, reqs, rep)
    check_ux_tasks(files, cases, rep)
    check_operation_map(files, rep)
    check_versions(files, rep)
    build_milestones(files, reqs, cases, rep, "--no-write" not in argv)
    if "--no-write" not in argv:
        write_outputs(files, defs, reqs, cases)
    for e in rep.errors:
        print("ERROR", e)
    for w in rep.warnings:
        print("warn ", w)
    print(f"{len(reqs)} requirements, {len(cases)} test cases, {len(defs)} IDs; "
          f"{len(rep.errors)} errors, {len(rep.warnings)} warnings")
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
