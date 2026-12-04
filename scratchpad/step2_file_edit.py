#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 2 (2026-12-04): the measuring run's readings into the items -- D-FOREIGNBASIC, D-BIOSFORMAT --
and three new items it found (D-DSKISECT, D-FMTKEYS, D-SECBUF), their stubs after D-GOSUBT5's in TODO.md.
Anchored; refuses on a missing or non-unique anchor, and on an item file that exists already."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = {}


def rep(p, old, new):
    if p not in files:
        files[p] = open(os.path.join(REPO, p)).read()
    s = files[p]
    if s.count(old) != 1:
        sys.exit(f"REFUSED {p}: anchor x{s.count(old)}: {old[:80]!r}")
    files[p] = s.replace(old, new)


NEW = {
"D-DSKISECT": """- [ ] **D-DSKISECT — A SECTOR PAST THE DISK'S END: `DSKI$(0,1440)` IS "Disk offline" AND `DSKO$ 0,1440` "Disk I/O error" HERE, NO ERROR ON BOTH REFERENCES**
      🎚️ TIER 6 — every error: a raw-sector number past a 720 KB disk's last (1439), on the CF-3300 and the VG-8020 +
      NMS 1200 a silent success.
      🤖 **AUTONOMOUS** — measure first.
      📏 **SEEN (2026-12-04, D-FOREIGNBASIC step 2's run, scratchpad/AE_step2_basic2.out, rows dskierr / dskoerr /
        dskprog):** on disk/test720.dsk the CF-3300 and the NMS 1200 answer `PRINT DSKI$(0,1440)` with an empty line
        and Ok, `DSKO$ 0,1440` with Ok, and in a program under ON ERROR no error at all; zerobas DISK prints "Disk
        offline" (ERR 70 at line 20 in the program) and "Disk I/O error". Sector -1 (65535) is silent on all three.
      ➡️ **STEPS:** (1) what the references DID: read sector 1439 and 1440 into the buffer at (&HF351) after filling it
        with a pattern -- was anything read, was it the wrap of sector 0, or left alone (RAM reads only); (2) the same
        through DSKIO ($4010) from a USR stub -- the error code and the carry DSKIO gives there, our driver vs the CF-3300;
        (3) then decide where ours differs (the driver's sector->track/side mapping or a range check of our own).
""",
"D-FMTKEYS": """- [ ] **D-FMTKEYS — CALL FORMAT's KEYS, MEASURED: THE REFERENCES ASK THE DRIVE AGAIN, ANSWER A BAD CHOICE "Bad parameter", AND DO NOT TAKE A TYPED-AHEAD KEY AS "STRIKE A KEY"; OURS DOES NONE OF THE THREE**
      🎚️ TIER 6 — every error (the dialogue's wrong keys; fmt_dlg's own header says "other keys ignored --
      unmeasured, TIER 6"). The wording ("and strike a key when ready" vs the CF-3300's "Strike a key when ready") is
      Joost's ruling of 2026-11-10 (disk/kernel.asm fmt_dlg) and not part of this item.
      🤖 **AUTONOMOUS** — measured; fix in fmt_dlg (disk/kernel.asm), from BASIC and from MSX-DOS alike.
      📏 **MEASURED (2026-12-04, scratchpad/AE_step2_format.out, rows format / fmtbad / fmt1; CF-3300, VG-8020 + NMS
        1200, zerobas DISK):** (1) drive key `C`: both references print "Drive name? (A,B)" again; ours echoes C and
        shows the menu (and formats A). (2) choice `9`: both references echo it, print "Strike a key when ready", take a
        key, then "Bad parameter" and Ok (the disk untouched: DSKF 706 after); ours ignores 9 (and A) and waits for 1..4.
        (3) the choice typed as `2` + Enter: both references wait for a further key at "Strike a key when ready" (the
        Enter is not it); ours takes the Enter as the key and formats at once -- so a line typed after it reaches BASIC.
        The happy path agrees: "Format complete", DSKF 354 (choice 2) / 351 (choice 1) on ours and the CF-3300.
      ➡️ **STEPS:** (1) whether the references FLUSH the key buffer before "Strike a key" (KILBUF) or skip an Enter only
        -- type `2` then two keys; (2) the drive prompt: which keys re-ask (lower case? B on one drive?); (3) fmt_dlg:
        re-ask, "Bad parameter" (which ERR, if any: under ON ERROR), the flush; price it in the disk ROM (D-FOREIGNBASIC's
        room rules: carve main, not here).
""",
"D-SECBUF": """- [ ] **D-SECBUF — SECBUF ($F34D, the MSX-DOS work area's sector-buffer pointer) IS 0 ON zerobas DISK; THE CF-3300 POINTS IT AT $EF95, THE NMS 1200 AT $EF97**
      🎚️ TIER 6 — no program known to read it yet; one that does writes a sector to $0000 here.
      🤖 **AUTONOMOUS** — measure first.
      📏 **SEEN (2026-12-04, D-FOREIGNBASIC step 2's run, scratchpad/AE_step2_basic2.out row bufptr -- first run
        scratchpad/AE_step2_basic.out):** `PEEK(&HF34D)+256*PEEK(&HF34E)` after boot: CF-3300 EF95, VG-8020 + NMS 1200
        EF97, zerobas DISK 0. The DSKI$ / DSKO$ pointer beside it ($F351, DSKBUF_PTR) agrees: EB95 / EB97 / EB95. Nothing
        in zerobas declares $F34D (basic/sysvars.inc names $F351 only).
      ➡️ **STEPS:** (1) what the CF-3300 keeps at $EF95.. -- which writes land there during FILES / LOAD / a BDOS call
        (addresses only); (2) who reads $F34D (a watchpoint on the cell, MSX-DOS 1 + COMMAND.COM + a DOS program); (3) set
        it in install_basic_hooks if a buffer of ours fits the use -- RAM atlas first.
""",
}
for k, body in NEW.items():
    p = f"todo/open/{k}.md"
    if os.path.exists(os.path.join(REPO, p)):
        sys.exit(f"REFUSED: {p} exists")
    files[p] = body

