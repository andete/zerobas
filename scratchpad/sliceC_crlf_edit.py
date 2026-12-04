#!/usr/bin/env python3
"""Slice C: the CF-3300's FORMAT dialogue ends the drive echo with CR LF, so a blank line stands between
"Drive name? (A,B) A" and the menu (choice_txt starts with CR LF itself); ours had none
(scratchpad/AE_sliceC_fmtrow.out). choice_txt stays CHOICE's measured 82 bytes: a CR LF goes IN FRONT of it and the
dialogue prints from choice_txt - 2 (2 B). Anchored; refuses on a missing / non-unique anchor."""
import sys

P = "disk/kernel.asm"
s = open(P).read()
EDITS = [
    ("; with the $00. D-DSKFMT, 2026-11-10.\nchoice_txt:\n",
     "; with the $00. D-DSKFMT, 2026-11-10. The CR LF in front is fmt_dlg's, after the drive echo (choice_txt - 2):\n"
     "; the CF-3300 leaves a blank line there (D-FOREIGNBASIC slice C, scratchpad/AE_sliceC_fmtrow.out).\n"
     "                db      13, 10\nchoice_txt:\n"),
    ("                call    fmt_echo            ; the drive: one drive here, any key is A\n"
     "                ld      hl,choice_txt\n",
     "                call    fmt_echo            ; the drive: one drive here, any key is A\n"
     "                ld      hl,choice_txt - 2   ; CR LF, then the menu (whose own CR LF makes the blank line)\n"),
]
for old, new in EDITS:
    n = s.count(old)
    if n != 1:
        sys.exit(f"REFUSING: anchor found {n}x: {old[:70]!r}")
    s = s.replace(old, new)
open(P, "w").write(s)
print(f"{P}: {len(EDITS)} edits")
