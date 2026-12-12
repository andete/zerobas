#!/usr/bin/env python3
"""Joost 2026-12-05 (approved, the test-system fix "2"): disk-mount-check flagged EDIT SCRIPTS five times in two days
-- a drive verb inside the asm / doc text they write, never typed at a machine -- and each time cost an ALLOW entry
or a gate cycle. A script that starts no machine cannot type a drive verb: `starts_machine()` (the file, or one
level of what it imports, names an emulator launcher) now gates the hit. The planted offender (S3) gets a launcher,
so the arm still bites; S6 plants an edit script and its control. Anchored; refuses on a missing / non-unique anchor."""
import sys

P = "tools/check_disk_mount.py"
s = open(P).read()

FUNC_ANCHOR = "def typed_strings(src: str):\n"
FUNC = '''# 🧩 2026-12-05 (Joost approved): A SCRIPT THAT STARTS NO MACHINE TYPES NOTHING. Edit scripts carry drive verbs in the
# asm / docs text they write (sliceB_edit.py, chanload_item_edit.py ...); five such false hits in two days, each an
# ALLOW entry. A file counts as a PROBE only if it -- or one level of what it imports, as `mounts` -- names a launcher.
LAUNCHERS = ("omsx_repl", "openmsx", "omsx_preflight", "probe_sides", "run_cases", "-machine")


def starts_machine(src: str) -> bool:
    if any(w in src for w in LAUNCHERS):
        return True
    for mod in imported_modules(src):
        for d in SEARCH_DIRS:
            cand = os.path.join(ROOT, d, mod + ".py")
            if os.path.exists(cand):
                try:
                    if any(w in open(cand, errors="replace").read() for w in LAUNCHERS):
                        return True
                except OSError:
                    pass
    return False


'''

SCAN_OLD = '''        if not trig:
            clean += 1
            continue
        if mounts(src):
'''
SCAN_NEW = '''        if not trig or not starts_machine(src):
            clean += 1
            continue
        if mounts(src):
'''

S3_OLD = """            'CASES = [("r.one", \\'OPEN"TS.DAT"AS #1 LEN=128\\')]\\n')"""
S3_NEW = """            'import omsx_repl\\nCASES = [("r.one", \\'OPEN"TS.DAT"AS #1 LEN=128\\')]\\n')"""

for old, new in ((FUNC_ANCHOR, FUNC + FUNC_ANCHOR), (SCAN_OLD, SCAN_NEW), (S3_OLD, S3_NEW)):
    n = s.count(old)
    if n != 1:
        sys.exit(f"REFUSING: anchor found {n}x: {old[:60]!r}")
    s = s.replace(old, new)
open(P, "w").write(s)
print(f"{P}: 3 edits")
