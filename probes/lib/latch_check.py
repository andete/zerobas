#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""latch_check -- force the delivery race onto its own trigger and score it.

(docs/archive/spec-probe-latch.md.) The batched-injection race has a trigger exactly one
instruction wide: the openMSX `after time` callback that performs an injection
must land on the boundary between C-BIOS `chget`'s

    chget_wait:  ld hl,(GETPNT)      <-- HL latched here
                 ld a,(PUTPNT)       <-- the callback must land HERE
                 cp l
                 jr nz,chget_char
                 ei / halt / jr chget_wait

An injector that moves GETPNT backwards (write at KEYBUF, GETPNT := KEYBUF) is
then invisible to the CPU: HL still holds the pre-injection GETPNT, which the
drained predecessor left at KEYBUF + len(that line incl. CR), so `ld a,(hl)`
starts reading the fresh buffer from offset N. That is the swallow law.

Why the gate exists: `omsx_repl.key_proc` now writes at the current GETPNT and
never moves it, so the race no longer occurs, and the two delivery oracles lose
their only live subject. Their cross-oracle disagreement was their only positive
control (D-ECHO §3.5) and it fires exactly when the race does. Removing the
fault without replacing that control lets a guard go green while measuring
nothing.

zerobas's own call sites now wait in `zb_chget` (basic/island-0160.asm): CHSNS in a
loop, then CHGET only once a key is already waiting. So the REPL no longer sits
in `chget_wait` while a line is injected; the same latch pair (ld hl,(GETPNT) /
ld a,(PUTPNT)) is now the one inside C-BIOS `chsns` ($009C), and there it is
harmless for either injector: CHSNS only reports "a key", and the CHGET that
follows re-reads both pointers. Rows A-C therefore force CHSNS's trigger and must
DELIVER, with the breakpoint proven to have fired (`hl=` recorded) so they cannot
pass by missing it. The positive control is row D's (the chget_char window).

So this gate does not wait for the race: it forces it, with a CPU breakpoint at
the trigger address, and scores both injectors on the same boundary:

    rows A, B  the old injector and omsx_repl.key_proc, forced at CHSNS's
               trigger -> must DELIVER (the CHGET after it re-reads both pointers)
    row C      key_proc on the three safe CHSNS boundaries -> must DELIVER
    row D      the previous-generation injector forced inside chget_char's
               window -> must lose the head of the line (the positive control)
    row E      key_proc in the same window -> must DELIVER, deferred (the fix)
    row F      the row-D injector one instruction past the store -> DELIVER

Row D stops the gate passing vacuously: if the experiment stops reproducing (a
different C-BIOS, a different openMSX scheduling model), row D goes green and the
gate fails rather than certifying nothing.

Row B imports the injector from `omsx_repl` rather than copying it, so the thing
under test cannot drift from the thing shipped. The old injectors' bodies are frozen here:
they are historical artefacts, not maintained code paths.

Subject only. The addresses are derived from the published `CHGET $009F`
jump-table entry and checked against C-BIOS's own source byte signature. The
reference machine is not driven here: locating the same boundary in it would need
a disassembly this project does not do. Its role is the zero-RED outcome control:
it mis-delivers nothing, with either injector.

It cannot judge what it cannot identify. If `$009F` is not a `jp`, or the seven
bytes at `chget_wait` are not `2A FA F3 3A F8 F3 BD`, this exits non-zero saying
so. A guard that cannot judge must say so, not pass.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from omsx_run import find_omsx                       # noqa: E402
import omsx_preflight                                # noqa: E402
import omsx_repl as R                                # noqa: E402

