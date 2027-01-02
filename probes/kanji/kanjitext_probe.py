#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""kanjitext_probe.py -- the text screen of CALL KANJI: what stands on it after typed lines, printed characters, scrolls and edits.

    python3 probes/kanji/kanjitext_probe.py MACHINE...           # the answers of the first machine, and of the others where they differ
    python3 probes/kanji/kanjitext_probe.py --check MACHINE...   # against the recorded answers, evidence/kanjitext_probe.out
    python3 probes/kanji/kanjitext_probe.py --speed MACHINE...   # seconds for forty times the same print, scroll or clear

A case is a list of typed pieces. Its answer: the VDP's registers 0-2 and 5-9, LINL40, LINL32, LINLEN and CRTCNT, the cursor's place, the palette, and for each row that is
not empty its text (from the hidden part of the video memory; the letters of an ordinary text screen from its name table), LINTTB's word that it goes on in the next row (+),
and which of its cells have something in them (a hexadecimal number, the first cell is the highest bit). No picture of a letter is kept.
CLEAN-ROOM: typed lines go in; read back are the VDP's registers, the work area's published cells and the video memory.
"""
import concurrent.futures, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(ROOT, "evidence", "kanjitext_probe.out")
K, UP, RIGHT, DEL, BS, INS = "CALL KANJI0\r", "\x1e", "\x1c", "\x7f", "\x08", "\x12"
P = 'A$=CHR$(136)+CHR$(159):PRINT "PRINT ";CHR$(34);"A";A$;"B";A$;"C"\r'
Q = 'A$=CHR$(136)+CHR$(159):PRINT A$;"AB";A$\r'
A = 'A$=CHR$(136)+CHR$(159)+CHR$(147)+CHR$(250)\r'
B = A.rstrip("\r") + ":B$=CHR$(150)+CHR$(123):C$=CHR$(136)+CHR$(159)\r"
RED = "CALL PALETTE(4,7,0,0)\r"


def pr(*t):
    return [f"PRINT {x}\r" for x in t]


def fit(n, more, *keys):
    """A line 10 with n letters and then more, at the top of the screen, and what is typed from its first column on."""
    return [K, "A$=CHR$(136)+CHR$(159)" + ':PRINT CHR$(12);"10 ' + "A" * n + '";' + more + "\r"] + list(keys)


def ext(calls):
    """A program that calls EXTBIO with A, DE, HL, BC and prints what comes back."""
    r = ["NEW\r"]
    for i, (a, de, hl, bc) in enumerate(calls):
        c = [0x3E, a, 0x11, de & 255, de >> 8, 0x21, hl & 255, hl >> 8, 0x01, bc & 255, bc >> 8, 0xCD, 0xCA, 0xFF, 0x32, 0, 0xD1, 0x22, 2, 0xD1, 0xED, 0x43, 4, 0xD1, 0xED, 0x53, 6, 0xD1, 0xC9]
        r.append(f"{100 + i} DATA {bytes(c).hex()}\r")
    return r + ["10 CLEAR 200,&HD000:DEFUSR=&HD000:PRINT CHR$(12);\r",
                f'20 FOR K=1 TO {len(calls)}:READ A$:FOR I=0 TO 28:POKE &HD000+I,VAL("&H"+MID$(A$,I*2+1,2)):NEXT\r',
                '30 X=USR(0):FOR I=0 TO 7:IF I<>1 THEN PRINT HEX$(PEEK(&HD100+I));" ";\r', "40 NEXT:PRINT:NEXT\r", "RUN\r"] + [""] * 4


GET = (0xEE, 0x1100, 0x3322, 0x5544)


def put(a):
    return (a, 0x1101, 0x3322, 0x5544)


CASES = {
    "CLS and WIDTH 20": [K, "CLS\r", "WIDTH 20\r"], "CALL CLS": [K, "PRINT 3+4\r", "CALL CLS\r", "PRINT 5+2\r"], "a kanji in a line": [K, 'A$=CHR$(136)+CHR$(159):PRINT "PRINT ";CHR$(34);A$;"B";A$\r', UP * 2, RIGHT * 9, "X"],
    "thirty lines": [K, "FOR I=1 TO 30:PRINT I:NEXT\r"],
    "DEL on a kanji": [K, P, UP * 2, RIGHT * 8, DEL], "DEL on its second half": [K, P, UP * 2, RIGHT * 9, DEL], "BS behind it": [K, P, UP * 2, RIGHT * 10, BS], "INS before it": [K, P, UP * 2, RIGHT * 8, INS, "XY"],
    "a letter on its second half": [K, P, UP * 2, RIGHT * 9, "X"], "a letter on its first half": [K, P, UP * 2, RIGHT * 8, "X"],
    "a kanji that does not fit, and Enter": [K, 'A$=CHR$(136)+CHR$(159):PRINT "10 ' + "A" * 28 + '";A$;"B"\r', UP * 3, "\r", "LIST\r", "PRINT PEEK(&H8005);LEN(A$)\r"],
    "CLS of the BIOS": [K, "DEFUSR=&HC3:POKE&HF3DE,0:A=USR(0)\r", "PRINT 3\r"], "KANJI3, WIDTH 80": ["CALL KANJI3\r", "WIDTH 80\r", "FOR I=1 TO 30:PRINT I;STRING$(60,65):NEXT\r"] + [""] * 9,
    "COLOR": ["CALL KANJI1\r", "COLOR 1,11,8\r", P, "PRINT 4\r"], "WIDTH 26": [K, "WIDTH 26\r", Q, "PRINT STRING$(30,66)\r"], "KANJI1, WIDTH 31": ["CALL KANJI1\r", "WIDTH 31\r", Q, "PRINT STRING$(35,66)\r"],
    "SCREEN 1": ["SCREEN 1\r", K, Q, "PRINT STRING$(35,66)\r"], "SCREEN 1, KANJI1, COLOR": ["SCREEN 1\r", "CALL KANJI1\r", "COLOR 1,11,8\r", Q], "through SCREEN 5": [K, "WIDTH 64\r", Q, "SCREEN 5:SCREEN 0\r", Q],
    "KEY OFF and ON": ["CALL KANJI1\r", "WIDTH 40\r", "KEY OFF\r", "FOR I=1 TO 15:PRINT I:NEXT\r", "KEY ON\r"], "KANJI2": ["CALL KANJI2\r", Q, "FOR I=1 TO 30:PRINT I:NEXT\r", "", ""], "ANK": [K, Q, "CALL ANK\r", "PRINT 5\r"],
    "to SCREEN 1": [K, "SCREEN 1\r", "WIDTH 32\r", Q], "ESC L and M": [K, Q, 'PRINT CHR$(27)+"L"\r', 'PRINT CHR$(27)+"M"\r'], "LOCATE, TAB, commas": [K, "LOCATE 5,5:PRINT CSRLIN;POS(0)\r", 'PRINT TAB(20)"A","B"\r'],
    "KEY 1, WIDTH 70": ["CALL KANJI3\r", "WIDTH 70\r", 'KEY 1,"abcdefghijklmno"\r'], "KEY 1, WIDTH 26": [K, "WIDTH 26\r", 'KEY 1,"abcdefghijklmno"\r'],
    **{f"SCREEN 1:WIDTH {w}, KANJI{k}": [f"SCREEN 1:WIDTH {w}\r", f"CALL KANJI{k}\r"] for k, w in ((0, 20), (0, 32), (1, 20), (1, 26), (1, 28), (1, 30), (1, 31), (1, 32), (3, 29), (3, 32))},
    **{f"WIDTH {w}, KANJI{k}": [f"WIDTH {w}\r", f"CALL KANJI{k}\r"] for k, w in ((0, 20), (1, 20), (1, 37), (2, 30), (3, 41), (0, 50), (1, 70))},
    "PALETTE": [K, RED], "PALETTE, COLOR": [K, RED, "COLOR\r"], "PALETTE, COLOR=NEW": [K, RED, "COLOR=NEW\r"], "PALETTE, COLOR=RESTORE": [K, RED, "COLOR=RESTORE\r"], "PALETTE, PALETTE": [K, RED, "CALL PALETTE\r"], "PALETTE, SCREEN 0": [K, RED, "SCREEN 0\r"],
    "PALETTE, SCREEN 5:SCREEN 0": [K, RED, "SCREEN 5:SCREEN 0\r"], "PALETTE, ANK": [K, RED, "CALL ANK\r"], "PALETTE, KANJI1": [K, RED, "CALL KANJI1\r"], "COLOR=(...), KANJI0": ["COLOR=(4,7,0,0)\r", K], "COLOR=(...), KANJI0, ANK": ["COLOR=(4,7,0,0)\r", K, "CALL ANK\r"],
    "COLOR=(...)": [K, "COLOR=(4,7,0,0)\r"], "PALETTE of 8": [K, "CALL PALETTE(4,8,0,0)\r"], "PALETTE of two": [K, "CALL PALETTE(4,7)\r"], "SCREEN 1, PALETTE": [K, "SCREEN 1\r", RED], "PALETTE(4,7,1,2)": [K, "CALL PALETTE(4,7,1,2)\r"], "PALETTE without KANJI": ["CALL PALETTE(4,7,1,2)\r"],
    "INPUT": [K, A, '10 INPUT"N";B$:PRINT B$;LEN(B$)\r', "RUN\r", "HELLO\r"], "LINE INPUT": [K, A, "10 LINE INPUT B$:PRINT B$+A$\r", "RUN\r", '"X, Y\r'],
    "TAB, BS, ESC D": [K, A] + pr('"AB"+CHR$(9)+"C"+CHR$(8)+CHR$(8)+"D"', '"ABC"+CHR$(27)+"D"+CHR$(27)+"D"+"X"'), "ESC Y and A": [K, A] + pr('CHR$(27)+"Y"+CHR$(36)+CHR$(42)+A$+CHR$(27)+"A"+"UP"'),
    "ESC K on a second half": [K, A] + pr('A$+A$+CHR$(27)+"D"+CHR$(27)+"D"+CHR$(27)+"D"+CHR$(27)+"K"'), "a first byte alone": [K, A] + pr('"12"+CHR$(136)+"3"', "CHR$(136)", '"A"'),
    "CHR$(1), 255, 160": [K, A] + pr('CHR$(1)+"A"+CHR$(1)+"B"+CHR$(255)+CHR$(160)+"Z"'), "136 and 127, 136 and 253": [K, A] + pr('CHR$(136)+CHR$(127)+CHR$(136)+CHR$(253)+"Z"'),
    "INS over the end of a row": [K, "PRINT 123456789012345678901234567890\r", UP * 3, RIGHT * 6, INS, "ABCDEFGH"], "DEL in two rows": [K, "PRINT 1234567890123456789012345678901\r", UP * 3, RIGHT * 6, DEL * 3],
    "CTRL+E on a second half": [K, A] + pr("A$;A$") + [UP * 2, RIGHT * 3, "\x05"], "CTRL+N": [K, A] + pr("A$;A$") + [UP * 2, RIGHT * 3, "\x0e"], "HOME": [K, A, "ABC\x0b"], "SHIFT and HOME": [K, A, "ABC\x0c"], "CTRL+U": [K, A, "\x15ABC", "\x15"],
    "the cursor off and on": [K, A, "10 LOCATE 3,3,0:FOR I=1 TO 500:NEXT:LOCATE 8,8,1\r", "RUN\r", "", ""], "DEL in KANJI2": ["CALL KANJI2\r", A] + pr('A$;A$;"ABC"') + [UP * 2, RIGHT * 2, DEL], "KANJI3, COLOR": ["CALL KANJI3\r", A, "COLOR 15,1,1\r"] + pr('A$;"ABC";A$;"DEF"'),
    "every second byte that is none": [K, '10 PRINT CHR$(12);:FOR T=32 TO 255:IF T=127 THEN PRINT "<";CHR$(136);CHR$(T);">";ELSE IF T<64 OR T>251 OR T=128 THEN PRINT CHR$(136);CHR$(T);"/";\r', "20 NEXT:PRINT\r", "RUN\r", "", "", "", ""],
    "control characters behind a first byte": [K, '10 PRINT CHR$(12);"AB";CHR$(136);CHR$(13);"C";CHR$(159);CHR$(136);CHR$(27);"K";CHR$(159);"D"\r', "RUN\r"],
    "CLS of the BIOS, carry set": [K, "10 CLEAR 200,&HCFFF:FOR I=0 TO 5:READ A:POKE &HD000+I,A:NEXT\r", "20 DATA 175,55,205,195,0,201\r", '30 DEFUSR=&HD000:PRINT "AB":A=USR(0):PRINT "C"\r', "RUN\r"],
    "PRINT over two halves": [K, B, 'PRINT CHR$(12);LEFT$(A$,2);B$;"|"+CHR$(11)+CHR$(28)+C$\r'], "PRINT over one half": [K, B, 'PRINT CHR$(12);"AB";A$;"CD";STRING$(4,29);"X"\r'],
    "a kanji typed over two halves": [K, B, 'PRINT CHR$(12);"AB";A$;"CD"\r', UP * 2 + RIGHT * 3, "\x88\x9f"], "a letter typed in the free cell": fit(28, 'A$;"BC"', UP * 3, RIGHT * 31, "X"),
    "a kanji typed in the free cell": fit(28, 'A$;"BC"', UP * 3, RIGHT * 31, "\x88\x9f"), "DEL on the free cell": fit(28, 'A$;"BC"', UP * 3, RIGHT * 31, DEL), "BS on the free cell": fit(28, 'A$;"BC"', UP * 3, RIGHT * 31, BS),
    "INS on the free cell": fit(28, 'A$;"BC"', UP * 3, RIGHT * 31, INS, "X"), "BS behind the free cell": fit(28, 'A$;"BC"', UP * 2, BS), "BS twice behind it, Enter, LIST": fit(28, 'A$;"BC"', UP * 2, BS * 2, "\r", "LIST\r"),
    "DEL makes the kanji fit": fit(28, 'A$;"BC"', UP * 3, RIGHT * 5, DEL), "DEL of the last letter before it": fit(29, 'A$;"BC"', UP * 3, RIGHT * 31, DEL), "INS, it does not fit any more": fit(27, 'A$;"BC"', UP * 3, RIGHT * 5, INS, "X"),
    "DEL in three rows": fit(28, 'A$;STRING$(29,66);A$;"C"', UP * 4, RIGHT * 5, DEL), "INS in three rows": fit(27, 'A$;STRING$(29,66);A$;"C"', UP * 4, RIGHT * 5, INS, "VWXYZ"),
    "DEL in a line of kanji": fit(6, "STRING$(2,65)" + ";A$" * 18, UP * 3, RIGHT * 3, DEL * 5), "INS in a line of kanji": fit(1, "STRING$(2,65)" + ";A$" * 18, UP * 3, RIGHT * 3, INS, "VWXYZ"),
    "INS on a second half": fit(3, 'A$;"BC"', UP * 2, RIGHT * 7, INS, "X"), "INS of a kanji on a second half": fit(3, 'A$;"BC"', UP * 2, RIGHT * 7, INS, "\x88\x9f"), "INS of a kanji in the last column": fit(27, '"BC"', UP * 3, RIGHT * 31, INS, "\x88\x9f"),
    "INS of a kanji before the last column": fit(27, '"BC"', UP * 3, RIGHT * 30, INS, "\x88\x9f"), "INS, the last row is full": fit(28, "A$;STRING$(30,66)", UP * 4, RIGHT * 5, INS, "\x88\x9f"),
    "INS on the bottom row": [K, 'PRINT CHR$(12);STRING$(9,10);"10 ' + "A" * 28 + 'B"\r', UP * 3, RIGHT * 3, INS, "\x88\x9f"],
    **{f"extended BIOS, KANJI{k}": [f"CALL KANJI{k}\r"] + ext([GET]) for k in range(4)}, "extended BIOS without KANJI": ext([put(2), GET]), "extended BIOS after ANK": ["CALL KANJI2\r", "CALL ANK\r"] + ext([GET]),
    **{f"extended BIOS, set {a}": [K] + ext([put(a), GET]) for a in (0, 1, 2, 3, 4, 5, 255)}, "extended BIOS, set 3 after ANK": [K, "CALL ANK\r"] + ext([put(3), GET]), "extended BIOS from SCREEN 5": [K, "SCREEN 5\r"] + ext([GET, put(2), GET]),
    "extended BIOS after CLEAR": ["CALL KANJI1\r", "CLEAR\r"] + ext([GET]), "extended BIOS, other functions": [K] + ext([(0xEE, 0x1102, 1, 2), (0xEE, 0x1103, 1, 2), (0xEE, 0x11FF, 1, 2)]),
}
SPEED = {"letters": 'FOR I=1 TO 40:LOCATE 0,0:PRINT "ABCDEFGHIJKLMNOPQRST";:NEXT', "kanji": 'FOR I=1 TO 40:LOCATE 0,0:PRINT A$;:NEXT', "scroll": "LOCATE 0,11:FOR I=1 TO 40:PRINT:NEXT", "clear": "FOR I=1 TO 20:PRINT CHR$(12);:NEXT"}
TCL = r"""
set save_settings_on_exit false
set throttle off
set ::f [open {%s} w]; set ::i 0
# a kanji's bytes go into the key buffer in the middle of a picture: while the interrupt scans the keys they would be taken for keys
proc keys {s} { set l [machine_info VDP_line_in_frame]
  if {[regexp {[^\x01-\x7f]} $s] && ($l < 30 || $l > 180)} { after time 0.0005 [list keys $s] } else { __key $s } }
