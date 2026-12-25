#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Build the small BASIC: one ROM at $4000 with what a loader program uses, build/loader.rom.

It is made from the sources of the full BASIC (basic/ and sub/, with their build switches applied) and has
no source of its own except loader/pieces.asm. Starting at `init`, every routine that is called, jumped to,
named in a table or fallen into is taken along, except the entry points in LEFT_OUT: those give error 2.

  - A call from one of the two ROMs to the other becomes a direct call.
  - A routine in loader/pieces.asm replaces the one of the same name.
  - A routine that is only a jump disappears, `call X / ret` is `jp X`, and a jump to the next line goes.
  - `ld a,<error> / jp raise_error` is there once for each error, and of two equal routines there is one.
  - Code behind a jump without a label of its own is left out: only its address counts, in the full ROM.
  - The number of a routine in the second ROM becomes its address.
  - The labels at_XXXX in loader/pieces.asm go to that address; small routines fill the gap before it.
  - A test in the sources that a table must stay within a 256-byte page is made again on the result.

build/loader-c-bios.rom is the C-BIOS MSX1 image without a BASIC with this ROM in its page 1.

With --prompt it has a prompt too: typed and stored lines, LIST, DELETE and CONT. That is more than 16 KB, so routines go
into the filler (runs of $00 or $FF) below $4000 that C-BIOS's four MSX1 variants have in common, the prompt's own first. It is
one image for each variant: build/prompt-c-bios.rom, and _br, _eu and _jp.

    python3 tools/loader_rom.py [--prompt]     # after `make machines`, which builds the images it reads