MACHINE = "zerobas_MSX1_EU_DISK"
CHGET_ENTRY = 0x009F                 # published MSX BIOS jump table
CHSNS_ENTRY = 0x009C                 # where the REPL now waits
# chsns = ei / push hl, then the key line's SHIFT test and redraw (36 bytes) -> its latch pair. CHSNS answers A = PUTPNT - GETPNT,
# so its pair is `ld hl,GETPNT / ld a,(PUTPNT) / sub (hl)`: PUTPNT read first,
# GETPNT through HL second. Not chget's SIG.
SNS_OFF = 38
SNS_SIG = "21faf33af8f396"
# chget = call H_CHGE (3) + push hl (1) + push de (1) + the STOP-pause test (ld hl,INTFLG /
# ld a,(hl) / sub 4 / jr nz / ld (hl),a: 9, C-BIOS 0.32's) -> chget_wait.
WAIT_OFF = 14
# chget_wait is the latch pair itself (ld hl,(GETPNT) / ld a,(PUTPNT) / cp l): C-BIOS 0.35 waits, with the
# cursor, inside chget again. The REPL reaches CHGET only once CHSNS saw a key, so the pair here is
# located and vouched for, not scored.
SIG = "2afaf33af8f3bd"
TARGET = '10 PRINT"ABCDEFG"'         # stored line 10; a mangle rejects it outright

# --- the second window (docs/archive/spec-probe-latch2.md) --------------------------
# chget_char, past chget_wait and its cursor wait loop. The code waits in D:
#   +0 ld d,(hl) / +1 call key_next / +4 ld (GETPNT),hl / +7 ld a,d / pop de / pop hl / ei / ret
# and key_next, shared with the interrupt's side of the buffer:
#   +0 inc hl / ld a,l / cp $18 / ret nz / +5 ld hl,KEYBUF / ret
# The window runs from just after the read to the store, through key_next. docs/archive/spec-probe-latch2.md
# quotes the earlier form (ld a,(hl) / push af / ... / pop af, offsets 1/8/11/14).
# The two signatures span the whole window and embed KEYBUF ($FBF0) and GETPNT
# ($F3FA), so they vouch for the sysvar contract as well as the addresses; `....` is key_next's address.
CHAR_OFF = 46                        # chget -> chget_char (past the cursor wait loop)
SIG2 = "56cd....22faf37ad1e1fbc9"
SIG_NEXT = "237dfe18c021f0fbc9"
# Offsets from chget_char to the boundaries this scores.
B_READ = 1                           # call key_next, just after the read -- first FATAL boundary
B_STORE = 4                          # ld (GETPNT),hl, last FATAL one
B_SAFE = 7                           # ld a,d -- past the store: SAFE again
N_WRAP = 5                           # from key_next: ld hl,KEYBUF (wrap path only)
# Ten spaces: the tokeniser skips leading blanks, so the prefix the machine has
# already consumed is invisible and the stored line number is the swallow count
# (0 -> 54321, 1 -> 4321, 2 -> 321 ...). No screen decoding, no new oracle.
TARGET2 = '54321 PRINT"X"'
PRED2 = " " * 10
# 31 spaces + CR walks GETPNT to $FC14, so the predecessor's 4th character sits
# at $FC17 and `inc hl` there takes the wrap path. Only an injector that writes
# at GETPNT can get there: OLD_KEY resets GETPNT := KEYBUF every time and a
# payload is at most 39 B.
FILLER2 = " " * 31
# Every row fires on the first hit. For the wrap that is required: the wrap path is
# entered only when the consuming pointer crosses KEYBUF+40, so the first hit IS
# the wrap. A later hit gets `NO HIT`, which the row reports rather than scoring.
HIT = 1

# The previous-generation injector, frozen and character-identical to the
# `key_proc()` shipped at 53825bf. It is the fault, kept only so rows D have a
# subject that must still fail.
GETPNT_KEY = """proc __key {s} {
  set n [string length $s]
  set g [expr {[debug read memory %(GP)d] + 256*[debug read memory %(GP1)d]}]
  for {set i 0} {$i < $n} {incr i} {
    set a [expr {$g + $i}]
    if {$a >= %(END)d} { incr a -%(SZ)d }
    debug write memory $a [scan [string index $s $i] %%c]
  }
  set p [expr {$g + $n}]
  if {$p >= %(END)d} { incr p -%(SZ)d }
  debug write memory %(PP)d [expr {$p & 0xFF}]
  debug write memory %(PP1)d [expr {($p >> 8) & 0xFF}]
}
""" % dict(GP=R.GETPNT, GP1=R.GETPNT + 1, PP=R.PUTPNT, PP1=R.PUTPNT + 1,
           END=R.KEYBUF + R.KEYBUF_SZ, SZ=R.KEYBUF_SZ)

