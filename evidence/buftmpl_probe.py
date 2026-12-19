#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/buftmpl_probe.py [--garbage | --tpl TEXT] [--watch] [ROW ...]
"""D-BUFINTEMPLATE: BUFIN's template keys under MSX-DOS -- CF-3300 against ours.

evidence/buftmpl.asm (our program, run from AUTOEXEC.BAT): BUFIN into buf1, buf1 overwritten with 'Z', then
BUFIN into buf2, which holds "QRS" (count 3) on entry. At 30 s the harness types ABCDEF and Enter (the first
line), then the row's keys into the second call, then Enter. At 45 s it reads the program's block $0400-$047F
(phase, buf1, buf2) and the screen's 24 rows (the VRAM name table from VDP register 2; 40 columns in text mode, else 32). Keys: typed text, or {NAME} for
a key held in the keyboard matrix (RIGHT, DOWN, LEFT, DEL, INS, HOME, SELECT, ESC; ^X = CTRL with X; +SHIFT).
--watch: the row's keys again, with openMSX write watchpoints on buf2 ($0431-$0445) and on the kernel's line copy
($DA40-$DA55, the buffer the MSX-DOS kernel hands the disk ROM's $50E0) and on KBUF's idle stretch ($F41F-$F4C4,
where the CF-3300 builds the line): each write's address and value, the
registers and the stack word. Where a block copy fills it, its source register names where the line was built.
Clean room: keys in; our program's RAM and the screen out. Microsoft's DOS files run as they are.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import build_bufinx_disk as B  # noqa: E402
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402

B.ASM = os.path.join(REPO, "evidence", "buftmpl.asm")
if "--garbage" in sys.argv[1:]:  # buf2 arrives as an uninitialised buffer: count and characters all $EE
    sys.argv.remove("--garbage")
    _g = os.path.join(probe_tmp.ROOT, "buftmpl_garbage.asm")
    open(_g, "w").write(open(B.ASM).read().replace('db      20, 3, "QRS", 13', 'db      20, $EE, $EE, $EE, $EE, $EE'))
    B.ASM = _g
if "--tpl" in sys.argv[1:]:  # buf2 arrives holding this template instead of "QRS"
    _i = sys.argv.index("--tpl")
    _t = sys.argv[_i + 1]
    del sys.argv[_i:_i + 2]
    _g = os.path.join(probe_tmp.ROOT, "buftmpl_tpl.asm")
    open(_g, "w").write(open(B.ASM).read().replace('db      20, 3, "QRS", 13', f'db      20, {len(_t)}, "{_t}", 13'))
    B.ASM = _g
OMSX = omsx_preflight.find_omsx()
DOS = os.path.expanduser("~/Documents/msx/msx/disks/test.dsk")
MACHINES = (("CF", "National_CF-3300"), ("ZB", os.environ.get("BUFT_ZB_MACHINE") or "C-BIOS_MSX1_EU_REPACK_DISK"))
MATRIX = {"RIGHT": (8, 0x80), "DOWN": (8, 0x40), "UP": (8, 0x20), "LEFT": (8, 0x10), "DEL": (8, 0x08),
          "INS": (8, 0x04), "HOME": (8, 0x02), "SELECT": (7, 0x40), "ESC": (7, 0x04), "BS": (7, 0x20)}
ROWS = {
    "plain": "xy",
    "down": "{DOWN}",
    "right2": "{RIGHT}{RIGHT}x{DOWN}",
    "rightall": "{RIGHT}{RIGHT}{RIGHT}{RIGHT}{RIGHT}{RIGHT}{RIGHT}{RIGHT}",
    "del": "{DEL}{DOWN}",
    "ins": "{RIGHT}{INS}xy{DOWN}",
    "insins": "{RIGHT}{INS}x{INS}y{DOWN}",
    "select": "{SELECT}D",
    "ctlx": "{^X}D",
    "cls": "{HOME+SHIFT}D{DOWN}",
    "ctll": "{^L}D{DOWN}",
    "home": "xyz{HOME}{DOWN}",
    "ctlk": "xyz{^K}{DOWN}",
    "bs": "{RIGHT}{RIGHT}{BS}{DOWN}",
    "left": "{RIGHT}{RIGHT}{LEFT}{DOWN}",
    "esc": "{RIGHT}{RIGHT}{ESC}{DOWN}",
    "ctlr": "{RIGHT}{^R}xy{DOWN}",
    "selS": "{SELECT}S",
    "ctlxQ": "{^X}Q",
    "ctllQ": "{^L}Q{DOWN}",
    "rctlxQ": "{RIGHT}{^X}Q",
    "up": "{RIGHT}{UP}{DOWN}",
    "insbs": "{RIGHT}{INS}x{BS}{DOWN}",
    "delall": "{DEL}{DEL}{DEL}{DEL}{DEL}{DOWN}",
    "insoffbs": "{RIGHT}{INS}x{INS}{BS}{DOWN}",
    "rrinsbs": "{RIGHT}{RIGHT}{INS}{BS}{DOWN}",
    "delbs": "{DEL}{BS}{DOWN}",
    "ctlxR": "{^X}R",
    "ctlxRx": "{^X}Rx{DOWN}",
    "clsR": "{HOME+SHIFT}R{DOWN}",
    "ctllS": "{^L}S{DOWN}",
    "escxy": "{RIGHT}{RIGHT}{ESC}xy",
    "insend": "{DOWN}{INS}xy",
    "ctlj": "xy{^J}zw",
    "ctljR": "x{^J}{RIGHT}{RIGHT}",
    "ctljbs": "xy{^J}{BS}z",
    "ctljj": "x{^J}{^J}y",
}


def keys_tcl(seq, t):
    out = []
    for tok in re.findall(r"\{[^}]+\}|.", seq):
        if tok.startswith("{^"):
            k = tok[2:-1].lower()
            out += [f"after time {t:.2f} {{keymatrixdown 6 2}}", f"after time {t + 0.1:.2f} {{type {k}}}",
                    f"after time {t + 0.5:.2f} {{keymatrixup 6 2}}"]
        elif tok.startswith("{"):
            name = tok[1:-1]
            shift = name.endswith("+SHIFT")
            row, bit = MATRIX[name.replace("+SHIFT", "")]
            if shift:
                out.append(f"after time {t - 0.05:.2f} {{keymatrixdown 6 1}}")
            out += [f"after time {t:.2f} {{keymatrixdown {row} {bit}}}", f"after time {t + 0.15:.2f} {{keymatrixup {row} {bit}}}"]
            if shift:
                out.append(f"after time {t + 0.25:.2f} {{keymatrixup 6 1}}")
        else:
            out.append(f'after time {t:.2f} {{type "{tok}"}}')
        t += 0.6
    return out, t


WATCH = "--watch" in sys.argv[1:]
if WATCH:
    sys.argv.remove("--watch")


def watch_tcl(log):
    fmt = ('[format "%.4f w %04X=%02X AF=%04X BC=%04X DE=%04X HL=%04X SP=%04X stack=%04X" [machine_info time] '
           '$::wp_last_address $::wp_last_value [reg AF] [reg BC] [reg DE] [reg HL] [reg SP] '
           '[expr {[debug read memory [reg SP]] + 256 * [debug read memory [expr {[reg SP] + 1}]]}]]')
    return (f"after time 31.00 {{ set ::wl [open {{{log}}} w]; "
            + "".join(f"debug set_watchpoint write_mem {{{a} {b}}} {{}} {{ puts $::wl {fmt}; flush $::wl }}; "
                      for a, b in (("0x0431", "0x0445"), ("0xDA40", "0xDA55"), ("0xF41F", "0xF4C4")))
            + "}")


def run(machine, dsk, seq, td, tag):
    out = os.path.join(td, f"m_{tag}.txt")
    tcl = ["set throttle off", 'after time 30.00 {type "ABCDEF\\r"}']
    if WATCH:
        tcl.append(watch_tcl(os.path.join(td, f"w_{tag}.txt")))
    ks, t = keys_tcl(seq, 32.0)
    tcl += ks
    tcl.append(f'after time {t + 0.3:.2f} {{type "\\r"}}')
    tcl.append(f"after time {max(45, t + 4):.2f} {{ set f [open {{{out}}} w]; "
               f"binary scan [debug read_block memory 0x0400 128] H* m; puts $f $m; "
               f"set nt [expr {{([debug read {{VDP regs}} 2] & 0x0F) * 0x400}}]; "
               f"binary scan [debug read_block VRAM $nt 960] H* v; puts $f $v; "
               f"puts $f [expr {{([debug read {{VDP regs}} 1] & 0x10) ? 40 : 32}}]; "
               f"puts $f [debug read memory 0xF3B0]; close $f; exit }}")
    script = os.path.join(td, f"s_{tag}.tcl")
    open(script, "w").write("\n".join(tcl) + "\n")
    cmd = [OMSX, "-machine", machine, "-diska", dsk, "-command", "set renderer none; set sound_driver null",
           "-script", script]
    p = subprocess.Popen(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    try:
        p.wait(timeout=240)
    except subprocess.TimeoutExpired:
        p.kill()
    if not os.path.exists(out):
        return None
    mem_h, vram_h, width, linlen = open(out).read().split()
    print(f"   ({tag}: LINLEN {linlen})")
    mem, vram, w = bytes.fromhex(mem_h), bytes.fromhex(vram_h), int(width)
    rows = ["".join(chr(c) if 32 <= c < 127 else f"<{c:02X}>" for c in vram[i * w:(i + 1) * w]).rstrip()
            for i in range(24)]
    return mem, [r for r in rows if r.strip()][-3:]


def show(mem):
    def line(b):
        n = b[1]
        return f"{n} {b[2:2 + n].decode('latin-1')!r}" if n <= 20 else f"count {n}?"
    return f"phase {mem[0]} buf1 {line(mem[0x10:])} buf2 {line(mem[0x30:])}"


def main():
    if not os.path.isfile(DOS):
        print(f"INSTRUMENT FAULT: no MSX-DOS 1 disk at {DOS}")
        return 2
    only = sys.argv[1:] or list(ROWS)
    td = tempfile.mkdtemp(dir=probe_tmp.ROOT)
    try:
        base = os.path.join(td, "buft.dsk")
        B.build(DOS, base, td)
        for name in only:
            got = {}
            for side, m in MACHINES:
                dsk = os.path.join(td, f"{side}_{name}.dsk")
                shutil.copyfile(base, dsk)
                got[side] = run(m, dsk, ROWS[name], td, f"{side}_{name}")
            if None in got.values():
                print(f"ROW {name:8s} NO-READING")
                continue
            same = got["CF"][0][:0x50] == got["ZB"][0][:0x50] and got["CF"][1][-2:] == got["ZB"][1][-2:]
            print(f"ROW {name:8s} {ROWS[name]!r:34s} {'SAME' if same else 'DIVERGES'}")
            for side in ("CF", "ZB"):
                print(f"   {side} {show(got[side][0])}")
                wl = os.path.join(td, f"w_{side}_{name}.txt")
                for line in (open(wl).read().splitlines() if WATCH and os.path.exists(wl) else []):
                    print(f"   {side} watch {line}")
                for r in got[side][1]:
                    print(f"   {side} |{r}")
            sys.stdout.flush()
    finally:
        shutil.rmtree(td, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