"""
from __future__ import annotations

import collections
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASMO = os.environ.get("PASMO", "pasmo")
PASMOFLAGS = os.environ.get("PASMOFLAGS", "").split()
BASE, END = 0x4000, 0x8000
# C-BIOS without a BASIC. The routines used from it are at the same address in its four MSX1 variants.
# They are assembled here with WITH_BASIC set (cbios/src/main.asm): no line for each ROM that starts.
IMAGE = "build/cbios_with_basic_eu.rom"
IMAGE_LST = "build/cbios_with_basic_eu.lst"
# The images the small BASIC with a prompt goes into, and the shortest run of filler there that is worth using.
VARIANTS = ("", "_br", "_eu", "_jp")
VARIANT = "build/cbios_with_basic%s.rom"
SHORTEST = 100
IND = " " * 16

TOPS = {"m": ("cbios/src/main_msx1_eu_basic.asm", "build/zerobas-main-eu.sym"),
        "s": ("sub/sub.asm", "build/sub.sym")}

# Statements, functions and clauses that are not in the small BASIC: error 2.
LEFT_OUT = set("""
ex_auto ex_base_assign ex_circle ex_cont ex_deffn ex_delete ex_draw ex_dsko ex_erase ex_field
ex_get ex_input ex_interval ex_kill ex_lfiles ex_line ex_list ex_llist ex_lprint ex_lset ex_mid_stmt
ex_motor ex_name ex_open ex_paint ex_play ex_preset ex_print_using ex_pset ex_put ex_renum ex_rset ex_sound
ex_sprite ex_strig_stmt ex_time_assign ex_troff ex_tron
ex_on_interval ex_on_key ex_on_sprite ex_on_strig exp_spc exp_tab
op_pow op_power ev_dskf_body ev_f_base ev_f_csrlin ev_f_instr ev_f_play ev_f_point ev_f_sprite ev_f_varptr
ev_ff_cvd ev_ff_cvi ev_ff_cvs ev_ff_eof ev_ff_fpos ev_ff_loc ev_ff_lof ev_ff_pad ev_ff_posany
ev_ff_varptrch ev_fn evmc_cdbl evmc_cint evmc_csng evmc_exp evmc_fix evmc_log evmc_sqr evmc_total
str_dski str_fn_bin str_fn_oct str_mkd str_mki str_mks
dr_draw gr_circle gr_line pch_grp pe_tenant pl_play pl_syntax
sh_mid_store tk_loop
""".split())

# With a prompt these are in it, and the parts of the line store that only RENUM and AUTO use are not.
PROMPT_IN = set("tk_loop ex_list ex_cont ex_delete ".split())
PROMPT_OUT = set("le_renum le_auto ".split())

# Both ROMs have a routine of this name for the same job, written differently: the main ROM's is taken.
ONE_JOB = {"pchar", "print_string", "div10", "ln_div_entry", "is_letter"}

# Work the small BASIC does not do: a call to one of these is left out.
NO_CALL = set("show_title lpt_flush try_sub_slot ".split())

# Lines taken out of a routine, as a run of lines.
CUT = {
    "tk_end": [("inc de", "ld (de),a", "inc de", "ld (de),a", "dec de", "dec de")],     # for a typed line
    "dt_lp": [("ld (DT_TOK),hl", "xor a", "ld (DT_TOKN),a", "ld (DT_TOKN+1),a")],   # the window of the second ROM
}
# The devices of cartridges (basic/extdev.asm) are not in the small BASIC: these runs go wherever they stand.
CUT_ANYWHERE = [
    ("call blk_ext", "ld a,2", "jp c,ext_call"),
    ("ld a,6", "call blk_ext", "jr c,pch_ext"),
    ("ld b,a", "call blk_ext", "jp c,ext_in"),
    ("ld a,(DISK_FCB_DRV)", "cp EXT_DRV", "jp nc,ext_open"),
    ("ld a,(DISK_FCB_DRV)", "cp EXT_DRV", "jr nc,msf_back"),
    ("ld a,(DISK_FCB_DRV)", "cp EXT_DRV", "ret nc"),
]
# `ld de,X / ret` tells the main ROM to go on at X; here the routine goes there itself.
CONTINUES = {"sub/loadsave.asm", "sub/filestmt.asm"}
CONTINUES_NOT = {"ls_exec", "ls_pop_exec"}       # also reached through a real call
# A table that must not cross a 256-byte page, and where it goes.
TABLES = {"stmt_table": 0x4300}

LABEL = re.compile(r"^([A-Za-z_]\w*)\s*:\s*(.*)$")
EQU = re.compile(r"^\s*([A-Za-z_]\w*)\s*:?\s+equ\s+(.*)$", re.I)
IDENT = re.compile(r"(?<![\w$'\"])([A-Za-z_]\w*)")
NOT_NAMES = set("""a b c d e f h l i r af bc de hl ix iy ixh ixl iyh iyl sp nz z nc po pe p m high low db dw ds defb
defw defs if endif and or xor not shl shr mod adc add bit call ccf cp cpd cpdr cpi cpir cpl daa dec di djnz ei ex
exx halt im in inc ind indr ini inir jp jr ld ldd lddr ldi ldir neg nop otdr otir out outd outi pop push res ret
reti retn rl rla rlc rlca rld rr rra rrc rrca rrd rst sbc scf set sla sll sra srl sub""".split())
DATA = re.compile(r"(db|dw|ds)\b", re.I)
LEAVES = re.compile(r"(ret|reti|retn|j[pr]\s+[^,]+)$", re.I)


def fail(why):
    sys.exit("loader_rom: " + why)


# --- reading the sources -------------------------------------------------------------------------------

def c_bios():
    """C-BIOS's four MSX1 variants, assembled for a machine with a BASIC."""
    jobs = []
    for v in VARIANTS:
        stem = "build/cbios_with_basic" + v
        with open(stem + ".asm", "w") as f:
            f.write(f'WITH_BASIC: equ 1\n{IND}include "main_msx1{v}.asm"\n')
        jobs.append((stem, subprocess.Popen([PASMO, *PASMOFLAGS, "-I", "cbios/src", "-I", "cbios/derived/asm", stem + ".asm",
                                             stem + ".rom", stem + ".lst"], stdout=subprocess.PIPE,
                                            stderr=subprocess.STDOUT, text=True)))
    for stem, p in jobs:
        out = p.communicate()[0]
        if p.returncode or os.path.getsize(stem + ".rom") < BASE:
            fail(f"{stem}.asm does not assemble\n{out[-500:]}")


def symbols(path):
    out = {}
    for ln in open(path):
        p = ln.split()
        if len(p) > 2 and p[1] == "EQU":
            out[p[0]] = int(p[2].rstrip("H"), 16)
    return out


def code_of(line):
    """The line without its comment; a `;` inside quotes stays."""
    quote, out = None, ""
    line = line.rstrip("\n")
    for i, c in enumerate(line):
        if quote:
            quote = None if c == quote else quote
        elif c == '"' or (c == "'" and line[i - 2:i].lower() != "af"):
            quote = c
        elif c == ";":
            break
        out += c
    return out.rstrip()