# The original injector, frozen. Not imported, not maintained: the fault, kept
# only so the gate has a subject that must still fail.
OLD_KEY = """proc __key {s} {
  set n [string length $s]
  for {set i 0} {$i < $n} {incr i} {
    debug write memory [expr {%(KB)d + $i}] [scan [string index $s $i] %%c] }
  debug write memory %(GP)d [expr {%(KB)d & 0xFF}]
  debug write memory %(GP1)d [expr {(%(KB)d >> 8) & 0xFF}]
  set p [expr {%(KB)d + $n}]
  debug write memory %(PP)d [expr {$p & 0xFF}]
  debug write memory %(PP1)d [expr {($p >> 8) & 0xFF}]
}
""" % dict(KB=R.KEYBUF, GP=R.GETPNT, GP1=R.GETPNT + 1,
           PP=R.PUTPNT, PP1=R.PUTPNT + 1)

_PROBE = """set throttle off
set f [open {%(OUT)s} w]
%(KEY)s
proc __inj {s} { append s "\\r"; __key $s }
proc __lines {p} {
  set cur [expr {[debug read memory $p] + 256*[debug read memory [expr {$p+1}]]}]
  set out {}
  for {set i 0} {$i < 128} {incr i} {
    set link [expr {[debug read memory $cur] + 256*[debug read memory [expr {$cur+1}]]}]
    if {$link == 0} { break }
    lappend out [expr {[debug read memory [expr {$cur+2}]] + 256*[debug read memory [expr {$cur+3}]]}]
    if {$link <= $cur} { break }
    set cur $link }
  return [join $out ,] }
proc fire {} {
  global f bpid
  puts $f "hl=[format %%04X [reg hl]]"
  __inj {%(TARGET)s}
  debug remove_bp $bpid }
after time  8.0 {
  set e [debug read memory %(ENTRY)d]
  set b [expr {[debug read memory %(ENTRY1)d] + 256*[debug read memory %(ENTRY2)d]}]
  binary scan [debug read_block memory [expr {$b + %(WAIT)d}] 7] H* sig
  puts $f "entry=$e"
  puts $f "chget=$b"
  puts $f "sig=$sig"
  flush $f
  __inj {NEW} }
after time 10.0 { __inj {%(PRED)s} }
%(ARM)s
after time 15.0 {
  puts $f "chain=[__lines %(TXTTAB)d]"
  flush $f; close $f; exit }
"""


def _run(key_body: str, addr: str | None, pred: str,
         entry: int = CHGET_ENTRY, wait_off: int = WAIT_OFF) -> dict:
    """One boot. `addr` None = no breakpoint armed at all -- the locate-only run,
    which must not inject a stray target line just to read three sysvars."""
    out = tempfile.NamedTemporaryFile(suffix=".txt", prefix="latch_",
                                      delete=False).name
    tcl = out + ".tcl"
    arm = ("" if addr is None else
           f"after time 12.0 {{ global bpid; "
           f"set bpid [debug set_bp {addr} {{}} {{ fire }}] }}")
    with open(tcl, "w") as f:
        f.write(_PROBE % dict(OUT=out, KEY=key_body, TARGET=TARGET, PRED=pred,
                              ARM=arm, ENTRY=entry,
                              ENTRY1=entry + 1, ENTRY2=entry + 2,
                              WAIT=wait_off, TXTTAB=R.TXTTAB))
    if os.path.exists(out):
        os.unlink(out)
    cmd = [find_omsx(None), "-machine", MACHINE,
           "-command", "set renderer none; set sound_driver null",
           "-script", tcl]
    subprocess.run(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=180)
    got: dict = {}
    if os.path.exists(out):
        for ln in open(out):
            k, _, v = ln.strip().partition("=")
            got[k] = v
        os.unlink(out)
    os.unlink(tcl)
    return got


