#!/usr/bin/env python3
"""Joost 2026-12-05 (approved "2"): a Makefile change that only edits a ROM PART LIST (DISK_PARTS / SUB_PARTS
membership) is a ROM change, not a harness change -- the carve e4f566bf (one part in, one out) forced a FULL.
tools/pick_gates.py: parts_only_delta() + drop_parts_only_makefile(), wired after drop_citation_only, + two selftest
arms. Anchored; refuses on a missing / non-unique anchor."""
import sys

P = "tools/pick_gates.py"
s = open(P).read()

FUNC_ANCHOR = "def drop_citation_only(changed):\n"
FUNC = '''# 🧩 2026-12-05 (Joost approved): a Makefile diff that only changes WHICH FILES a ROM part list names (DISK_PARTS /
# SUB_PARTS) is a ROM change -- the build reads other sources -- not a change of the gate harness. The carve e4f566bf
# (sub/loadwalk.asm in, basic/tokpay-body.inc out) went FULL on it. Both Makefile versions are compared with every
# `<X>_PARTS :=` assignment (continuations joined) cut out: equal rest -> list-only, and the files whose membership
# changed stand in for "Makefile" in the plan, as ROM files. Any other difference (a rule, a recipe, a variable)
# keeps "Makefile" -- FULL, as before.
PARTS_VAR = re.compile(r"^([A-Z0-9_]+_PARTS)\\s*:?=(.*)$")


def _parts_split(text):
    """-> (the text with every *_PARTS assignment cut out, {var: set of its words})."""
    rest, parts, lines, i = [], {}, text.splitlines(), 0
    while i < len(lines):
        m = PARTS_VAR.match(lines[i])
        if not m:
            rest.append(lines[i])
            i += 1
            continue
        body = m.group(2)
        while body.rstrip().endswith("\\\\") and i + 1 < len(lines):
            i += 1
            body = body.rstrip()[:-1] + " " + lines[i]
        parts[m.group(1)] = set(body.split())
        rest.append(f"<{m.group(1)}>")
        i += 1
    return "\\n".join(rest), parts


def parts_only_delta(old_text, new_text):
    """None when the Makefiles differ outside the part lists; else the set of files added to / dropped from one."""
    old_rest, old_parts = _parts_split(old_text)
    new_rest, new_parts = _parts_split(new_text)
    if old_rest != new_rest or set(old_parts) != set(new_parts):
        return None
    delta = set()
    for v in old_parts:
        delta |= old_parts[v] ^ new_parts[v]
    return delta


def drop_parts_only_makefile(changed):
    """`changed` with "Makefile" replaced by the part files it added / dropped, when that is all it changed."""
    if "Makefile" not in changed:
        return changed
    new = _text("Makefile") if os.path.isfile(os.path.join(ROOT, "Makefile")) else ""
    delta = parts_only_delta(git("show", f"{BASE}:Makefile"), new)
    if delta is None:
        return changed
    return sorted((set(changed) - {"Makefile"}) | delta)


'''

ARM_ANCHOR = '    print("selftest:", "GREEN" if ok else "🔴 RED")\n'
ARMS = '''    _mk = "A := 1\\nDISK_PARTS := a.asm \\\\\\n  b.inc\\nall:\\n\\tpasmo x\\n"
    arm("P18 a Makefile that only changes a part list's MEMBERSHIP is those files, not the harness",
        parts_only_delta(_mk, _mk.replace("  b.inc", "  b.inc c.asm")) == {"c.asm"}
        and parts_only_delta(_mk, _mk.replace("a.asm \\\\\\n  b.inc", "a.asm b.inc")) == set())
    arm("P18 NEGATIVE: a recipe or another variable changed keeps the Makefile (FULL)",
        parts_only_delta(_mk, _mk.replace("pasmo x", "pasmo y")) is None
        and parts_only_delta(_mk, _mk.replace("A := 1", "A := 2")) is None)
'''

MAIN_OLD = "    changed = drop_citation_only(changed_files())\n"
MAIN_NEW = "    changed = drop_parts_only_makefile(drop_citation_only(changed_files()))\n"

for old, new in ((FUNC_ANCHOR, FUNC + FUNC_ANCHOR), (ARM_ANCHOR, ARMS + ARM_ANCHOR), (MAIN_OLD, MAIN_NEW)):
    n = s.count(old)
    if n != 1:
        sys.exit(f"REFUSING: anchor found {n}x: {old[:60]!r}")
    s = s.replace(old, new)
open(P, "w").write(s)
print(f"{P}: 3 edits")
