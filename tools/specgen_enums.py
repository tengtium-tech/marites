"""Fill the generated enum blocks of contract/openapi.yaml from their source files (CONV-004).

A generated block in openapi.yaml looks like:

    Role:
      # generated from model/roles.yaml#roles — do not edit
      type: string
      enum: [...]

The comment names a source file and a dotted path inside it. The values are the keys of
the mapping at that path, or the items of the list at that path. This script rewrites the
`enum:` line that follows each such comment and changes nothing else.

Run from the spec root:  python tools/specgen_enums.py [--check]
With --check it changes nothing and exits 1 if any block is out of date.

This is the first part of tools/specgen.py. Python 3.10+, PyYAML.
"""
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OPENAPI = ROOT / "contract" / "openapi.yaml"
MARKER = re.compile(r"^(\s*)# generated from (?P<file>[^#\s]+)#(?P<path>\S+) — do not edit\s*$")


def load(path: Path):
    text = path.read_text(encoding="utf-8")
    return json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)


def resolve(doc, dotted: str):
    node = doc
    # Keys may contain '-' or '$' but not '.', except where a key itself is dotted; none are.
    for part in dotted.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            raise KeyError(f"{dotted}: '{part}' not found")
    if isinstance(node, dict):
        return [str(k) for k in node.keys()]
    if isinstance(node, list):
        return [str(v) for v in node]
    raise TypeError(f"{dotted} is neither a mapping nor a list")


def render(values):
    return "[" + ", ".join(json.dumps(v) for v in values) + "]"


def main(check: bool) -> int:
    lines = OPENAPI.read_text(encoding="utf-8").split("\n")
    stale = []
    cache = {}
    for i, line in enumerate(lines):
        m = MARKER.match(line)
        if not m:
            continue
        src = ROOT / m.group("file")
        if src not in cache:
            cache[src] = load(src)
        values = resolve(cache[src], m.group("path"))
        # find the enum line that belongs to this block
        for j in range(i + 1, min(i + 4, len(lines))):
            if lines[j].strip().startswith("enum:"):
                indent = lines[j][: len(lines[j]) - len(lines[j].lstrip())]
                new = f"{indent}enum: {render(values)}"
                if lines[j] != new:
                    stale.append(f"line {j + 1}: {m.group('file')}#{m.group('path')}")
                    lines[j] = new
                break
        else:
            raise ValueError(f"line {i + 1}: generated marker without an enum line")
    if check:
        for s in stale:
            print("stale:", s)
        return 1 if stale else 0
    OPENAPI.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"updated {len(stale)} enum block(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv[1:]))