def evaluate(expr, sym):
    """An assembler expression as a number, or None when it needs the current address or an unknown name."""
    e = re.sub(r"\$([0-9A-Fa-f]+)\b", r"0x\1", expr)
    e = re.sub(r"\b([0-9][0-9A-Fa-f]*)[Hh]\b", r"0x\1", e)
    if "$" in e:
        return None
    e = re.sub(r"\bdefined\s+(\w+)", lambda m: str(int(m[1] in sym)), e, flags=re.I)
    e = re.sub(r"(?<![!<>=])=(?!=)", "==", e).replace("||", " or ").replace("&&", " and ")
    e = re.sub(r"!(?!=)|\bnot\b", " not ", e, flags=re.I)
    half = re.compile(r"\b(high|low)\s*(\w+|\((?:[^()]|\([^()]*\))*\))", re.I)
    while (m := half.search(e)):
        e = e[:m.start()] + (f"((({m[2]})>>8)&255)" if m[1].lower() == "high" else f"(({m[2]})&255)") + e[m.end():]
    unknown = []

    def value(m):
        w = m[0]
        if w in ("or", "and", "not") or w[0].isdigit():
            return w
        if w not in sym:
            unknown.append(w)
            return "0"
        return str(sym[w])
    e = re.sub(r"\b\w+\b", value, e)
    if unknown:
        return None
    return int(eval(re.sub(r"(?<!/)/(?!/)", "//", e), {"__builtins__": {}}))


class Rom:
    """One ROM's routines: the lines from a label to the next, with the build switches applied."""

    def __init__(self, top, symfile):
        self.sym = symbols(symfile)
        self.order, self.body, self.equ, self.file, self.guards = [], {}, {}, {}, {}
        self.cur = None
        self.read(top)
        addr = [self.sym.get(x) for x in self.order]
        if None in addr or addr != sorted(addr):
            fail(f"{top}: the routines read are not those of {symfile}; build again")

    def find(self, name, src):
        for d in (os.path.dirname(src), ".", "basic", "sub", "cbios/src", "cbios/derived/asm"):
            p = os.path.normpath(os.path.join(d, name))
            if os.path.exists(p):
                return p
        fail(f"no include {name} ({src})")

    def read(self, path):
        ours, on = not path.startswith("cbios"), []
        for ln in open(path, encoding="latin-1"):
            c = code_of(ln)
            t = c.strip()
            word = t.split(None, 1)
            key = word[0].lower() if word else ""
            if key == "if":
                v = evaluate(word[1], self.sym) if all(on) else 0
                if all(on) and v is not None and self.cur and re.search(r"\b(high|low)\b", word[1], re.I):
                    self.guards.setdefault(self.cur, []).append(word[1])
                on.append(bool(v))          # a test on the current address is not one on a switch: off
            elif key in ("ifdef", "ifndef"):
                on.append((word[1].strip() in self.sym) == (key == "ifdef"))
            elif key == "else":
                on[-1] = not on[-1]
            elif key == "endif":
                on.pop()
            elif not t or not all(on):
                continue
            elif key == "include":
                self.read(self.find(word[1].strip().strip('"'), path))
            elif (m := EQU.match(c)):
                self.equ.setdefault(m[1], m[2] if ours else "$%04X" % self.sym.get(m[1], 0))
            else:
                m = LABEL.match(c)
                if m:
                    self.cur = m[1] if ours else None
                    if ours:
                        self.order.append(m[1])
                        self.body[m[1]] = []
                        self.file[m[1]] = path
                    t = m[2]
                if t and self.cur and ours:
                    self.body[self.cur].append(re.sub(r"\s+", " ", t) if '"' not in t and "'" not in t else t)


def pieces(path):
    """loader/pieces.asm: (its pieces, which an empty line separates; {address: lines}; {label: its piece})."""
    parts, fixed, names, at, new = [], {}, {}, None, True
    for ln in open(path):
        t = code_of(ln).strip()
        new = new or not ln.strip()
        m = LABEL.match(t)
        if m:
            if m[1].startswith("at_"):
                at = int(m[1][3:], 16)
                fixed[at] = [m[1] + ":"]
            else:
                at = None
                if new:
                    parts.append([])
                    new = False
                parts[-1].append(m[1] + ":")
                names[m[1]] = len(parts) - 1
            t = m[2]
        if t:
            (parts[-1] if at is None else fixed[at]).append(IND + t)
    return parts, fixed, names


def tested(src, i):
    """Is a flag tested from line i on, before anything that sets one?"""
    while i < len(src) and re.match(r"(push|pop|ld) ", src[i]):
        i += 1
    return i < len(src) and bool(re.match(r"(jr|jp|call) n?[zc],|ret n?[zc]$", src[i]))


# --- choosing and joining --------------------------------------------------------------------------------