# The second-window probe. It differs from _PROBE in one way: the breakpoint is
# armed in the same atomic callback that injects the predecessor, because the
# window it forces exists only while a line is being consumed. `chget_char` is
# reached only when GETPNT != PUTPNT, so a hit is the non-drained precondition;
# the probe reads both pointers back anyway, so a run that measured a drained
# buffer says so instead of scoring.
_PROBE2 = """set throttle off
set f [open {%(OUT)s} w]
%(KEY)s
proc __inj {s} { append s "\\r"; __key $s }
proc __ptr {p} { return [expr {[debug read memory $p] + 256*[debug read memory [expr {$p+1}]]}] }
proc __lines {p} {
  set cur [__ptr $p]
  set out {}
  for {set i 0} {$i < 128} {incr i} {
    set link [expr {[debug read memory $cur] + 256*[debug read memory [expr {$cur+1}]]}]
    if {$link == 0} { break }
    lappend out [expr {[debug read memory [expr {$cur+2}]] + 256*[debug read memory [expr {$cur+3}]]}]
    if {$link <= $cur} { break }
    set cur $link }
  return [join $out ,] }
proc fire {} {
  global f bpid hits
  incr hits
  if {$hits != %(K)d} { return }
  puts $f "pc=[format %%04X [reg pc]]"
  puts $f "hl=[format %%04X [reg hl]]"
  puts $f "getpnt=[format %%04X [__ptr %(GP)d]]"
  puts $f "putpnt=[format %%04X [__ptr %(PP)d]]"
  flush $f
  __inj {%(TARGET)s}
  debug remove_bp $bpid }
after time  8.0 {
  set e [debug read memory %(ENTRY)d]
  set b [expr {[debug read memory %(ENTRY1)d] + 256*[debug read memory %(ENTRY2)d]}]
  binary scan [debug read_block memory [expr {$b + %(CHAR)d}] 12] H* sig
  set k [expr {[debug read memory [expr {$b + %(CHAR)d + 2}]] + 256*[debug read memory [expr {$b + %(CHAR)d + 3}]]}]
  binary scan [debug read_block memory $k 9] H* signext
  puts $f "next=$k"
  puts $f "signext=$signext"
  puts $f "entry=$e"
  puts $f "chget=$b"
  puts $f "sig=$sig"
  flush $f
  __inj {NEW} }
after time  9.0 { %(FILL)s }
after time 10.0 {
  global bpid hits
  set hits 0
  set bpid [debug set_bp %(ADDR)s {} { fire }]
  __inj {%(PRED)s} }
after time 15.0 {
  puts $f "defer=[expr {[info exists ::__zbdefer] ? $::__zbdefer : -1}]"
  puts $f "hits=$hits"
  puts $f "chain=[__lines %(TXTTAB)d]"
  flush $f; close $f; exit }
"""


def _run2(key_body: str, addr: int, k: int, filler: str = "") -> dict:
    """One boot of the second-window probe. `k` selects which consumed
    character the breakpoint interrupts."""
    out = tempfile.NamedTemporaryFile(suffix=".txt", prefix="latch2_",
                                      delete=False).name
    tcl = out + ".tcl"
    with open(tcl, "w") as f:
        f.write(_PROBE2 % dict(
            OUT=out, KEY=key_body, TARGET=TARGET2, PRED=PRED2, K=k,
            ADDR=hex(addr), ENTRY=CHGET_ENTRY, ENTRY1=CHGET_ENTRY + 1,
            ENTRY2=CHGET_ENTRY + 2, CHAR=CHAR_OFF, GP=R.GETPNT, PP=R.PUTPNT,
            TXTTAB=R.TXTTAB,
            FILL=("" if not filler else "__inj {%s}" % filler)))
    if os.path.exists(out):
        os.unlink(out)
    cmd = [find_omsx(None), "-machine", MACHINE,
           "-command", "set renderer none; set sound_driver null",
           "-script", tcl]
    subprocess.run(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=180)
    got: dict = {}
    if os.path.exists(out):
        for ln in open(out):
            key, _, v = ln.strip().partition("=")
            got[key] = v
        os.unlink(out)
    os.unlink(tcl)
    return got