proc go {k} { set c [lindex $::c $::i]
  if {$k >= [llength $c]} { after time 0.8 done; return }
  set s {}; foreach b [lindex $c $k] { append s [format %%c $b] }; if {[string length $s]} { keys $s }; after time 1.2 "go [expr {$k + 1}]" }
proc hex {d a n} { binary scan [debug read_block $d $a $n] H* h; return $h }
proc done {} { set n [debug size {physical VRAM}]; set v [open "%s$::i" wb]; fconfigure $v -translation binary; puts -nonewline $v [debug read_block {physical VRAM} 0 $n]; close $v
  set p -; catch { set p [hex {VDP palette} 0 32] }
  puts $::f "R[hex {VDP regs} 0 [debug size {VDP regs}]] [hex memory 0xF3AE 4] [hex memory 0xF3DC 2] [hex memory 0xFBB2 24] $p"; flush $::f
  incr ::i; if {$::i >= [llength $::c]} { puts $::f "@@END"; close $::f; exit }; reload %s {after time 0.2 {go 0}} }
after time %d {__key "\r"}
after time %d {__key "SCREEN0:WIDTH40\r"}
after time %d {savestate %s; go 0}
"""


def pieces(case):
    r = []
    for s in case:
        b = s.encode("latin-1")
        r += [b[i:i + 36] for i in range(0, max(len(b), 1), 36)]
    return r


def look(ours, cw, regs, linl, csr, tab, pal, v):
    """The answer of one case, as text; cw: the dots of a cell."""
    r = bytes.fromhex(regs)
    w40, w32, w, rows = bytes.fromhex(linl)
    if len(r) > 9:
        r = r[:9] + bytes([r[9] & 0xFD]) + r[10:]        # 50 or 60 Hz is the country's
    y, x = bytes.fromhex(csr)
    go_on = bytes.fromhex(tab)
    head = f"R0-2 {r[0]:02X} {r[1] & 0x7F:02X} {r[2]:02X}, R5-9 {' '.join('%02X' % q for q in r[5:10])}, length {w40} {w32} {w}, {rows} rows, cursor {x},{y}, palette {'standard' if pal == STANDARD else pal}"
    seven, inter = r[0] & 0x0E == 0x0A, r[9] & 0x0C == 0x0C if len(r) > 9 else False
    if r[0] & 0x0E not in (6, 0x0A):                    # an ordinary text screen
        text, cells = [v[k * 40:k * 40 + w] for k in range(rows)], None
    else:
        if seven:
            v = bytes(q for p in range(65536) for q in (v[p], v[p + 65536]))
        line = 256 if seven else 128
        page = 256 * line
        # zerobas has a line for each row, from the picture's line 232 on; the references 40 or 80 bytes for each, from 212 on
        base, step = (232, line) if ours else (212, 80 if seven else 40)
        text = [bytes(v[(((r[23] + base) & 255) * line + k * step + j) % page] for j in range(w)) for k in range(rows)]
        most = (64 if cw == 8 else 80) if seven else (32 if cw == 8 else 40)
        left = (most - w + 1) // 2 * cw
        h, cells = (8 if inter else 16), []
        for k in range(rows):
            m = 0
            for c in range(w):
                seen = set()                    # a cell is 3 or 4 bytes of two dots
                for q in ((0, 1) if inter else (0,)):
                    for yy in range(k * h, k * h + h):
                        b = q * page + ((yy + r[23]) & 255) * line + (left + c * cw) // 2
                        seen.update(v[b:b + cw // 2])
                m = m * 2 + (len(seen) > 1 or any(q >> 4 != q & 15 for q in seen))
            cells.append(m)
    out = [head]
    for k in range(rows):
        t = text[k] if text else b""
        if k == rows - 1 and cells is not None:
            t = b"(keys)"                                # not in the references' hidden text
        t = t.replace(b"\xff", b"\0").rstrip(b" \0").replace(b"\0", b" ")
        t = b"Ok" + t[2:] if t.startswith(b"ZB") else t
        if t or cells and cells[k]:
            s = "".join(chr(q) if 32 <= q < 127 and q != 92 else f"\\{q:02X}" for q in t)
            out.append(f"{k + 1:2d}{'+' if not go_on[k] and k < rows - 1 else ' '} {s}" + (f"   [{cells[k]:X}]" if cells else ""))
    return out


# Ours by choice. A first byte that gets no second one stays unseen in the references' text, without the cursor moving; ours keeps nothing.
# Shift-JIS 8880 is no character: the references show what their font ROM happens to have at that number, ours two empty cells.
OWN = {"a first byte alone": (" 7  \\88   [0]", None), "every second byte that is none": (" 4  />\\88\\80/\\88\\FC/\\88\\FD/\\88\\FE/\\88 /   [FF248000]", " 4  />\\88\\80/\\88\\FC/\\88\\FD/\\88\\FE/\\88 /   [CF248000]")}
STANDARD = "0000000011063307170127035101270671017303610664061104650255057707"


def part(job):
    machine, names = job
    td = tempfile.mkdtemp(prefix="kanjitext_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    t = 13 if machine.startswith("Pana") else 6
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\n")
        for n in names:
            f.write("lappend ::c {" + " ".join("{" + " ".join(map(str, k)) + "}" for k in pieces(CASES[n])) + "}\n")
        f.write(TCL % (out, os.path.join(td, "v"), st, t, t + 3, t + 5, st))
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none", "-script", script], out, 300)
    got = []
    for i, (n, row) in enumerate(zip(names, [x for x in text.split("\n") if x.startswith("R")])):
        with open(os.path.join(td, f"v{i}"), "rb") as f:
            v = f.read()
        mode = [c for c in CASES[n] if c.startswith("CALL KANJI")]
        six = mode and mode[-1][10] in "13" or n in ("extended BIOS, set 2", "extended BIOS, set 4", "extended BIOS from SCREEN 5")
        got.append((n, look("zerobas" in machine or "C-BIOS" in machine, 6 if six else 8, *row[1:].split(), v)))
    return got


def answers(machines):
    names, n = list(CASES), 4
    jobs = [(m, names[i::n]) for m in machines for i in range(n)]
    with concurrent.futures.ProcessPoolExecutor(int(os.environ.get("KANJITEXT_JOBS", "6"))) as ex:
        res = list(ex.map(part, jobs))
    return {m: {k: v for (mm, _), g in zip(jobs, res) if mm == m for k, v in g} for m in machines}


def recorded():
    d, name = {}, None
    for line in open(OUT):
        if line.startswith("== "):
            break
        if line.startswith("## "):
            name = line[3:].rstrip("\n"); d[name] = []
        elif name and line.strip():
            d[name].append(line.rstrip("\n"))
    return d


STCL = r"""
set save_settings_on_exit false
set throttle off
set ::f [open {%s} w]; set ::i 0
proc go {k} { set c [lindex $::c $::i]
  if {$k >= [llength $c]} { return }
  set s {}; foreach b [lindex $c $k] { append s [format %%c $b] }; __key $s; after time 1.2 "go [expr {$k + 1}]" }