class Loader:
    def __init__(self, prompt=False):
        self.rom = {k: Rom(*v) for k, v in TOPS.items()}
        self.own, self.fixed, self.own_names = pieces("loader/pieces.asm")
        self.left_out, self.cut = LEFT_OUT, dict(CUT)
        if prompt:
            self.left_out = LEFT_OUT - PROMPT_IN | PROMPT_OUT
            del self.cut["tk_end"], self.own_names["repl"], self.own_names["repl_done"]
            more, _, names = pieces("loader/prompt.asm")
            self.own_names.update((n, i + len(self.own)) for n, i in names.items())
            self.own += more
        self.tenant = {}
        for ln in open("sub/sub.asm"):
            m = re.match(r"\s+jp\s+(\w+)\s*;.*?SUBROM_IDX_(\w+)", ln)
            if m:
                self.tenant[m[2]] = m[1]
        self.todo, self.done, self.left, self.consts = [], {}, set(), {}
        self.bios = symbols(IMAGE_LST)

    def ends(self, body):
        """Does nothing run on into what follows? `db $11` after code hides the next two bytes: it does."""
        if not body:
            return False
        if DATA.match(body[-1]):
            return all(DATA.match(x) for x in body) or bool(re.search(r"_inl[01]$", (["", ""] + body)[-2]))
        return bool(LEAVES.match(body[-1]))

    def following(self, k, x):
        o = self.rom[k].order
        i = o.index(x) + 1
        return o[i] if i < len(o) else None

    def same(self, x):
        """Both ROMs have this routine, and it is the same one."""
        a, b = self.rom["m"].body.get(x), self.rom["s"].body.get(x)
        if a is None or a != b:
            return False
        if self.ends(a):
            return True
        n = self.following("m", x)
        return n == self.following("s", x) and self.same(n)

    def want(self, k, x):
        """The label of a routine; it is taken along, unless it is left out."""
        if x in self.left_out:
            self.left.add(x)
            return x
        if x in self.own_names:
            if ("own", self.own_names[x]) not in self.done:
                self.done["own", self.own_names[x]] = None
                self.todo.append(("own", self.own_names[x]))
            return x
        if k == "s" and x in ONE_JOB:
            k = "m"
        m, s = self.rom["m"].body, self.rom["s"].body
        if k == "m" and x in m and x in s and any("SUBROM_IDX_" in ln for ln in m[x]):
            k = "s"                         # main's is the crossing to the routine itself
        elif x not in self.rom[k].body or (k == "s" and self.same(x)):
            k = "m" if k == "s" else "s"
        if (k, x) not in self.done:
            self.done[k, x] = None
            self.todo.append((k, x))
        return self.label(k, x)

    def label(self, k, x):
        if k == "s" and x in self.rom["m"].body and not any("SUBROM_IDX_" in ln for ln in self.rom["m"].body[x]):
            return "s_" + x
        return x

    def is_code(self, k, x, depth=0):
        if x in self.rom["m"].body or x in self.rom["s"].body or x in self.own_names:
            return True
        e = self.rom[k].equ.get(x)
        return bool(e) and depth < 8 and any(self.is_code(k, i, depth + 1) for i in IDENT.findall(e)
                                             if i.lower() not in NOT_NAMES and i != x)

    def name(self, k, x):
        r = self.rom[k]
        if x in self.own_names or x in self.left_out or x in r.body:
            return self.want(k, x)
        if k == "s" and x.startswith("p0_"):        # a main-ROM routine, as the sub-ROM names it
            return self.name("m", x[3:])
        if x in r.equ:
            n = x
            if k == "s" and x in self.rom["m"].equ and r.sym.get(x) != self.rom["m"].sym.get(x):
                n = "s_" + x
            if n not in self.consts:
                self.consts[n] = "0"
                self.consts[n] = self.names(k, r.equ[x]) if self.is_code(k, x) else "$%04X" % r.sym[x]
            return n
        other = self.rom["s" if k == "m" else "m"]
        if x in other.body:
            return self.want(k, x)
        if x in self.bios:                          # C-BIOS, as built without a BASIC
            self.consts[x] = "$%04X" % self.bios[x]
            return x
        fail(f"unknown name {x}")

    def names(self, k, text):
        text = re.sub(r"SUBROM_ENTRY_BASE_P\d ?\+ ?3\*SUBROM_IDX_(\w+)", lambda m: self.tenant[m[1]], text)
        parts = re.split(r"(\"[^\"]*\"|(?<![fF])'[^']*')", text)
        return "".join(p if i % 2 else IDENT.sub(
            lambda m: m[0] if m[1].lower() in NOT_NAMES else self.name(k, m[1]), p) for i, p in enumerate(parts))

    def routine(self, k, x):
        """The lines of one routine, its crossings made direct."""
        src = [ln for ln in self.rom[k].body[x] if not re.match(r"ds \$[0-9A-Fa-f]{4} ?-", ln)]
        for run in self.cut.get(x, ()):
            for i in range(len(src)):
                if tuple(src[i:i + len(run)]) == run:
                    del src[i:i + len(run)]
                    break
            else:
                fail(f"{x}: {' / '.join(run)} is not there to take out")
        for run in CUT_ANYWHERE:
            src = "\n".join(src + [""]).replace("\n".join(run + ("",)), "").split("\n")[:-1]
        # what stands behind a jump without a label is there for its address in the full ROM only
        src = src[:next((n + 1 for n, ln in enumerate(src) if leaves(" " + ln)), len(src))]
        ends, out, i = self.ends(src), [], 0
        while i < len(src):
            ln, nx = src[i], src[i + 1] if i + 1 < len(src) else ""
            how = target = None
            if (re.match(r"call sc_inl[01]$", ln) and (m := re.match(r"db low ?\(.*SUBROM_IDX_(\w+)\)", nx))):
                how, target, flag = "call", ("s", self.tenant[m[1]]), tested(src, i + 2)
            elif ((m := re.match(r"ld ix,SUBROM_ENTRY_BASE_P\d ?\+ ?3\*SUBROM_IDX_(\w+)$", ln)) and
                  (n := re.match(r"(call|jp|jr) subrom_call$", nx))):
                how, target, flag = n[1], ("s", self.tenant[m[1]]), tested(src, i + 2)
            elif (m := re.match(r"ld ix,p0_(\w+)$", ln)) and (n := re.match(r"(call|jp|jr) p[01]cb$", nx)):
                how, target, flag = n[1], ("m", m[1]), False
            elif ((m := re.match(r"ld de,(\w+)$", ln)) and nx == "ret" and k == "s" and
                  self.rom[k].file[x] in CONTINUES and x not in CONTINUES_NOT):
                out.append("jp " + self.name(k, m[1]))
                i += 2
                continue
            elif (m := re.match(r"(call|jp|jr) (?:n?[zc],)?(\w+)$", ln)) and m[2] in NO_CALL:
                if m[1] != "call":
                    out.append("ret")
                i += 1
                continue
            if how:
                i += 2
                if target[1] in NO_CALL:
                    out += [] if how == "call" else ["ret"]
                    continue
                call = self.name(*target)
                # subrom_call gives Z iff the tenant's A is 0
                out += [f"{how} {call}"] if not flag else [f"call {call}", "or a"] + (["ret"] if how != "call" else [])
                continue
            out.append(self.names(k, ln))
            i += 1
        if not ends:
            n = self.following(k, x)
            if n in self.left_out and not src:
                fail(f"{x} is a second name of {n}, which is left out: in the source, put {n} above it")
            if n in self.own_names or n in self.left_out:
                out.append("jp " + self.want(k, n))
            elif n in NO_CALL:
                out.append("ret")
            elif n:
                got = self.want(k, n)
                if got != self.label(k, n) or (k == "s" and self.same(n)):
                    out.append("jp " + got)
        return [IND + ln for ln in out]

    def build(self):
        """The whole ROM's lines, the lines for fixed addresses, and the page tests."""
        self.want("m", "init")
        for piece in self.own:
            for a, b in zip(piece, piece[1:]):
                if leaves(IND + a.strip()) and not is_label(b) and not DATA.match(b.strip()):
                    fail(f"loader/pieces.asm: nothing reaches `{b.strip()}` (a label ends a block for a fixed address)")
        fixed = {a: [v[0]] + [IND + self.names("m", ln.strip()) for ln in v[1:]] for a, v in self.fixed.items()}
        while self.todo:
            k, x = self.todo.pop()
            self.done[k, x] = self.routine(k, x) if k != "own" else [
                ln if is_label(ln) else IND + self.names("m", ln.strip()) for ln in self.own[x]]
        out, guards = [], []
        for k in "ms":
            for x in self.rom[k].order:
                if (k, x) in self.done:
                    lab = self.label(k, x)
                    out += [lab + ":"] + self.done[k, x]
                    guards += [(lab, self.names(k, g)) for g in self.rom[k].guards.get(x, ())]
        for t in TABLES:
            i = out.index(t + ":")
            j = next(n for n in range(i + 1, len(out)) if is_label(out[n]))
            fixed[TABLES[t]] = out[i:j]
            del out[i:j]
        for i in range(len(self.own)):
            out += self.done.get(("own", i), [])
        return out, fixed, guards