def _row2(label: str, key_body: str, addr: int, k: int, want: str,
          filler: str = "", need_defer: bool = False) -> tuple[str, bool]:
    """Score one second-window row. The precondition is read, never assumed: a
    run whose buffer was drained at the hit measured nothing and fails saying
    so, rather than reporting the absence of a fault it could not have seen."""
    got = _run2(key_body, addr, k, filler)
    gp, pp = got.get("getpnt"), got.get("putpnt")
    if not gp or not pp:
        return f"{label}  -- NO HIT (breakpoint never fired)", False
    if gp == pp:
        return f"{label}  -- BUFFER WAS DRAINED ({gp}); measures nothing", False
    chain = got.get("chain")
    ok = chain == want
    verdict = "DELIVERED" if want == "54321" else "MANGLED"
    if need_defer and int(got.get("defer", "-1")) < 1:
        return (f"{label}  -- the drain guard NEVER FIRED (defer=0, "
                f"chain {chain!r})"), False
    if not ok:
        return f"{label} -> want {verdict} ({want}), GOT chain {chain!r}", False
    d = int(got.get("defer", "-1"))
    # A frozen body has no counter to report; only `key_proc` carries one.
    how = f"{d} deferrals" if d >= 0 else "frozen body, no drain guard"
    return f"{label} -> {verdict} (swallow {5 - len(want)}, " \
           f"chain {chain!r}, {how})", ok


def address2(base: int) -> tuple[int, int]:
    """Locate `chget_char` and `key_next` and vouch for the whole window, or raise SystemExit.
    A gate that cannot identify its subject may not score a guessed address."""
    got = _run2(R.key_proc(), base + CHAR_OFF + B_SAFE, 1)   # a SAFE boundary
    if not re.fullmatch(SIG2, got.get("sig", "")) or got.get("signext") != SIG_NEXT:
        raise SystemExit(
            f"latch-check: CANNOT JUDGE -- chget_char "
            f"({base + CHAR_OFF:#06x}) reads {got.get('sig')!r} and key_next {got.get('signext')!r}, not the "
            f"{SIG2!r} and {SIG_NEXT!r} this gate was written against (ld d,(hl) / call key_next / "
            "ld (GETPNT),hl; inc hl / ld a,l / cp $18 / ret nz / ld hl,KEYBUF / ret). "
            "The second window this scores may have moved; "
            "re-derive it before trusting either delivery oracle.")
    return base + CHAR_OFF, int(got["next"])


def address(entry: int = CHGET_ENTRY, wait_off: int = WAIT_OFF,
            sig: str = SIG) -> tuple[int, str]:
    """Locate the latch pair behind a BIOS entry (`chget_wait` by default, or
    `chsns`'s) and vouch for it, or raise SystemExit."""
    got = _run(R.key_proc(), None, "CLS", entry, wait_off)  # locate only
    if not got:
        raise SystemExit("latch-check: CANNOT JUDGE -- no output from openMSX "
                         f"(machine {MACHINE} missing? run `make machines`)")
    if got.get("entry") != "195":                 # $C3 = jp
        raise SystemExit(f"latch-check: CANNOT JUDGE -- {entry:#06x} holds "
                         f"opcode {got.get('entry')}, not a `jp`")
    wait = int(got["chget"]) + wait_off
    if got.get("sig") != sig:
        raise SystemExit(
            f"latch-check: CANNOT JUDGE -- chget_wait ({wait:#06x}) reads "
            f"{got.get('sig')!r}, not the {sig!r} this gate was written against "
            "(chget: its latch pair; chsns: its latch pair). The trigger this scores may have "
            "moved; re-derive it before trusting either delivery oracle.")
    return wait, got["chget"]