stubs = "".join(f"- [ ] **{k}** -> [{k}](todo/open/{k}.md) <!-- item:open/{k} -->\n" for k in NEW)
T = "TODO.md"
s = open(os.path.join(REPO, T)).read()
i = s.find("<!-- item:open/D-GOSUBT5 -->")
if i < 0 or s.count("<!-- item:open/D-GOSUBT5 -->") != 1:
    sys.exit("REFUSED TODO.md: D-GOSUBT5's stub not found once")
j = s.index("\n", i) + 1
files[T] = s[:j] + stubs + s[j:]

rep("todo/open/D-BIOSFORMAT.md", """      NEXT: on the CF-3300, call $0147 from an MSX-DOS program and from a ROM / boot program (RAM reads only): which
""", """      📏 **MEASURED FROM AN MSX-DOS PROGRAM (2026-12-04, D-FOREIGNBASIC step 2; scratchpad/xbiosfmt.py + biosfmt.asm,
        scratchpad/AE_biosfmt_cf.out, AE_biosfmt_nobasic.out):** FMTB.COM, run from AUTOEXEC.BAT, CALSLTs $0147 in the main
        ROM's slot. The CF-3300: the SAME dialogue as CALL FORMAT -- "Drive name? (A,B)", its four-line menu, "?", "Strike
        a key when ready", "Format complete" -- in MSX-DOS's SCREEN 1; it returns A = 0, carry clear, SP balanced
        ($D529), 67 s after the call (choice 2). The CPU's writes during the call, per 256-byte page (addresses only):
        $8000-$98FF heavily (~6.4 KB, the track buffer -- page 2, not the TPA at $0100), the stack ($D4xx-$D5xx), the
        work area ($F1xx-$FFxx), $7Fxx (the FDC's memory-mapped registers), 11 writes in $01xx (FMTB's own). Ours (the
        BASIC-less C-BIOS, this tree's disk ROM): refused at once, carry set, A unchanged, no text (as filed).
        ⚠️ A CLEAN-ROOM SLIP OF THE PROBE, TWICE, SCRUBBED AND GUARDED: its end-of-run read of FMTB's register block
        ($01E0) ran while page 0 was the main ROM -- first because the call had not returned, then because MSX-DOS sat
        in a BIOS call -- and printed 11 / 10 bytes of the reference BIOS. Both lines scrubbed from the out file, never
        used; the read now happens inside the watchpoint of FMTB's own end-mark write, when page 0 is RAM.
        ➡️ So the BASIC-less path is the dialogue itself, with the track buffer at $8000 (page 2 is RAM on every host
        that runs a program) and keys through the BIOS (CHGET). Not measured yet: from a ROM / boot program.
      NEXT (was): on the CF-3300, call $0147 from an MSX-DOS program and from a ROM / boot program (RAM reads only): which
""")