# --- making it smaller -----------------------------------------------------------------------------------

def is_label(ln):
    return bool(re.match(r"\w+:$", ln))


def leaves(ln):
    return bool(re.match(r"\s+(ret|reti|retn|j[pr]\s+[^,]+)$", ln))


def one_raise(out):
    """`ld a,<error> / jp raise_error` once for each error; the others jump to it. A pair behind a `db` stays: the
    byte can be an opcode that steps over the `ld`."""
    def error(i):
        m = re.match(r"\s+ld\s+a,\s*(\w+)$", out[i]) if i + 1 < len(out) else None
        return m[1] if m and re.match(r"\s+j[pr]\s+raise_error$", out[i + 1]) and not DATA.match(out[i - 1].strip()) else None
    new, seen, i = [], set(), 0
    while i < len(out):
        e = error(i)
        if e is None:
            new.append(out[i])
            i += 1
            continue
        new += [f"{IND}jp raise_{e}"] if e in seen else [f"raise_{e}:", out[i], out[i + 1]]
        seen.add(e)
        i += 2
    return new


def one_copy(out):
    """Of two routines that are the same line for line the second becomes a jump to the first, which `shorten` then
    leaves out. Only routines without a label inside, behind a jump or a `ret`."""
    new, seen, i = [], {}, 0
    while i < len(out):
        j = i + 1
        while j < len(out) and not is_label(out[j]) and not leaves(out[j - 1]):
            j += 1
        body = tuple(" ".join(ln.split()) for ln in out[i + 1:j])
        if (is_label(out[i]) and i and leaves(out[i - 1]) and len(body) > 1 and leaves(IND + body[-1])
                and not any(DATA.match(ln) or "$" in ln for ln in body)):
            if body in seen:
                new += [out[i], f"{IND}jp {seen[body]}"]
                i = j
                continue
            seen[body] = out[i][:-1]
        new += out[i:j]
        i = j
    return new