proc fin {} { puts $::f "R[format %%.2f [expr {[machine_info time] - $::t}]]"; flush $::f; incr ::i
  if {$::i >= [llength $::c]} { puts $::f "@@END"; close $::f; exit }; reload %s {arm; after time 0.2 {go 0}} }
proc arm {} { set ::t 0
  debug set_watchpoint write_mem 0xCFFF {} { if {$::wp_last_value == 1} { set ::t [machine_info time] } elseif {$::wp_last_value == 2 && $::t} { after time 0.01 fin } } }
after time %d {__key "\r"}
after time %d {__key "SCREEN0:WIDTH40\r"}
after time %d {savestate %s; arm; go 0}
"""


def speed(machine):
    td = tempfile.mkdtemp(prefix="kanjitext_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    t = 13 if machine.startswith("Pana") else 6
    keys = [(m, n) for m in (0, 1, 3) for n in SPEED]
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\n")
        for m, n in keys:
            c = pieces([f"CALL KANJI{m}\r", '10 A$="":FOR I=1 TO 10:A$=A$+CHR$(136)+CHR$(159):NEXT\r', f"20 POKE &HCFFF,1:{SPEED[n]}:POKE &HCFFF,2\r", "RUN\r"])
            f.write("lappend ::c {" + " ".join("{" + " ".join(map(str, k)) + "}" for k in c) + "}\n")
        f.write(STCL % (out, st, t, t + 3, t + 5, st))
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none", "-script", script], out, 300)
    return dict(zip(keys, [x[1:] for x in text.split("\n") if x.startswith("R")]))


def main():
    how = sys.argv[1] if sys.argv[1:2] and sys.argv[1].startswith("--") else ""
    machines = [a for a in sys.argv[1:] if a != how]
    if how == "--speed":
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            res = list(ex.map(speed, machines))
        print("== seconds: " + ", ".join(machines))
        for k in res[0]:
            print(f"KANJI{k[0]} {k[1]:8s}" + "".join(f"{r.get(k, '-'):>8s}" for r in res))
        return 0
    got, bad = answers(machines), 0
    if how == "--check":
        want = recorded()
        for m in machines:
            n = 0
            for name in CASES:
                g, w = got[m].get(name, ["no answer"]), want.get(name, ["not recorded"])
                if name in OWN:
                    w = [y for y in (OWN[name][1] if x == OWN[name][0] else x for x in w) if y]
                if g != w:
                    n += 1
                    print(f"DIFFERS {m}: {name}")
                    for a in w:
                        print("    recorded " + a if a not in g else "           . " + a)
                    for a in g:
                        if a not in w:
                            print("    now      " + a)
            print(f"{'FAIL' if n else 'PASS'} {m}: {len(CASES) - n} of {len(CASES)} cases as recorded")
            bad += n
        return 1 if bad else 0
    print("# command: python3 probes/kanji/kanjitext_probe.py " + " ".join(machines))
    print("# " + machines[0] + "'s answers; those of the others where they differ")
    for name in CASES:
        print("## " + name)
        first = got[machines[0]].get(name, ["no answer"])
        print("\n".join(first))
        for m in machines[1:]:
            if got[m].get(name) != first:
                bad += 1
                print(f"-- {m}\n" + "\n".join("-- " + x for x in got[m].get(name, ["no answer"])))
    print(f"== {len(CASES)} cases, {bad} answers of another machine differ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