rep("todo/open/D-FOREIGNBASIC.md", """        🎯 The 2026-12-03 commit's "in direct mode too" held then -- the hand-over came a day later. The step-1b
        commit's own readings typed no error: no row that could reach it -- the gap this suite closes.
""", """        🎯 The 2026-12-03 commit's "in direct mode too" held then -- the hand-over came a day later. The step-1b
        commit's own readings typed no error: no row that could reach it -- the gap this suite closes.
      📏 **STEP 2, THE ONE MEASURING RUN (2026-12-04; Joost: "do step 2"; scratchpad/xstep2.py, AE_step2_basic.out,
        AE_step2_basic2.out, AE_step2_format.out; xbiosfmt.py, AE_biosfmt_*.out):** the VG-8020 + NMS 1200, the CF-3300
        and zerobas DISK, screens and work-area cells.
        DSKI$ / DSKO$ (slice B's contract): `DSKI$(d,s)` reads the sector into the buffer at (&HF351) and returns an
        EMPTY string (LEN 0) on all three; (&HF351) = EB97 / EB95 / EB95. `DSKO$ d,s` writes that buffer (a pattern
        written at 700 reads back on all three). Errors alike on all three: `DSKI$(0)` / `DSKO$ 0` / `DSKO$ 0,700,1`
        "Syntax error", `DSKO$` "Missing operand", a string drive "Type mismatch", drive 2 the "Insert diskette for drive
        B:" swap prompt, sector -1 silent. Ours under the VG-8020: DSKI$ "Syntax error", DSKO$ HANGS (no Ok -- the suite's
        dsko row; scratchpad/AE_fbacc_open3.out). Two zerobas-wide findings filed: D-DSKISECT (sector 1440), D-SECBUF.
        FORMAT (slice C): the NMS 1200's menu has 2 choices ("Single / Double sided, 80 tracks"; DSKF 354 / 713), the
        CF-3300's 4 (DSKF 351 / 354 for 1 / 2) -- the menu is the DISK INTERFACE's, and ours is the CF-3300's under any
        BASIC. 🧭 RECOMMENDATION for slice C (not yet ruled): under a foreign BASIC our CALL FORMAT answers as under
        zerobas (the CF-3300's dialogue), so the suite's format row compares against the CF-3300's text, not the NMS
        1200's. The dialogue's wrong-key handling differs from both references: D-FMTKEYS. BIOS $0147 without BASIC:
        D-BIOSFORMAT's measured note (the same dialogue, track buffer $8000-$98FF, returns Cy 0).
        AUTOEXEC.BAS (slice A): with `10 PRINT "AUTO";FRE(0)` on the disk the NMS 1200 prints "AUTO 23413" under its
        "Disk BASIC version 1.0" line, then Ok; zerobas DISK "AUTO 23411"; ours under the VG-8020 nothing (open).
        Predicted and scored: DSKI$ "" with the sector at (&HF351) -- hit; sector 1440 "Disk I/O error" on the reference
        -- MISS (silent); drive 2 "Bad drive name" -- MISS (the swap prompt); `DSKI$(0)` Syntax error -- hit; -1 "Illegal
        function call" -- MISS (silent); string "Type mismatch" -- hit; FORMAT "Strike a key" then DSKF ~713 -- hit;
        BIOS $0147 from MSX-DOS: the same dialogue, Cy 0 -- hit; ours refuses -- hit. Apparatus: the CF-3300 boots SCREEN 1
        (rows now reset with `SCREEN 0:WIDTH 40`), a swap prompt eats the next line's first key (error rows now one
        line per boot), FORMAT's own key reads need the echo guard off.
""")

for p, s in files.items():
    open(os.path.join(REPO, p), "w").write(s)
print("edited", sorted(files))