def shorten(out, fixed, guards, consts):
    """Until nothing changes: labels of a lone jump become its target, `call X / ret` is `jp X`, and a jump
    to the next line goes."""
    moved = {}

    def final(n):
        while n in moved:
            n = moved[n]
        return n

    def rename(ln):
        return ln if is_label(ln) else re.sub(r"\b[A-Za-z_]\w*\b", lambda m: final(m[0]), ln)
    out = one_copy(one_raise(out))
    before = None
    while before != out:
        before = out
        for i, ln in enumerate(out):
            if is_label(ln):
                j = next(n for n in range(i, len(out)) if not is_label(out[n]))
                m = re.match(r"\s+j[pr]\s+(\w+)$", out[j])
                if m and ln[:-1] != "init" and final(m[1]) != ln[:-1]:
                    moved[ln[:-1]] = m[1]
        out = [rename(ln) for ln in out]
        new, i, falls = [], 0, False
        while i < len(out):
            j = i
            while j < len(out) and is_label(out[j]):
                j += 1
            if j > i and not falls and all(ln[:-1] in moved for ln in out[i:j]):
                i = j + 1                       # nothing reaches this jump any more
                continue
            new += out[i:j]
            ln = out[j] if j < len(out) else None
            i = j + 1
            if ln is None:
                break
            m = re.match(r"\s+call\s+(\w+)$", ln)
            if m and i < len(out) and out[i].strip() == "ret":
                ln, i = f"{IND}jp {m[1]}", i + 1
            m = re.match(r"\s+j[pr]\s+(?:\w+,)?(\w+)$", ln)
            n = i
            while m and n < len(out) and is_label(out[n]) and out[n][:-1] != m[1]:
                n += 1
            if m and n < len(out) and out[n] == m[1] + ":":
                falls = True
                continue
            new.append(ln)
            falls = not leaves(ln) and not DATA.match(ln.strip())
        out = new
    return (out, {a: [ln if is_label(ln) else rename(ln) for ln in v] for a, v in fixed.items()},
            [(final(x), rename(" " + g)) for x, g in guards], {n: rename(" " + v) for n, v in consts.items()})


# --- placing and assembling --------------------------------------------------------------------------------

class Assembler:
    def __init__(self, stem, tail):
        self.stem, self.tail = stem, tail

    def __call__(self, body, may_fail=False):
        """Assemble; a `jr` that does not reach becomes `jp`. The symbols, or None."""
        while True:
            with open(self.stem + ".asm", "w") as f:
                f.write("\n".join(HEAD + body + self.tail) + "\n")
            r = subprocess.run([PASMO, *PASMOFLAGS, self.stem + ".asm", self.stem + ".part", self.stem + ".sym"],
                               capture_output=True, text=True)
            text = r.stdout + r.stderr
            m = re.search(r"Relative jump out of range\s+on line (\d+)", text)
            if not m:
                break
            i, part = int(m[1]) - 1 - len(HEAD), body
            if i >= len(body):
                i, part = i - len(body), self.tail
            if not re.match(r"\s+jr\b", part[i]):
                fail("does not reach: " + part[i])
            part[i] = re.sub(r"\bjr\b", "jp", part[i])
        if r.returncode:
            if may_fail:
                return None
            fail(text[-600:])
        return symbols(self.stem + ".sym")


HEAD = ["; made by tools/loader_rom.py", f"{IND}org ${BASE:04X}", f'{IND}db "AB"', f"{IND}dw init,0,0,0,0,0,0"]


