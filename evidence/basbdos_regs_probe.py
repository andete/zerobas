#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/basbdos_regs_probe.py > evidence/AE_basbdos_regs.out
"""The contract of each kernel call the CF-3300's Disk BASIC makes for a file channel (evidence/AE_basbdos.out
found which entries: SFIRST $4FB8, FMAKE $461D, FOPEN's $4462, WRBLK $47BE, RDBLK $47B2, FCLOSE $456F).

At each entry, limited to the disk ROM's slot (3-1): the registers, the stack word, the 37 bytes of the FCB DE
points at, the DTA cells ($F23D) and the first 8 bytes at the DTA -- all RAM. On the return word (a one-shot
breakpoint at the stack word): the registers and the FCB again. No code read, nothing stepped.
"""
import os, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "evidence"))
import hookcount_probe as HC                                  # noqa: E402
import loadrun_probe as LR                                    # noqa: E402
import omsx_repl                                              # noqa: E402

ENTRIES = {0x4FB8: "SFIRST", 0x461D: "FMAKE", 0x4462: "FOPENf", 0x47BE: "WRBLK", 0x47B2: "RDBLK", 0x456F: "FCLOSE"}


def prologue(log):
    regs = ('AF=[format %04X [reg AF]] BC=[format %04X [reg BC]] DE=[format %04X [reg DE]] HL=[format %04X [reg HL]] '
            'SP=[format %04X [reg SP]] ret=[format %04X [peek16 [reg SP]]]')
    fcb = 'fcb=[binary encode hex [debug read_block memory [reg DE] 37]]'
    dta = 'dta=[format %04X [peek16 0xF23D]] at=[binary encode hex [debug read_block memory [peek16 0xF23D] 8]]'
    t = [f"set ::bl [open {{{log}}} w]",
         "proc __ret {n de} { puts $::bl \"  RET $n AF=[format %04X [reg AF]] BC=[format %04X [reg BC]] "
         "DE=[format %04X [reg DE]] HL=[format %04X [reg HL]] fcb=[binary encode hex [debug read_block memory $de 37]]\"; "
         "flush $::bl; debug remove_bp $::rb($n) }"]
    for a, n in ENTRIES.items():
        t.append(f"debug set_bp 0x{a:04X} {{[pc_in_slot 3 1]}} {{ puts $::bl \"[format %.3f [machine_info time]] {n} "
                 f"{regs} {fcb} {dta}\"; flush $::bl; "
                 f"set ::rb({n}) [debug set_bp [peek16 [reg SP]] {{[pc_in_slot 3 1] || 1}} \"__ret {n} [reg DE]\"] }}")
    return ("\n".join(t) + "\n",)


def main() -> int:
    tmpd = tempfile.mkdtemp(prefix="basbdosr-")
    dsk = os.path.join(tmpd, "bb.dsk")
    LR.write_files(dsk, {"SMALL   TXT": b"A" * 38 + b"\r\n", "BIG     TXT": (b"B" * 98 + b"\r\n") * 6})
    cases = [
        ("write", ['OPEN"W2.TXT"FOR OUTPUT AS#1:FOR I=1TO6:PRINT#1,STRING$(98,66):NEXT:CLOSE']),
        ("append", ['OPEN"SMALL.TXT"FOR APPEND AS#1:PRINT#1,"ZZ":CLOSE']),
        ("read", ['OPEN"BIG.TXT"FOR INPUT AS#1:A$=INPUT$(300,#1):CLOSE']),
        ("putget", ['OPEN"R2.DAT"AS#1LEN=32:FIELD#1,32ASA$:LSETA$="X":PUT#1,3:GET#1,1:CLOSE']),
    ]
    for tag, lines in cases:
        fd, log = tempfile.mkstemp(prefix=f"bbr-{tag}-", suffix=".txt")
        os.close(fd)
        omsx_repl.run_cases(HC.REF, [("direct", lines)], batch=False, reset=HC.RESET, boot=HC.BOOT, step=HC.STEP,
                            cap_gap=HC.CAP_GAP, diska=dsk, capture="screen", prologue=prologue(log))
        print(f"=== {tag}: {lines[0]}")
        print(open(log).read().rstrip())
        os.unlink(log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
