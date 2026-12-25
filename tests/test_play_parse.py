# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the audio Slice-2a MML parser tenant (play_parse_tenant), no emulator.

This is the load-bearing fast layer for Slice 2a (docs/spec-basic-audio-play-
slice2a.md §8): it RUNS the page-1 parser tenant against representative MML and
DECODES the resulting VOICxQ packet bytes back into (pitch, amplitude, frames),
asserting them against the MML via the shared oracle tests/mml_ref.py. A green
assembly proves nothing here -- the arc lesson is that only running the parser
catches register/ordering bugs (memory: error-handling-arc).

The tenant is a pure RAM leaf, so we assemble the whole sub image and CALL the
tenant label directly with the per-voice (ptr,len) + AUDIO_VMASK marshalled into
RAM exactly as the resident ex_play stub would. We also check the Q2 RAM-
faithfulness surface: MUSICF reflects the present voices, and each QUETAB ring
descriptor's byte count / buffer address land at the reference addresses.
"""

import os
from _tmp import tp
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine, load_symbols  # noqa: E402
import mml_ref  # noqa: E402

SUB_ROM = tp("zb_playparse_sub.rom")
SUB_SYM = tp("zb_playparse_sub.sym")

# Work-area addresses (mirror basic/sysvars.inc; the tenant writes these).
QUETAB = 0xF959
VOICAQ = 0xF975
MUSICF = 0xFB3F
PLYCNT = 0xFB40
VCBA = 0xFB41
VCB_STRIDE = 0x25
VCX_VCXLEN = 2
VCX_VCXPTR = 3
VCX_TEMPO = 17
AUDIO_VMASK = AUDIO_STATUS = ST_GO = None   # read from SUB_SYM by build(): they sit in the
                                    # moving workspace (a hard-coded copy went stale
                                    # at D-STRSCRBUF's one-page shift)

QD_STRIDE = 6
QD_PUT, QD_GET, QD_PUTBAK, QD_SIZE, QD_ADDR = 0, 1, 2, 3, 4

# The VG-8020's packet (basic/sysvars.inc PK_*, D-BIOSRUNG / STRTMS 2026-11-12):
# NOTE [n<<5|dur hi][dur lo][vol]([M hi][M lo])[tone hi][tone lo], REST [$20|dur hi]
# [dur lo][$80], END $FF
PK_REST, PK_NOTE3, PK_END = 0x20, 0x60, 0xFF
SRC = 0x8200  # where we place MML source strings (RAM, visible to a page-1 tenant)


def build():
    subprocess.run(["pasmo", "-I", "sub", "--bin", "sub/sub.asm", SUB_ROM, SUB_SYM],
                   cwd=ROOT, check=True, capture_output=True)
    global AUDIO_VMASK, AUDIO_STATUS, ST_GO
    s = load_symbols(SUB_SYM)
    AUDIO_VMASK, AUDIO_STATUS = s["AUDIO_VMASK"], s["AUDIO_STATUS"]
    ST_GO = s["st_go"]          # main's STRTMS body (basic/subromcall.asm), via the ABI


def decode_queue(m, voice, start=None):
    """Walk voice's RING (QUETAB get .. put, wrapping at 128) -> decoded packets,
    in the VG-8020's format, read back into tuples: a REST is a silent
    ("NOTE", 0, 0, frames); an ENVELOPE note (vol bit 4: the servicer rewrites R13)
    comes first as ("ENV", shape, the M period or None when no M bytes ride on it);
    a note's amp is what the PSG keeps of the vol byte (5 bits)."""
    base = VOICAQ + voice * 128
    q = QUETAB + voice * 6
    p = m.mem[q + QD_GET] if start is None else start
    put = m.mem[q + QD_PUT]

    def byte():                  # PRE-increment: GET is the last byte read (the VG-8020)
        nonlocal p
        p = (p + 1) & 127
        return m.mem[base + p]
    out = []
    for _ in range(200):  # guard
        if p == put:
            break
        b0 = byte()
        if b0 == PK_END:
            out.append(("END",))
            continue
        fr = ((b0 & 0x1F) << 8) | byte()
        vol = byte()
        if b0 < PK_NOTE3:
            assert vol == 0x80, f"rest vol byte {vol:#x}"
            out.append(("NOTE", 0, 0, fr))
            continue
        env = None
        if vol & 0x40:
            env = (byte() << 8) | byte()
        if vol & 0x10:
            out.append(("ENV", vol & 0x0F, env))
        per = (byte() << 8) | byte()
        out.append(("NOTE", per, vol & 0x1F, fr))
    return out


