#!/usr/bin/env python3
"""Slice C bookkeeping: the suite's OPEN loses format; the item records C done; D-BIOSFORMAT closes (git mv to
todo/done after this script); docs/concepts/disk.md says the dialogue is the disk ROM's on any host. Anchored."""
import sys


def edit(path, pairs):
    s = open(path).read()
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"REFUSING {path}: anchor found {n}x: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w").write(s)
    print(f"{path}: {len(pairs)} edits")


edit("probes/disk/foreignbasic_acceptance.py", [
    ('OPEN = {"format", "mki"}   # dski / dsko: slice B, 2026-12-04\n',
     'OPEN = {"mki"}   # dski / dsko: slice B; format: slice C (2026-12-04)\n'),
])

edit("todo/open/D-FOREIGNBASIC.md", [
    ("(today OPEN: format, mki).", "(today OPEN: mki)."),
    ("      Slice C recommendation (NOT YET RULED): under a foreign BASIC our CALL FORMAT answers as under zerobas (the\n"
     "      CF-3300's dialogue), so the suite's format row compares against the CF-3300's text, not the NMS 1200's.\n",
     "         C DONE (2026-12-04): the format row's reference is the CF-3300 (the disk interface ours implements; the menu\n"
     "         is the disk ROM's) -- this was the recommendation, never ruled: SAY SO if it is wrong. It found one real\n"
     "         difference, zerobas-wide: the CF-3300 ends the drive echo with CR LF (a blank line before the menu), fixed\n"
     "         ([`AE_sliceC_fmtrow2.out`](../../scratchpad/AE_sliceC_fmtrow2.out)). A whole FORMAT on the VG-8020 + ours: menu, format, DSKF 354, FILES empty, Ok --\n"
     "         as the CF-3300 but the ruled wording and D-FMTKEYS's typed-ahead key ([`AE_sliceC_fmtfull.out`](../../scratchpad/AE_sliceC_fmtfull.out)). D-BIOSFORMAT\n"
     "         closed: H_FORM on a host that is not zerobas BASIC runs the dialogue, work area $8000 ([`AE_sliceC_biosfmt_nobasic.out`](../../scratchpad/AE_sliceC_biosfmt_nobasic.out)).\n"),
    ("D-SECBUF; D-BIOSFORMAT carries the measured\n        BIOS $0147 note.\n",
     "D-SECBUF; D-BIOSFORMAT (closed by slice C).\n"),
])

edit("todo/open/D-BIOSFORMAT.md", [
    ("- [ ] **BIOS FORMAT ($0147) ON A BASIC-LESS HOST IS REFUSED, NOT PERFORMED", "- [x] **BIOS FORMAT ($0147) ON A BASIC-LESS HOST IS REFUSED, NOT PERFORMED"),
    ("      NEXT (was): on the CF-3300, call $0147 from an MSX-DOS program",
     "      ✅ **CLOSED 2026-12-04 (D-FOREIGNBASIC slice C):** hk_format_gate (disk/kernel.asm, beside fmt_dos) runs the\n"
     "        dialogue on any host that is not zerobas BASIC -- keys through our own CHGET body, the work area from $8000.\n"
     "        FMTB.COM on the BASIC-less C-BIOS: the dialogue, \"Format complete\", back with A = 0, carry clear, SP $D529\n"
     "        balanced; writes $8000-$9Cxx ([AE_sliceC_biosfmt_nobasic.out](../../scratchpad/AE_sliceC_biosfmt_nobasic.out)). Still unmeasured: a ROM / boot program.\n"
     "      NEXT (was): on the CF-3300, call $0147 from an MSX-DOS program"),
])

edit("docs/concepts/disk.md", [
    ("`CALL FORMAT` offers the CF-3300's four layouts: 1 or 2 sides,\n40 or 80 tracks (180, 360, 360 and 720 KB; media `&HFC`, `&HFD`, `&HF8`,\n`&HF9`).\n",
     "`CALL FORMAT` offers the CF-3300's four layouts: 1 or 2 sides,\n40 or 80 tracks (180, 360, 360 and 720 KB; media `&HFC`, `&HFD`, `&HF8`,\n`&HF9`). "
     "The dialogue belongs to the disk ROM, so it is the same under another\nBASIC (the VG-8020's) and through the BIOS's "
     "`FORMAT` entry; with no zerobas\nBASIC around, its work area starts at `&H8000`, as on the CF-3300.\n"),
])