def place(body, fixed, asm, stay, spare):
    """Put each fixed block at its address, between two routines, and fill the gap with routines from further on.
    spare: the bytes left open in each gap at least, for jumps that become longer. None: it does not fit so."""
    lost = 0
    for addr in sorted(fixed):
        later = [ln for a in sorted(fixed) if a > addr for ln in fixed[a]]
        whole = body + fixed[addr] + later
        sym = asm(whole)
        body = whole[:len(body)]                # with the jumps that had to become longer
        here = None
        for i, ln in enumerate(body):
            if is_label(ln):
                v = sym[ln[:-1]]
                if v > addr:
                    break
                if i and leaves(body[i - 1]):
                    here = (v, i)
        at, gap = here[1], addr - here[0]
        starts = [i for i in range(at, len(body)) if is_label(body[i]) and leaves(body[i - 1])]
        blocks = [(sym[body[y][:-1]] - sym[body[x][:-1]], x, y) for x, y in zip(starts, starts[1:])
                  if not any(is_label(ln) and ln[:-1] in stay for ln in body[x:y])]
        for slack in range(spare, 40):                 # moving a routine can make a jump longer
            pick, room = [], gap - slack
            for size, x, y in sorted(blocks, reverse=True):
                if 0 < size <= room:
                    pick.append((x, y))
                    room -= size
            new = list(body)
            for x, y in sorted(pick, reverse=True):
                del new[x:y]
            new[at:at] = ([ln for x, y in pick for ln in body[x:y]] +
                          [f"gap_{addr:04X}: equ ${addr:04X} - $", f"{IND}ds ${addr:04X} - $, $00"] + fixed[addr])
            sym = asm(new + later, may_fail=True)
            # the gaps' sizes are looked at here: pasmo 0.5.3 takes a negative `ds` without a word
            if sym and all(v < BASE for n, v in sym.items() if n.startswith("gap_")):
                break
        else:
            return None
        body, lost = new, lost + room + slack
    sym = asm(body)
    if any(v >= BASE for n, v in sym.items() if n.startswith("gap_")):
        fail("a fixed address is overrun")
    return body, sym, lost


def low_room(images):
    """[address, bytes]: the runs of one filler byte, $00 or $FF, below $4000 that all the images have. The first byte of a run is left alone: it
    can be the end of what stands before it."""
    same = bytes(c[0] if len(set(c)) == 1 else 1 for c in zip(*(r[:BASE] for r in images)))
    return [(m.start() + 1, m.end() - m.start() - 1)
            for m in re.finditer(rb"\x00{%d,}|\xff{%d,}" % (SHORTEST, SHORTEST), same)]


def spread(body, sym, need, rooms, first, stay):
    """Take routines of `need` bytes out of `body` for the rooms below $4000, those of `first` before the others.
    Returns (what stays, the lines for below)."""
    starts = [i for i in range(1, len(body)) if is_label(body[i]) and leaves(body[i - 1])]
    blocks = {x: (sym[body[y][:-1]] - sym[body[x][:-1]], y) for x, y in zip(starts, starts[1:])}
    home = {i: x for x, (_, y) in blocks.items() for i in range(x, y)}
    at = {ln[:-1]: i for i, ln in enumerate(body) if is_label(ln)}
    keep = {home.get(at[x]) for x in stay if x in at}
    for i, ln in enumerate(body):               # a `djnz` cannot become a `jp`: both ends stay
        m = re.match(r"\s+djnz\s+(\w+)$", ln)
        if m and home.get(i) != home.get(at[m[1]]):
            keep |= {home.get(i), home.get(at[m[1]])}
    order = sorted((x for x in blocks if x not in keep and blocks[x][0] > 0),
                   key=lambda x: (body[x][:-1] not in first, -blocks[x][0]))
    low, gone, moved = [], set(), 0
    for addr, room in rooms:
        low += [f"{IND}org ${addr:04X}"]
        for x in order:
            size, y = blocks[x]
            if x in gone or moved >= need or size > room:
                continue
            inside = {ln[:-1] for ln in body[x:y] if is_label(ln)}
            lines = [ln if not (m := re.match(r"\s+jr\s+(?:\w+,\s*)?(\w+)$", ln)) or m[1] in inside
                     else re.sub(r"\bjr\b", "jp", ln) for ln in body[x:y]]
            grown = size + sum(a != b for a, b in zip(lines, body[x:y]))
            if grown > room:
                continue
            low += lines
            room -= grown
            moved += size
            gone.add(x)
        low += [f"low_{addr:04X}:"]
    out = {i for x in gone for i in range(x, blocks[x][1])}
    return [ln for i, ln in enumerate(body) if i not in out], low