def machine():
    """The sub ROM at 0. st_go lives in MAIN's page 0, which this harness does not load:
    st_play's logic (basic/subromcall.asm) is planted at the ABI address, so PLAY's start
    (pt_parse, after the window's last voice) runs as on the machine: MUSICF not 0 -> ret;
    every ring's PUT = GET -> ret; else ld hl,PLYCNT / dec (hl) / ld a,7 / ld (MUSICF),a /
    ret (st_start's words := 1 left out: the parser never reads them)."""
    m = Machine(SUB_ROM, SUB_SYM, rom_base=0x0000)
    quetab = 0xF959
    code = [0x3A, MUSICF & 255, MUSICF >> 8, 0xB7, 0xC0,       # ld a,(MUSICF) / or a / ret nz
            0x21, quetab & 255, quetab >> 8, 0x06, 0x03,        # ld hl,QUETAB / ld b,3
            0x7E, 0x23, 0xBE, 0x20, 0x07,                       # lp: ld a,(hl) / inc hl / cp (hl) / jr nz,go
            0x11, 0x05, 0x00, 0x19, 0x10, 0xF5, 0xC9,           # ld de,5 / add hl,de / djnz lp / ret
            0x21, PLYCNT & 255, PLYCNT >> 8, 0x35, 0x3E, 7,     # go: ld hl,PLYCNT / dec (hl) / ld a,7
            0x32, MUSICF & 255, MUSICF >> 8, 0xC9]              # ld (MUSICF),a / ret
    for i, b in enumerate(code):
        m.mem[ST_GO + i] = b
    return m


def gicini(m):
    """The work area as the BIOS's GICINI leaves it (cbios/src/main.asm), which is where PLAY starts from."""
    for a in range(0xF800, 0xFC00):
        m.mem[a] = 0
    for v in range(3):
        m.poke(VCBA + v * VCB_STRIDE + 15, bytes([4, 4, 120, 0x88, 0xFF]))
        q, buf = QUETAB + v * QD_STRIDE, VOICAQ + v * 128
        m.poke(q, bytes([0, 0, 0, 127, buf & 255, buf >> 8]))


def parse(voices, seed=True):
    """Run the tenant on `voices` (list of up-to-3 MML byte strings; None = absent).
    Returns (machine, status). seed=True: the work area is GICINI's."""
    m = machine()
    if seed:
        gicini(m)
    mask = 0
    off = SRC
    for v, s in enumerate(voices):
        if s is None:
            continue
        m.poke(off, s)
        vcb = VCBA + v * VCB_STRIDE
        m.mem[vcb + VCX_VCXLEN] = len(s)
        m.poke_w(vcb + VCX_VCXPTR, off)
        mask |= (1 << v)
        off += len(s) + 1
    m.mem[AUDIO_VMASK] = mask
    m.mem[AUDIO_STATUS] = 0xEE
    m.call("play_parse_tenant")
    return m, m.mem[AUDIO_STATUS]


