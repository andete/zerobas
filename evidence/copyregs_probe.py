#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/copyregs_probe.py > evidence/AE_copyregs.out
"""How the CF-3300's Disk BASIC runs COPY through the kernel: every SFIRST / SNEXT / FOPEN / FMAKE / FDEL / RDBLK /
WRBLK / FCLOSE call with its registers (RDBLK's and WRBLK's HL = the bytes, the DTA = where they go), and on return
the registers and the FCB, each stamped with machine_info time -- the logging of evidence/basbdos_regs_probe.py
(breakpoints at the kernel's entries and at the return word only; registers and RAM, no code read, nothing stepped).

Files made first on the same disk: SMALL.TXT (40 B) written into the image; B4K.BIN (BSAVE &HC000..&HCFFF) and
B30K.DAT (30000 B, more than BASIC's free RAM) written into the image; B4K.BIN (BSAVE &HC000..&HCFFF) made by
the CF-3300 itself. After the runs: whether C30.DAT is a byte-exact copy, from the image.
"""
import os, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "evidence"))
import hookcount_probe as HC                                  # noqa: E402
import basbdos_regs_probe as BR                               # noqa: E402
import omsx_repl                                              # noqa: E402

os.environ["ZEROBAS_REFCACHE"] = "0"                          # the log is a side file: a cached screen skips the run
BR.ENTRIES.update({0x5006: "SNEXT", 0x436C: "FDEL"})


def main() -> int:
    tmpd = tempfile.mkdtemp(prefix="copyregs-")
    dsk = os.path.join(tmpd, "cr.dsk")
    BR.LR.write_files(dsk, {"SMALL   TXT": b"A" * 38 + b"\r\n",
                            "B30K    DAT": bytes((i * 7 + i // 256) & 0xFF for i in range(30000))})
    omsx_repl.run_cases(HC.REF, [("direct", ['BSAVE"B4K.BIN",&HC000,&HCFFF', 'FILES'])],
                        batch=False, reset=HC.RESET, boot=HC.BOOT, step=6.0, cap_gap=HC.CAP_GAP, diska=dsk,
                        capture="screen")
    cases = [
        ("small", ['COPY"SMALL.TXT"TO"C1.TXT"']),
        ("4k", ['COPY"B4K.BIN"TO"C4.BIN"']),
        ("30k", ['COPY"B30K.DAT"TO"C30.DAT"']),
        ("over", ['COPY"SMALL.TXT"TO"C4.BIN"']),
        ("wild", ['COPY"C*.TXT"TO"W*.TXT"']),
    ]
    for tag, lines in cases:
        fd, log = tempfile.mkstemp(prefix=f"cr-{tag}-", suffix=".txt")
        os.close(fd)
        scr = omsx_repl.run_cases(HC.REF, [("direct", lines)], batch=False, reset=HC.RESET, boot=HC.BOOT,
                                  step=12.0, cap_gap=HC.CAP_GAP, diska=dsk, capture="screen",
                                  prologue=BR.prologue(log))[0] or ""
        print(f"=== {tag}: {lines[0]}")
        print("  screen: " + " | ".join(r.strip() for r in str(scr).split("\n") if r.strip())[-200:])
        for r in open(log).read().rstrip().split("\n"):
            print("  " + (r[:170] if len(r) > 170 else r).strip())
        os.unlink(log)
    import loadrun_probe as LR
    img = open(dsk, "rb").read()
    g = LR.geom(img)
    a, b = LR.read_file(img, g, "B30K    DAT"), LR.read_file(img, g, "C30     DAT")
    print(f"=== C30.DAT is B30K.DAT, byte for byte: {a is not None and a == b} ({len(b or b'')} B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