def build(stem, prompt):
    """(the ROM at $4000, its size, what is lost in gaps, the job, {address: bytes below $4000}, their room)"""
    job = Loader(prompt)
    body, fixed, guards, consts = shorten(*job.build(), job.consts)
    tail = ["left_out:"] + [f"{x}: equ left_out" for x in sorted(job.left)] + [f"{IND}jp stmt_error", "LOADER_END:"]
    have = {ln[:-1] for ln in body + tail if is_label(ln)}
    tail += [f"{n}: equ {v}" for n, v in sorted(consts.items()) if n not in have]
    stay = {x for x, _ in guards}
    rooms, low, start = [], [], BASE
    if prompt:
        rooms = low_room([open(VARIANT % v, "rb").read() for v in VARIANTS])
        start = rooms[0][0]
        small = {ln[:-1] for ln in Loader().build()[0] if is_label(ln)}
        first = {ln[:-1] for ln in body if is_label(ln)} - small
        whole = body + [ln for a in sorted(fixed) for ln in fixed[a]]
        sym = Assembler(stem, tail)(whole)
        # 128: the gaps before the fixed addresses, and jumps that become longer
        body, low = spread(whole[:len(body)], sym, sym["LOADER_END"] - END + 128, rooms, first, stay)
    asm = Assembler(stem, tail + low)
    # A disk may check that $401C holds $90 or more (evidence/byte401c.out): bytes in front of the first routine move
    # what comes there.
    for pad in range(1 + 0x1D - 0x10):
        lead = [f"{IND}ds {pad}, $FF"] if pad else []
        placed = None                                # the first that fits in the ROM, else the smallest
        for spare in (2, 4, 0, 1, 3, 5, 6, 7, 8, 16):
            p = place(lead + body, fixed, asm, stay, spare)
            if p and (placed is None or p[1]["LOADER_END"] < placed[1]["LOADER_END"]):
                placed = p
            if placed and placed[1]["LOADER_END"] <= END:
                break
        if not placed:
            fail("no place for the fixed addresses")
        asm(placed[0])                               # the .part file is the last one assembled
        body1, sym, lost = placed
        got = open(stem + ".part", "rb").read()
        if got[BASE - start + 0x1C] >= 0x90:
            break
    for x, g in guards:
        v = evaluate(g, sym)
        if v is None or v:
            fail(f"{x} crosses a 256-byte page: {g}")
    size = sym["LOADER_END"] - BASE
    if size > END - BASE:
        fail(f"{size} bytes, {size - (END - BASE)} too many")
    below = {}
    for addr, room in rooms:
        n = sym[f"low_{addr:04X}"] - addr
        if n > room:
            fail(f"${addr:04X}: {n} bytes where {room} are free")
        below[addr] = got[addr - start:addr - start + n]
    rom = got[BASE - start:]
    if len(rom) != size or rom[:2] != b"AB":
        fail(f"the assembler wrote {len(rom)} bytes, not the {size} of the ROM")
    if rom[0x1C] < 0x90:
        fail(f"$401C holds ${rom[0x1C]:02X}: a disk checks that byte and wants $90 or more (evidence/byte401c.out)")
    unused = job.left_out - job.left
    if unused:
        fail("left out is what nothing asks for: " + " ".join(sorted(unused)))
    return rom.ljust(END - BASE, b"\xff"), size, lost, job, below, sum(n for _, n in rooms)


def main():
    os.chdir(REPO)
    prompt = sys.argv[1:] == ["--prompt"]
    if sys.argv[1:] and not prompt:
        fail("usage: loader_rom.py [--prompt]")
    for need in (TOPS["m"][1], TOPS["s"][1], "cbios/derived/asm/version.asm"):
        if not os.path.exists(need):
            fail(f"{need} is missing: `make machines` first")
    c_bios()
    stem = "build/prompt" if prompt else "build/loader"
    rom, size, lost, job, below, room = build(stem, prompt)
    open(stem + ".rom", "wb").write(rom)         # only now: a build that fails leaves no ROM that looks new
    os.remove(stem + ".part")
    for v in VARIANTS if prompt else [None]:
        image = bytearray(open(IMAGE if v is None else VARIANT % v, "rb").read()[:BASE] + rom)
        for addr, code in below.items():
            image[addr:addr + len(code)] = code
        open(f"{stem}-c-bios{v or ''}.rom", "wb").write(image)
    count = collections.Counter(k for k, _ in job.done)
    free, low = END - BASE - size + lost, sum(map(len, below.values()))
    print(f"loader_rom: {END - BASE - free} bytes, {free} free" + (f"; below $4000 {low}, {room - low} free" if prompt else "") +
          f" ({count['m']} routines of the main ROM, {count['s']} of the sub-ROM)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