def main() -> int:
    wait, base = address(CHSNS_ENTRY, SNS_OFF, SNS_SIG)
    # the trigger: between the two pointer reads (`ld a,(PUTPNT)`); its neighbours
    fatal, safe = wait + 3, [wait, wait + 6, wait + 7]
    print(f"latch-check: chsns ${int(base):04X}  latch pair ${wait:04X}  "
          f"trigger ${fatal:04X} (the REPL's wait since D-KEYSHIFT)")
    rows: list[tuple[str, bool]] = []
    # Row A -- the frozen original injector, forced onto CHSNS's trigger while the
    # REPL waits. At CHSNS a stale HL only decides "a key is waiting" and the
    # CHGET that follows re-reads both pointers, so the line must arrive. `hl`
    # present = the breakpoint fired (not vacuous).
    for pred, swallow in [("CLS", 4), ("CLS:CLS", 8), ("CLS:REM123456", 14)]:
        got = _run(OLD_KEY, hex(fatal), pred, CHSNS_ENTRY, SNS_OFF)
        rows.append((f"A  old injector, forced at CHSNS, predecessor {swallow:2d} B  "
                     f"-> DELIVERED (fired)", "hl" in got and got.get("chain") == "10"))


    # Row B -- the shipped injector, same boundary, same predecessors.
    for pred, swallow in [("CLS", 4), ("CLS:CLS", 8), ("CLS:REM123456", 14)]:
        got = _run(R.key_proc(), hex(fatal), pred, CHSNS_ENTRY, SNS_OFF)
        rows.append((f"B  key_proc,     forced at CHSNS, predecessor {swallow:2d} B  "
                     f"-> DELIVERED (fired)", "hl" in got and got.get("chain") == "10"))


    # Row C -- the shipped injector on CHSNS's neighbouring boundaries.
    for addr, what in zip(safe, ["ld hl,GETPNT", "sub (hl)", "pop hl"]):
        got = _run(R.key_proc(), hex(addr), "CLS:REM123456", CHSNS_ENTRY, SNS_OFF)
        rows.append((f"C  key_proc,     forced at ${addr:04X} ({what})"
                     f"{'':<3}-> DELIVERED (fired)", "hl" in got and got.get("chain") == "10"))


    # chget's own base, for rows D/E/F.
    _, base = address()

    # --- the second window ---
    # Rows D/E/F force a window that exists only while the machine is consuming a
    # line, which no `after time` schedule reaches (the buffer was measured drained
    # before 2039/2039 injections). A breakpoint inside `chget_char` manufactures
    # the precondition and forces the boundary at the same time
    # (docs/archive/spec-probe-latch2.md §3).
    char, following = address2(int(base))
    print(f"latch-check: chget_char ${char:04X}  window "
          f"${char + B_READ:04X}-${char + B_STORE:04X}, key_next ${following:04X}")


    boundaries = [(char + B_READ, "call key_next"), (char + B_STORE, "ld (GETPNT),hl"),
                  (following + N_WRAP, "ld hl,KEYBUF (wrap)")]

    # Row D -- the positive control for this window: the previous-generation
    # injector, race-free at $1197, loses the head of the line here.
    for at, what in boundaries:
        rows.append(_row2(
            f"D  D-LATCH injector, forced at ${at:04X} ({what})",
            GETPNT_KEY, at, HIT, "4321",
            FILLER2 if at == following + N_WRAP else ""))


    # Row E -- the fix. `need_defer` is the anti-vacuity clause for the guard
    # itself: green because the guard fired, not because the boundary was missed.
    for at, what in boundaries:
        rows.append(_row2(
            f"E  key_proc,          forced at ${at:04X} ({what})",
            R.key_proc(), at, HIT, "54321",
            FILLER2 if at == following + N_WRAP else "", need_defer=True))


    # Row F -- the far-side green control. One instruction past the store the same
    # frozen injector delivers, so rows D show the latch and not merely "we
    # injected into a buffer that was being consumed".
    rows.append(_row2(
        f"F  D-LATCH injector, forced at ${char + B_SAFE:04X} (ld a,d)",
        GETPNT_KEY, char + B_SAFE, HIT, "54321"))

    for label, ok in rows:
        print(f"  {'PASS' if ok else 'FAIL'}  {label}")
    bad = sum(1 for _, ok in rows if not ok)
    print(f"latch-check: {len(rows) - bad}/{len(rows)} rows")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