def run():
    build()
    fails = 0

    def check(label, got, want):
        nonlocal fails
        ok = got == want
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {label:52} -> {got!r}"
              + ("" if ok else f"\n      want {want!r}"))

    def note(n, tempo=120, length=4, dots=0, amp=8):
        return ("NOTE", mml_ref.note_period(n), amp, mml_ref.note_frames(tempo, length, dots))

    # note numbers: n = (octave-1)*12 + semitone; C=0,D=2,E=4,F=5,G=7,A=9,B=11
    C4, D4, E4, G4, A4 = 3 * 12 + 0, 3 * 12 + 2, 3 * 12 + 4, 3 * 12 + 7, 3 * 12 + 9

    # --- basic notes at the defaults (O4 L4 T120 V8) ---------------------------
    m, st = parse([b"CDE"])
    check("PLAY \"CDE\" status ok", st, 0)
    check("PLAY \"CDE\" queue", decode_queue(m, 0),
          [note(C4), note(D4), note(E4), ("END",)])
    check("PLAY \"CDE\" MUSICF bit0", m.mem[MUSICF] & 1, 1)
    check("PLAY \"CDE\" QUETAB put=byte count", m.mem[QUETAB + QD_PUT], 3 * 5 + 1)
    check("PLAY \"CDE\" QUETAB addr=VOICAQ",
          m.mem[QUETAB + QD_ADDR] | (m.mem[QUETAB + QD_ADDR + 1] << 8), VOICAQ)

    # --- accidentals (# + -) ---------------------------------------------------
    m, st = parse([b"C#C+D-"])
    check("accidentals C# C+ D-", decode_queue(m, 0),
          [note(C4 + 1), note(C4 + 1), note(D4 - 1), ("END",)])
    # 🔴 EDGE-CROSSING ACCIDENTALS WRAP THE SEMITONE MOD 12 INSIDE THE OCTAVE
    # (D-CLAMPPITCH, PSG-trace measured on the VG-8020): C- is B of the SAME
    # octave (a seventh UP), B# is C of the SAME octave (a seventh DOWN), at
    # every octave -- the old edge clamp and the plausible octave-borrow are
    # BOTH wrong, and they coincide on the O1/O8 edge rows, which is why these
    # vectors pin the mid-octave cases too.
    m, st = parse([b"O1C-O8B#C-B#"])
    check("edge accidentals wrap in-octave", decode_queue(m, 0),
          [note(0 * 12 + 11),           # O1 C- -> B1
           note(7 * 12 + 0),            # O8 B# -> C8
           note(7 * 12 + 11),           # O8 C- -> B8
           note(7 * 12 + 0),            # O8 B# -> C8 again
           ("END",)])

    # --- octave: O --------------------------------------------------------------
    m, st = parse([b"O5CO6CO5C"])
    check("octave O5 C O6 C O5 C", decode_queue(m, 0),
          [note(5 * 12 + 0 - 12), note(6 * 12 + 0 - 12), note(5 * 12 + 0 - 12), ("END",)])
    # (O5 sets octave 5 -> C = note (5-1)*12)

    # --- '>' and '<' are NOT MSX1 MML (BOTH references raise ERR 5) --------------
    # 🔴 THIS TEST USED TO ASSERT THE OPPOSITE, and the tenant used to
    # implement them. D-KWPLAY (2026-09-15) measured `PLAY"L1>C"` on the VG-8020 AND
    # the CF-3300, in three spellings, and both answered Illegal function call while
    # this tree happily sounded the shifted note -- an OVER-acceptance, the same
    # class as '&' and found the same way.
    m, st = parse([b"C>C"])
    check("'>' octave-up unsupported -> ERR 5", st, 5)
    m, st = parse([b"O5C<C"])
    check("'<' octave-down unsupported -> ERR 5", st, 5)

    # --- explicit length + dots ------------------------------------------------
    m, st = parse([b"C8C4.C2"])
    check("length C8 C4. C2", decode_queue(m, 0),
          [note(C4, length=8), note(C4, length=4, dots=1), note(C4, length=2), ("END",)])

    # --- L default length ------------------------------------------------------
    m, st = parse([b"L8CC"])
    check("L8 sets default length", decode_queue(m, 0),
          [note(C4, length=8), note(C4, length=8), ("END",)])

    # --- T tempo ---------------------------------------------------------------
    m, st = parse([b"T240C"])
    check("T240 tempo", decode_queue(m, 0), [note(C4, tempo=240), ("END",)])

    # --- V volume --------------------------------------------------------------
    m, st = parse([b"V15C"])
    check("V15 volume", decode_queue(m, 0), [note(C4, amp=15), ("END",)])

    # --- R rest = amp 0 --------------------------------------------------------
    m, st = parse([b"CR4C"])
    check("rest R4", decode_queue(m, 0),
          [note(C4), ("NOTE", 0, 0, mml_ref.note_frames(120, 4)), note(C4), ("END",)])

    # --- N note number ---------------------------------------------------------
    # 🔴 `N n` IS ONE-BASED: N40 is pt_period[40], not [39]. This line said
    # `note(39)` and AGREED WITH A TENANT THAT WAS A SEMITONE FLAT -- the host model
    # and the asm were generated from each other, so neither could catch it; only
    # the differential could (D-KWPLAY, evidence/playnote_probe.py, both refs).
    m, st = parse([b"N40N0"])
    check("N40 then N0(rest)", decode_queue(m, 0),
          [note(40), ("NOTE", 0, 0, 5), ("END",)])     # N0: 5 ticks (the VG-8020)
    m, st = parse([b"N96"])
    check("N96 reaches the 97th table entry", decode_queue(m, 0),
          [note(96), ("END",)])
    m, st = parse([b"N97"])
    check("N97 is out of range -> ERR 5", st, 5)

    # --- '&' is not MSX1 MML (VG-8020 raises ERR5) -> our tenant does too -------
    m, st = parse([b"C&C"])
    check("'&' tie unsupported -> ERR 5", st, 5)

    # --- S/M ride on the next note (the reference queues S at 0 B, M at 2 B, and M
    # only when its value changed); the vol byte is $80 | $40 (M) | $10 | the SHAPE,
    # written whole to the amplitude register and R13 (the VG-8020: R8 = $93 for S3,
    # evidence/psgenv_run2.out) -- the PSG keeps 5 bits, $13 ------------------
    m, st = parse([b"S3M1000C"])
    check("S3 M1000 C -> the note carries shape and period", decode_queue(m, 0),
          [("ENV", 3, 1000), ("NOTE", mml_ref.note_period(C4), 0x13,
           mml_ref.note_frames(120, 4)), ("END",)])
    m, st = parse([b"S0M1000CM1000C"])
    check("M named again with the same value sends nothing; every envelope note "
          "restarts the envelope", decode_queue(m, 0),
          [("ENV", 0, 1000), ("NOTE", mml_ref.note_period(C4), 0x10, mml_ref.note_frames(120, 4)),
           ("ENV", 0, None), ("NOTE", mml_ref.note_period(C4), 0x10, mml_ref.note_frames(120, 4)),
           ("END",)])
    m, st = parse([b"M255C"])
    check("M255 at the default sends nothing", decode_queue(m, 0), [note(C4), ("END",)])

    # --- three voices ----------------------------------------------------------
    m, st = parse([b"C", b"E", b"G"])
    check("three voices C/E/G status", st, 0)
    check("voice0 = C", decode_queue(m, 0), [note(C4), ("END",)])
    check("voice1 = E", decode_queue(m, 1), [note(E4), ("END",)])
    check("voice2 = G", decode_queue(m, 2), [note(G4), ("END",)])
    check("MUSICF = all three", m.mem[MUSICF] & 7, 7)

    # --- an unnamed voice (,E,): the VG-8020's PLAY starts ALL THREE (MUSICF 7 right
    # after `PLAY "C"`, evidence/plycnt_run.out) and the unnamed ones queue only their
    # end marker, where the voices sync (plycnt_run2.out: voices B / C PUT 1) ----------
    m, st = parse([None, b"E", None])
    check("PLAY ,E, : all three started", m.mem[MUSICF] & 7, 7)
    check("PLAY ,E, voice1 = E", decode_queue(m, 1), [note(E4), ("END",)])
    check("PLAY ,E, voices 0 / 2: the end marker only",
          (decode_queue(m, 0), decode_queue(m, 2)), ([("END",)], [("END",)]))
    check("PLAY ,E, started at once: PLYCNT nets 0", m.mem[PLYCNT], 0)
    m, st = parse([b""])
    check('PLAY "": a round of its own, only end markers (evidence/before_error.out)',
          (m.mem[MUSICF], m.mem[PLYCNT], [decode_queue(m, v) for v in range(3)]), (7, 0, [[("END",)]] * 3))

    # --- spaces ignored --------------------------------------------------------
    m, st = parse([b"C D E"])
    check("spaces ignored", decode_queue(m, 0),
          [note(C4), note(D4), note(E4), ("END",)])

    # --- error surface ---------------------------------------------------------
    m, st = parse([b"C?"])
    check("bad command '?' -> ERR 5", st, 5)
    m, st = parse([b"O9"])
    check("O9 out of range -> ERR 5", st, 5)
    m, st = parse([b"T10"])
    check("T10 (<32) -> ERR 5", st, 5)
    m, st = parse([b"C" * 40])           # 40 notes * 5 B = 200 > the 127 a ring holds
    check("a full ring -> PLAY_MORE (main waits a frame, D-PLAYQUEUE)", st, 0xFE)
    check("... with the 25 notes that fit queued", len(decode_queue(m, 0)), 25)

    # --- persistence across PLAY statements (D4-B) -----------------------------
    m = machine()
    gicini(m)

    def play_on(mach, s, voice=0):
        mach.poke(SRC, s)
        vcb = VCBA + voice * VCB_STRIDE
        mach.mem[vcb + VCX_VCXLEN] = len(s)
        mach.poke_w(vcb + VCX_VCXPTR, SRC)
        mach.mem[AUDIO_VMASK] = 1 << voice
        mach.mem[AUDIO_STATUS] = 0xEE
        before = mach.mem[QUETAB + voice * 6 + QD_PUT]
        mach.call("play_parse_tenant")
        return decode_queue(mach, voice, before)    # this PLAY's bytes (it appends)

    play_on(m, b"O6L8C")                  # sets octave 6, length 8
    q = play_on(m, b"C")                  # a bare C should reuse octave 6, length 8
    check("state persists: 2nd PLAY C uses O6 L8",
          q, [note(6 * 12 + 0 - 12, length=8), ("END",)])
    check("PLYCNT: the first PLAY started at once (0), the second waits behind it (1) "
          "-- the VG-8020's PLAY T32L1C:PLAY D reads 1 (evidence/plycnt_run.out)",
          m.mem[PLYCNT], 1)

    # D-PLAYBARER / D-PLAYRDOT (2026-11-05): a bare R is a QUARTER whatever L says, R.
    # is ERR 5; an explicit length takes L's place and its dots; N0 is 5 ticks.
    # Both references (evidence/playrate_dots2.out, playrate_rdot.out).
    q4 = mml_ref.note_frames(120, 4)
    rest = lambda fr: ("NOTE", 0, 0, fr)
    m, st = parse([b"L8RR"])
    check("bare R under L8 is a quarter", (st, decode_queue(m, 0)),
          (0, [rest(q4), rest(q4), ("END",)]))
    m, st = parse([b"L16R"])
    check("bare R under L16 is a quarter", decode_queue(m, 0), [rest(q4), ("END",)])
    m, st = parse([b"L8R16R4."])
    check("explicit R16 / R4. take their own length and dots", decode_queue(m, 0),
          [rest(mml_ref.note_frames(120, 16)), rest(mml_ref.note_frames(120, 4, 1)), ("END",)])
    m, st = parse([b"L8R."])
    check("R. is ERR 5", st, 5)
    m, st = parse([b"L8N0"])
    check("N0 is 5 ticks whatever L says (the VG-8020, evidence/playq_run6.out)",
          decode_queue(m, 0), [rest(5), ("END",)])
    m, st = parse([b"T255L64CR64"])
    check("the 5-frame floor: T255 L64 note and R64", decode_queue(m, 0)[1:],
          [rest(5), ("END",)])
    check("the 5-frame floor reaches the queue", decode_queue(m, 0)[0][3], 5)

    # D-PLAYPHASE (2026-11-05): pt_getframes' tempo*length became a shift-and-add
    # multiply (it was `tempo` repeated adds). Every tempo x length, 0-2 dots,
    # against the oracle -- the multiply is the part a sweep of a few notes misses.
    mf = Machine(SUB_ROM, SUB_SYM, rom_base=0x0000)
    bad = []
    for tempo in range(32, 256):
        for length in range(1, 65):
            for dots in range(3):
                cpu = mf.call("pt_getframes", d=tempo, e=length, c=dots, b=0x5A)
                want = mml_ref.note_frames(tempo, length, dots)
                if cpu.hl != want or cpu.b != 0x5A or cpu.f & 1:   # CF set reads as an error
                    bad.append((tempo, length, dots, cpu.hl, want, cpu.b))
    check("pt_getframes: every tempo 32..255 x length 1..64 x 0..2 dots (B kept, CF clear)",
          bad[:3], [])

    print("\n" + (f"{fails} FAILED" if fails else
                  "ALL PASS — the MML parser tenant builds the queues correctly"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(run())
