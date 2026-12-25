# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host-side test harness for zerobas ROM routines — no emulator required.

Loads an assembled ROM plus the pasmo symbol file into a flat 64 KB memory,
lets a test CALL any internal routine *by label*, traps BIOS / dependency entry
points so their effects are modelled in Python, runs until the routine returns,
and exposes registers + memory for assertions.

The point: a BIOS call (CHPUT, RDVRM, DSKIO, …) or an in-ROM dependency
(fat_mount, …) becomes a Python callback. The test asserts that the routine
under test honours its side of the contract; the callback supplies the other
side. Runs in milliseconds with none of the openMSX boot/timing determinism
hazards, so it is the fast regression layer beneath the differential probes.
"""

import os
import re
import subprocess
from _tmp import tp
from z80 import Z80

_SENTINEL = 0xFFFF          # return address that marks "the routine returned"
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SUB_CACHE = {}             # process-wide cache of the assembled overflow ROM bytes

# Floor of the stack band call() owns. RAM starts at $8000 and call() puts its
# own stack at $F380, so SP below this was loaded from memory that is not a stack.
# Measured: the whole 54-file suite (5606 calls) stays within $F326..$F380, 29 KB
# clear of this floor. docs/spec-tests-runaway-sweep.md §2.3.
_SP_FLOOR = 0x8000


class StackLost(RuntimeError):
    """SP left the band call() owns -- the row is measuring a runaway.

    The abort funnel does `ld sp,(SAVSTK)`, and SAVSTK is 0 in this harness's
    zeroed RAM, so the funnel's tail `ret` pops from $0000 and the CPU runs away
    through memory. A row that swallows that and reads RAM afterwards asserts on
    whatever a byte held after 2,000,000 steps from an arbitrary entry point, and
    stays green until an unrelated shift moves where the runaway lands
    (docs/spec-basic-cont-record.md §5.5).

    The step-limit guard also fires on a runaway, but its message names the
    arbitrary landing address (the symptom). This fires at the `ld sp` itself,
    names the cause, and says what to do instead.

    A RuntimeError subclass on purpose: test_stmt_dispatch.py catches RuntimeError
    around its dispatch calls and reports it as a failure, so a stack loss stays
    loud there. Unconditional, with no opt-out keyword. A test that models a real
    SAVSTK unwind sets SAVSTK to a plausible stack (>= $8000, <= the call's own
    SP), which passes this band. docs/spec-tests-runaway-sweep.md §3.1.
    """

    def __init__(self, msg, sp, pc, steps, where):
        super().__init__(msg)
        self.sp, self.pc, self.steps, self.where = sp, pc, steps, where


def _build_ovf():
    """Assemble overflow/overflow.asm once per process -> (full 32 KB bytes, symbols). The
    overflow ROM's file layout already matches its two-page CALSLT contract: page-0
    tenants (dispatch table, evicted tokeniser and its keyword table, ...) sit at
    $0000-$3FFF, page-1 tenants (scr_tenant, ...) at
    $4000-$7FFF, where a real CALSLT maps them. Callers slice the piece they need
    (see _install_ovf_bridge)."""
    if "bytes" not in _SUB_CACHE:
        # Per-process file names: processes that import this module (unit tests,
        # and probes such as kwsweep that do not set ZB_TEST_TMP) must not
        # assemble into the same files, or one reads another's half-written .sym.
        # The result is cached in-process, so a per-pid name loses nothing; the
        # files are removed once read.
        rom = tp(f"msxtest_sub.{os.getpid()}.rom")
        sym = tp(f"msxtest_sub.{os.getpid()}.sym")
        try:
            subprocess.run(["pasmo", "-I", "overflow", "--bin", "overflow/overflow.asm", rom, sym],
                           check=True, capture_output=True, cwd=_ROOT)
            with open(rom, "rb") as fh:
                _SUB_CACHE["bytes"] = fh.read()
            _SUB_CACHE["sym"] = load_symbols(sym)
        finally:
            for f in (rom, sym):
                try:
                    os.remove(f)
                except OSError:
                    pass
    return _SUB_CACHE["bytes"], _SUB_CACHE["sym"]


# (The sub2 ROM and its bridge are retired.)


def load_symbols(path):
    """Parse a pasmo symbol file ('LABEL\\tEQU 0xXXXXH') -> {name: addr}."""
    syms = {}
    pat = re.compile(r"^(\S+)\s+EQU\s+([0-9A-Fa-f]+)H", re.IGNORECASE)
    with open(path) as fh:
        for line in fh:
            m = pat.match(line.strip())
            if m:
                syms[m.group(1)] = int(m.group(2), 16)
    return syms


BASIC_IMAGE_BASE = 0x2781   # basic/main.asm BASIC_ORG (islands may sit lower)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN_BASE = 0x0000   # the merged main ROM is the whole 32 KB from $0000


def image_base(rom_path):
    """Where an image loads: the merged main ROM (exactly 32 KB) at $0000; BASIC assembled on its own
    (an older tree's build) at BASIC_IMAGE_BASE, which Machine moves down when the image carries islands."""
    return MAIN_BASE if os.path.getsize(rom_path) == 0x8000 else BASIC_IMAGE_BASE


def assemble_main(rom, sym):
    """Assemble the merged main ROM -- C-BIOS's source with BASIC included
    (cbios/src/main_msx1_eu_basic.asm), as the build makes it -- into `rom` / `sym`.
    Load it with Machine(rom, sym, rom_base=MAIN_BASE): BASIC runs on the real C-BIOS."""
    ver = os.path.join(ROOT, "cbios", "derived", "asm", "version.asm")
    if not os.path.exists(ver):   # C-BIOS's generated version line, made once by any build
        subprocess.run(["make", "-s", "-C", os.path.join(ROOT, "cbios"), "derived/asm/version.asm"],
                       check=True, capture_output=True)
    subprocess.run([os.environ.get("PASMO", "pasmo"), "-I", "cbios/src", "-I", "cbios/derived/asm",
                    "cbios/src/main_msx1_eu_basic.asm", rom, sym], cwd=ROOT, check=True, capture_output=True)


# routines that take a variable's type from VARTYPE; a test gives it as a=
_BY_TYPE = ("var_find_typed", "var_alloc_or_find", "var_load_fac", "ary_find", "ary_erase", "str_get_key")


class Machine:
    # rom_base is mandatory and has no default, so that no test asserts against
    # an image at the wrong place. Name the base at the call site: MAIN_BASE the
    # main ROM, $4000 the disk ROM, $0000 the overflow ROM.
    def __init__(self, rom_path, sym_path, rom_base):
        self.raised = 0         # the ERR number trap_raise_now caught
        self.mem = bytearray(0x10000)
        with open(rom_path, "rb") as fh:
            rom = fh.read()
        # An older tree's BASIC, assembled on its own, may place code in C-BIOS's padding
        # below its BASIC_ORG, and pasmo --bin emits one image from the lowest org,
        # so a self-assembled BASIC image can be longer than $8000 - BASIC_IMAGE_BASE. It
        # always ends at $7FFF, so its base is read from its own length. This
        # applies only when the caller named the BASIC base and the image cannot
        # fit above it, and it says so once.
        if rom_base == BASIC_IMAGE_BASE and rom_base + len(rom) > 0x8000:
            base = 0x8000 - len(rom)
            if not getattr(Machine, "_island_said", False):
                print(f"msxtest: BASIC image carries islands -- loaded at "
                      f"${base:04X}, not ${rom_base:04X}")
                Machine._island_said = True
            rom_base = base
        self.mem[rom_base:rom_base + len(rom)] = rom
        self.sym = load_symbols(sym_path)
        self.cpu = Z80(self.mem)
        self.traps = {}                # addr -> callback(machine)
        self._call_sp0 = []            # each live call()'s own frame (abort_call)
        self._seed_hooks()
        # The string space's floor and top (STKTOP and FRETOP, by their published addresses), which
        # boot sets too: 4 KB, clear of the tests' own cells.
        if "TXTMAX" in self.sym:
            self.poke_w(0xF674, 0xD000)
            self.string_space(4096)
        # new_prog keeps the program base it finds in TXTTAB; the cold start seeds
        # it ($8001), so seed it here the same way.
        if "TXTTAB" in self.sym and "TXTBASE" in self.sym:
            self.poke_w(self.sym["TXTTAB"], self.sym["TXTBASE"])
        # The disk ROM's block reads copy through P1_BLIT, the page-3 routine its
        # INIT installs (install_p1blit); a test that never runs INIT would call
        # zeroed RAM, so install it here.
        need = ("P1_BLIT", "p1_blit_tmpl", "p1_blit_end")
        if all(n in self.sym for n in need):
            t0, t1 = self.sym["p1_blit_tmpl"], self.sym["p1_blit_end"]
            self.mem[self.sym["P1_BLIT"]:self.sym["P1_BLIT"] + (t1 - t0)] = self.mem[t0:t1]
            # P1_BLIT switches page 1 with ENASLT ($0024). This memory has no slots, so the model
            # ENASLT maps nothing; it leaves interrupts off, as the BIOS's does. A test that
            # watches the calls traps $0024 itself.
            self.traps.setdefault(0x0024, Machine._enaslt_flat)
        if "ovf_call" in self.sym:
            self._install_ovf_bridge()

    @staticmethod
    def _enaslt_flat(m):
        m.cpu.iff = 0

    def trap_raise_now(self):
        """Model raise_now and raise_error (basic/str-engine.asm, interp.asm) for a routine CALLED as a subroutine.
        An error is raised where it is found and jumps into the error funnel, so the
        callee never returns. This keeps the ERR number in `self.raised` and abandons
        the whole call. The caller sets `raised` back to 0 between rows.
        Opt-in: a test that runs a whole program needs the raise to reach the real
        error path (ON ERROR, the message)."""
        if "raise_now" in self.sym:
            self.trap("raise_now", Machine._raise_now_trap)
            self.trap("raise_error", Machine._raise_now_trap)   # the exits that go there directly

    # An older image, for the old-against-new tests: its error cell holds internal codes.
    _OLD_CODES = {1: 6, 2: 11, 3: 5, 4: 2, 5: 9, 6: 7, 7: 10, 8: 5, 9: 16, 10: 13}

    def fault(self):
        """The ERR number the last call ended with, 0 for none, on an old or a new image."""
        if "FPERR" in self.sym:
            c = self.mem[self.sym["FPERR"]]
            return self._OLD_CODES.get(c, c)
        return self.raised

    def clear_fault(self):
        self.raised = 0
        if "FPERR" in self.sym:
            self.mem[self.sym["FPERR"]] = 0

    def untrap_raise_now(self):
        """Undo trap_raise_now(): a test that also RUNS PROGRAMS on the same Machine
        must let the raise reach the real error path for them."""
        if "raise_now" in self.sym:
            self.traps.pop(self.sym["raise_now"], None)
            self.traps.pop(self.sym["raise_error"], None)

    @staticmethod
    def _raise_now_trap(m):
        m.raised = m.cpu.a
        m.abort_call()

    def abort_call(self):
        """From inside a trap: abandon the innermost call(), as an error abort does.
        The trap's own RET then pops the sentinel, so call() returns normally."""
        sp0 = self._call_sp0[-1]
        self.cpu.sp = sp0 - 2
        self.poke_w(sp0 - 2, _SENTINEL)

    def _seed_hooks(self):
        """Fill the hook table $FD9A..$FFC9 with RET, as the BIOS does at boot.

        `rst $10` is CHRGTR, which calls H.CHRG ($FF48) first
        (basic/island-0160.asm). These tests never boot, so the hook would be $00 and
        every `rst $10` would slide through NOPs off the top of memory. Only for
        an image that has the entry, so other ROMs are unaffected."""
        if "chrgtr" not in self.sym:
            return
        self.mem[0xFD9A:0xFFCA] = b"\xC9" * (0xFFCA - 0xFD9A)

    def _install_ovf_bridge(self):
        """Bridge the overflow ROM dispatch the flat harness can't page.
        On the real machine `ovf_call` does a CALSLT into one overflow ROM page,
        chosen by whether IX is a page-0 ($0040+) or page-1 ($4010+) entry-table
        address (overflow/equates.inc OVF_ENTRY_BASE_P0/P1). Each direction gets its
        own bridge machine, run separately so the tenant's low memory/stack never
        collides with the caller's:

          * PAGE 0 (IX < $4000): the page-0 tenants sit at $0000-$3FFF, the same
            addresses the caller's own interpreter/stack occupy, so it runs in a
            bare machine loaded with only the overflow ROM's page-0 half.
          * PAGE 1 (IX >= $4000): the tenants sit at $4000-$7FFF and may call back
            into the caller's low region / BIOS (< $4000, which stays mapped while
            only page 1 switches; docs/spec-eviction-g4-space.md §4,
            tools/check_tenant_closure.py --page1). So it starts from a copy of the caller's entire
            image and overlays only $4000-$7FFF with the overflow ROM's page-1 bytes.

        Both shuttle only RAM ($8000+): the tenant reads its args and writes its
        results there, the same in both slots on the real machine. RAM is copied
        in, run on the caller's own SP, and all of it copied back. BC goes in and
        comes back too, and IX goes in, as CALSLT hands them over."""
        ovf_bytes, ovf_sym = _build_ovf()
        sub0 = object.__new__(Machine)         # bare Machine, page-0 half only
        sub0.mem = bytearray(0x10000)
        sub0.mem[0:0x4000] = ovf_bytes[0:0x4000]
        sub0.sym = {}
        sub0.cpu = Z80(sub0.mem)
        sub0.traps = {}
        RAM_LO = 0x8000                        # shuttle $8000..$FFFF, the shared RAM
        # The whole of [$8000,$10000) comes back, including the work area above
        # the stack ($F6B5 DOT, ERRFLG $F6B2, ERRLIN $F6B3, ONELIN $F6B9, ONEFLG
        # $F6BB, DEFTBL $F6C2): a page-1 tenant writing one of them must be visible
        # to the caller. The island runs on the caller's SP, not a private stack,
        # because CALSLT does, and a tenant may write through a pointer into the
        # caller's frame. A test asserting a
        # sub-tenant left a work-area cell alone is therefore measuring it for real.

        def copy_back(dst, src):
            dst[RAM_LO:0x10000] = src[RAM_LO:0x10000]

        def p1cb_for(mach):
            """p1cb (overflow/overflow.asm): a page-1 tenant calls main back with main's
            page 1 mapped (CLPRIM). Run IX in the caller's own machine on the
            tenant's SP, registers over and back, RAM copied both ways; a raise
            propagates as the test trap's exception."""
            def p1cb(s1m):
                c, r = s1m.cpu, mach.cpu
                if c.ix == mach.sym.get("raise_now"):
                    return raises(s1m)
                sp_keep = r.sp
                mach.mem[RAM_LO:0x10000] = s1m.mem[RAM_LO:0x10000]
                r.a, r.f, r.bc, r.de, r.hl, r.ix, r.iy = c.a, c.f, c.bc, c.de, c.hl, c.ix, c.iy
                r.sp = c.sp                         # one RAM, one stack
                mach.call(c.ix, keep_sp=True)
                s1m.mem[RAM_LO:0x10000] = mach.mem[RAM_LO:0x10000]
                c.a, c.f, c.bc, c.de, c.hl, c.ix = r.a, r.f, r.bc, r.de, r.hl, r.ix
                r.sp = sp_keep
            return p1cb

        def p0cb_for(mach):
            """p0cb (overflow/overflow.asm): the overflow ROM's page-0 call back into main, with
            main's page 0 mapped back for one call through CLPRIM. Run as p1cb_for."""
            def p0cb(s0m):
                c, r = s0m.cpu, mach.cpu
                if c.ix == mach.sym.get("raise_now"):
                    return raises(s0m)
                sp_keep = r.sp
                mach.mem[RAM_LO:0x10000] = s0m.mem[RAM_LO:0x10000]
                r.a, r.f, r.bc, r.de, r.hl, r.ix, r.iy = c.a, c.f, c.bc, c.de, c.hl, c.ix, c.iy
                r.sp = c.sp                         # one RAM, one stack
                mach.call(c.ix, keep_sp=True)
                s0m.mem[RAM_LO:0x10000] = mach.mem[RAM_LO:0x10000]
                c.a, c.f, c.bc, c.de, c.hl, c.ix = r.a, r.f, r.bc, r.de, r.hl, r.ix
                r.sp = sp_keep
            return p0cb

        def raises(sub):
            """raise_now jumped to from inside a tenant: the tenant's run ends there and
            main raises, as on the machine, where the jump maps main's page 1 back."""
            sub.raised_a = sub.cpu.a
            sub.abort_call()

        def raise_in_main(mach, code, sp):
            mach.cpu.sp = sp
            mach.cpu.a = code
            mach.cpu.push(mach.sym["raise_now"])    # where the trapped call "returns" to

        def bridge(mach):
            cpu = mach.cpu
            raise_now = mach.sym.get("raise_now")
            if cpu.ix < 0x4000:
                sub0.mem[RAM_LO:0x10000] = mach.mem[RAM_LO:0x10000]  # args/scratch in
                # Main's page 1 stays mapped under a page-0 tenant on the machine
                # (filestmt, index 19, calls two of its leaves directly), so the
                # island borrows the caller's page 1 with its traps, and traps the
                # page's own p0cb (the call back to main).
                if "p0cb" in ovf_sym:
                    sub0.mem[0x4000:0x8000] = mach.mem[0x4000:0x8000]
                    sub0.traps = {a: fn for a, fn in mach.traps.items()
                                  if 0x4000 <= a < 0x8000}
                    sub0.traps[ovf_sym["p0cb"]] = p0cb_for(mach)
                sub0.raised_a = 0
                sub_sp = cpu.sp                    # p0cb's nested run moves mach's SP
                sub0.cpu.sp = cpu.sp                                  # the CALLER's stack
                sub0.call(cpu.ix, keep_sp=True, hl=cpu.hl, de=cpu.de, bc=cpu.bc, ix=cpu.ix)
                copy_back(mach.mem, sub0.mem)                         # results back
                if sub0.raised_a:
                    return raise_in_main(mach, sub0.raised_a, sub_sp)
                # Opt-in: the tenant's own SP comes back. The DEF FN tenant's
                # FNF_SAVE slides the caller's stack down under a pool frame and
                # returns on the slid stack, so restoring sub_sp would run the FN
                # call away. Not the default: a test that stubs a tenant at IX=0
                # (test_ramad) returns 4 B low and relies on the restore.
                cpu.sp = sub0.cpu.sp if getattr(mach, "bridge_keeps_tenant_sp", False) \
                    else sub_sp
                res = sub0.cpu
            else:
                sub1 = object.__new__(Machine)     # page-1 half over the CALLER's own image
                sub1.mem = bytearray(mach.mem)     # low region/BIOS + RAM, all borrowed
                sub1.mem[0x4000:0x8000] = ovf_bytes[0x4000:0x8000]    # page 1 -> overflow ROM
                sub1.sym = {}
                sub1.cpu = Z80(sub1.mem)
                # The island borrows main's low region and BIOS ($0000..$3FFF) as
                # memory, so it must borrow their trap callbacks too, or
                # `call CHPUT` would run whatever bytes sit at $00A2 instead of the
                # test's capture hook. Only the borrowed range: a trap on a
                # $4000..$7FFF address belongs to main's page 1, which this island
                # switches out.
                sub1.traps = {a: fn for a, fn in mach.traps.items() if a < 0x4000}
                if "p1cb" in ovf_sym:              # the call back to main
                    sub1.traps[ovf_sym["p1cb"]] = p1cb_for(mach)
                if raise_now is not None:
                    sub1.traps[raise_now] = raises
                sub1.raised_a = 0
                sub_sp = cpu.sp                    # p1cb's nested run moves mach's SP
                sub1.cpu.sp = cpu.sp                                  # the CALLER's stack
                sub1.call(cpu.ix, keep_sp=True, hl=cpu.hl, de=cpu.de, bc=cpu.bc, ix=cpu.ix)
                copy_back(mach.mem, sub1.mem)                         # results back
                if sub1.raised_a:
                    return raise_in_main(mach, sub1.raised_a, sub_sp)
                cpu.sp = sub_sp
                res = sub1.cpu
            cpu.hl, cpu.de, cpu.bc, cpu.a = res.hl, res.de, res.bc, res.a
            # ovf_call ends in `or a`: CF=0 (dispatch completed, never "absent" here), Z by A
            cpu.f = cpu.f & ~0x41 | (0 if cpu.a else 0x40)

        self.trap("ovf_call", bridge)

    # --- symbol / memory access ------------------------------------------
    def addr(self, name):
        return self.sym[name]

    def peek(self, a, n=1):
        return bytes(self.mem[a:a + n])

    def poke(self, a, data):
        if isinstance(data, int):
            data = bytes([data])
        self.mem[a:a + len(data)] = data

    def string_space(self, size):
        """`CLEAR size`'s string space, empty, above STKTOP: MEMSIZ and FRETOP at its last byte."""
        top = self.mem[0xF674] + 256 * self.mem[0xF675] + size
        self.poke_w(0xF672, top)
        self.poke_w(0xF69B, top)

    def store_line(self, number, tokens=None):
        """Store a line as the prompt does: `tokens`, or without them what tokenise just left in TOKBUF (DE behind it)."""
        if tokens is not None:
            self.poke(self.sym["TOKBUF"], bytes(tokens) + b"\x00\x00\x00")
            self.cpu.de = self.sym["TOKBUF"] + len(tokens) + 3
        self.call("store_line", bc=number, de=self.cpu.de)

    def poke_w(self, a, v):
        self.mem[a] = v & 0xFF
        self.mem[a + 1] = (v >> 8) & 0xFF

    def variables(self):
        """Every variable and array as (name, type, sizes, value bytes), read in the image's own layout. An
        image older than the overflow ROM's array engine's removal has it as name, type; string type 1; arrays with
        their number of dimensions, a length from the start, bounds first dimension first, and a zero end."""
        s, mem = self.sym, self.mem
        old = "ary_engine_call" in s

        def word(at):
            return mem[at] | mem[at + 1] << 8

        a, ary, out = word(0xF6C2), word(0xF6C4), []
        if old:
            a = word(s["PRGEND"]) + 2
        while a < ary:
            name, t = (bytes(mem[a:a + 2]), mem[a + 2]) if old else (bytes(mem[a + 1:a + 3]), mem[a])
            t = 3 if t == 1 else t
            out.append((name, t, (), bytes(mem[a + 3:a + 3 + t])))
            a += 3 + t
        while mem[a] if old else a < word(0xF6C6):
            if old:
                name, t, n, end = bytes(mem[a:a + 2]), mem[a + 2], mem[a + 3], a + word(a + 4)
                sizes = tuple(word(a + 6 + 2 * k) + 1 for k in range(n))
            else:
                name, t, n, end = bytes(mem[a + 1:a + 3]), mem[a], mem[a + 5], a + 5 + word(a + 3)
                sizes = tuple(word(a + 6 + 2 * k) for k in reversed(range(n)))
            out.append((name, 3 if t == 1 else t, sizes, bytes(mem[a + 6 + 2 * n:end])))
            a = end
        return out

    def set_num(self, b, c, a, de):
        """The variable of name BC and type A := the number in hand (FACTYP, DE or FAC), as LET stores it."""
        at = self.call("var_alloc_or_find", b=b, c=c, a=a).hl + 3
        return self.call("var_store_val", a=a, hl=at, de=de)

    def set_str(self, b, c, de):
        """The string variable of name BC := the string whose [length][address] is at DE, as LET stores it."""
        at = self.call("var_alloc_or_find", b=b, c=c, a=3).hl + 3
        self.poke_w(self.sym["STRPTR"], de)
        return self.call("let_ref_at", hl=at)

    def empty_vars(self, at):
        """No variables and no arrays, the program ending just under `at` (as vars_reset leaves it)."""
        for c in ("VARTAB", "ARYTAB", "STREND"):
            self.poke_w(self.sym[c], at)

    def seed_spc(self, spc, drv=0):
        """disk.rom: sectors per cluster lives in the drive's DPB (cluster mask +6 = spc - 1), as INIT and a mount
        leave it: DPBLIST -> $F195 (drive A), drive B 21 bytes above."""
        self.poke_w(0xF355, 0xF195)
        self.poke(0xF195 + 21 * drv + 6, bytes([(spc - 1) & 0xFF]))

    # --- dependency / BIOS traps -----------------------------------------
    def trap(self, name_or_addr, fn):
        """Replace a routine: when execution reaches it, run fn(self) then RET."""
        a = name_or_addr if isinstance(name_or_addr, int) else self.sym[name_or_addr]
        self.traps[a] = fn
        # read_sector has a second name (read_sector_nh, frs_to's); a test that
        # replaces the routine replaces it under both.
        for alias in self.TRAP_ALIASES.get(name_or_addr, ()):
            if alias in self.sym:
                self.traps[self.sym[alias]] = fn
        # fat_mount's img_load reads the whole FAT with one multi-sector DSKIO call
        # (dskio_calslt, B sectors), not through read_sector. A test that serves the
        # disk through a read_sector trap serves those reads too: one call of its fn
        # per sector, DE / HL stepped as the driver steps them. `setdefault`: a test
        # that traps dskio_calslt itself keeps its own.
        if name_or_addr == "read_sector" and "img_load" in self.sym:
            self.traps.setdefault(self.sym["dskio_calslt"], self._multi_read)

    TRAP_ALIASES = {"read_sector": ("read_sector_nh",)}

    def geom_from_bpb(self):
        """For a synthetic disk whose layout no media ID names (one FAT, a short root, a few clusters): a
        fat_geom_read stand-in that puts sector 0, the boot sector with its BPB, in FAT_MBUF through the
        read_sector trap in force, as fat_mount's fields expect. The real fat_geom_read takes the layout from
        the FAT's media ID and fails a disk without one, as both references (tests/test_mediaid.py); these
        tests exercise the engine above the mount, not that rule. Call after trapping read_sector."""
        def geom(m):
            fn = m.traps[m.sym["read_sector"]]
            m.cpu.de, m.cpu.hl = 0, m.sym["FAT_MBUF"]
            fn(m)
            if not m.cpu.f & 0x01 and "DSK_MEDIA" in m.sym:
                m.mem[m.sym["DSK_MEDIA"]] = 0xF9
        self.trap("fat_geom_read", geom)

    @staticmethod
    def _multi_read(m):
        """The read_sector trap in force NOW (a test may re-trap it per case)."""
        fn = m.traps[m.sym["read_sector"]]
        cpu = m.cpu
        if cpu.f & 0x01:
            # a write of B sectors (WRBLK's run of whole sectors): the write_sector trap in force NOW (a test may
            # re-trap it to count), else fatprim_write_sector's, once a sector
            wfn = m.traps.get(m.sym.get("write_sector")) or m.traps.get(m.sym.get("fatprim_write_sector"))
            if wfn is None:
                raise RuntimeError("a WRITE reached dskio_calslt untrapped "
                                   "(trap fatprim_write_sector)")
            n, de, hl = cpu.b, cpu.de, cpu.hl
            for k in range(n):
                cpu.de, cpu.hl = de + k, (hl + 512 * k) & 0xFFFF
                wfn(m)
                if cpu.f & 0x01:
                    return
            cpu.a = 0
            cpu.f &= ~0x01
            return
        n, de, hl = cpu.b, cpu.de, cpu.hl
        blit = m.traps.get(m.sym.get("P1_BLIT"))
        for k in range(n):
            dst = (hl + 512 * k) & 0xFFFF
            # DSKIO puts a page-1 sector in the RAM under page 1, not over this ROM's image: a test that models
            # that RAM with a P1_BLIT trap gets the bytes there, and the image is put back
            p1 = [a & 0xFFFF for a in range(dst, dst + 512) if 0x4000 <= (a & 0xFFFF) < 0x8000]
            saved = {a: m.mem[a] for a in p1}
            cpu.de, cpu.hl = de + k, dst
            fn(m)
            if cpu.f & 0x01:
                return
            if p1 and blit:
                f, regs = cpu.f, (cpu.hl, cpu.de, cpu.bc)
                cpu.hl, cpu.de, cpu.bc = p1[0], p1[0], len(p1)
                blit(m)
                (cpu.hl, cpu.de, cpu.bc), cpu.f = regs, f
            for a, v in saved.items():
                m.mem[a] = v
        cpu.a = 0
        cpu.f &= ~0x01

    def new_disk(self):
        """A different disk from here on: IMG_ST := 0, as a swap prompt / DSKCHG's
        2-second rule would make it. Otherwise fat_mount's skip (mnt_keep) keeps the
        last disk's image and geometry, since the harness's JIFFY and DSK_STAMP do
        not move. A test that mounts several disks on one Machine calls this."""
        if "IMG_ST" in self.sym:
            self.poke(self.sym["IMG_ST"], 0)

    def load_fat_image(self):
        """Run the real img_load (fat_mount's tail) against the test's read_sector
        trap, for a test that seeds FAT_FATSTART / FAT_SECPERFAT and calls the FAT
        engine without mounting."""
        cpu = self.call("img_load")
        assert not cpu.f & 0x01, "img_load refused the seeded geometry / the read failed"
        return cpu

    # --- Tier-2 conveniences: capture what a routine sends to the BIOS ----
    def capture_chput(self, name="CHPUT"):
        """Trap CHPUT and accumulate every emitted byte. Returns the list it
        appends to (read it after the call). The console BIOS contract is
        'output the char in A at the cursor' (MSX2 TH / MSX Assembly Page), so
        the byte under test is register A on each entry."""
        out = []
        self.trap(name, lambda m: out.append(m.cpu.a))
        # PRINT reads the cursor column and line length (pnum_fit) before a number.
        # On a machine they are never 0 (CSRX is 1-based, LINLEN the width), so
        # zeroed RAM would emit a CR LF before every number. Start from the cold
        # prompt's state unless the test set its own.
        for cell, cold in (("CSRX", 1), ("LINLEN", 40)):
            if cell in self.sym and self.mem[self.sym[cell]] == 0:
                self.mem[self.sym[cell]] = cold
        return out

    def record(self, name, regs=("a", "bc", "de", "hl")):
        """Trap a routine and log a register snapshot on each entry (without
        modelling any effect — execution just RETs). Returns the log list.
        Use for BIOS calls whose contract is 'invoked with these args', e.g.
        CHGMOD (A=mode), WRTVRM (HL=addr, A=val)."""
        log = []
        self.trap(name, lambda m: log.append({r: getattr(m.cpu, r) for r in regs}))
        return log

    def record_out(self):
        """Capture every OUT (port,val) the routine performs. Returns the log."""
        log = []
        self.cpu.io_out = lambda port, val: log.append((port, val))
        return log

    # --- call a routine by name and run to its RET -----------------------
    def call(self, name_or_addr, max_steps=2_000_000, keep_sp=False, **regs):
        cpu = self.cpu
        for k, v in regs.items():
            setattr(cpu, k, v)
        if name_or_addr in _BY_TYPE:    # the name's type is in VARTYPE, where var_name_key leaves it
            self.mem[self.sym["VARTYPE"]] = regs.get("a", 3)
        if not keep_sp:
            cpu.sp = 0xF380     # keep_sp=True: reuse the caller's stack (nested run,
        sp0 = cpu.sp            #   e.g. the subrom bridge) so it doesn't stomp it
        cpu.push(_SENTINEL)     # sp0 = the frame this call owns; SP may never rise
        self.__dict__.setdefault("_call_sp0", []).append(sp0)   # abort_call()'s target
                                # (nested calls stack; a copied Machine has none yet)
        try:
            return self._call_run(cpu, sp0, name_or_addr, max_steps)
        finally:
            self._call_sp0.pop()

    def _call_run(self, cpu, sp0, name_or_addr, max_steps):
        cpu.pc = name_or_addr if isinstance(name_or_addr, int) else self.sym[name_or_addr]
        entry = name_or_addr if isinstance(name_or_addr, str) else f"{name_or_addr:#06x}"
        steps = 0
        # A run ends at the prompt, which takes the stack back itself: for a call that is its end too. (ended = which entry.)
        prompt = {self.sym.get(n): n for n in ("repl", "repl_quiet", "repl_tape")}
        self.ended = None
        while cpu.pc != _SENTINEL:
            if cpu.pc in prompt:
                self.ended = prompt[cpu.pc]
                break
            fn = self.traps.get(cpu.pc)
            if fn is not None:
                fn(self)               # model the trapped routine's effect
                cpu.pc = cpu.pop()     # ...and return to the caller
                if not _SP_FLOOR <= cpu.sp <= sp0:
                    self._stack_lost(sp0, steps, entry, "the trap return")
                continue
            cpu.step()
            steps += 1
                # Stack-band invariant: one range compare per step (see StackLost).
            if not _SP_FLOOR <= cpu.sp <= sp0:
                self._stack_lost(sp0, steps, entry, f"step {steps}")
            if steps > max_steps:
                raise RuntimeError(f"runaway: {steps} steps, PC={cpu.pc:#06x}")
        return cpu

    def _stack_lost(self, sp0, steps, entry, where):
        """Report a band violation naming the CAUSE and the fix (see StackLost)."""
        cpu = self.cpu
        raise StackLost(
            f"SP left the harness stack band [{_SP_FLOOR:#06x},{sp0:#06x}]: "
            f"SP={cpu.sp:#06x} at PC={cpu.pc:#06x}, {where} of call({entry!r}).\n"
            "  The routine loaded SP from memory that is not a stack -- almost "
            "always `ld sp,(SAVSTK)`\n  with SAVSTK=0 in this harness's zeroed "
            "RAM, i.e. the error-abort funnel. From here the CPU\n  RUNS AWAY, so "
            "anything this row reads AFTER the call measures the runaway and not "
            "the\n  routine under test. Fix the TEST, not the ROM: trap the funnel "
            "(fre_abort_low /\n  raise_error) and sample the state THERE, at the "
            "moment the row is actually about.\n"
            "  See docs/spec-tests-runaway-sweep.md and tests/test_harness_guard.py.",
            cpu.sp, cpu.pc, steps, where)


def trap_sector_io(m, rd, wr):
    """Serve the disk through rd / wr (each takes the machine: DE the sector, HL the buffer) in place of
    read_sector and the two write entries, keeping the held-sector rule a read_sector trap skips: dbuf_chk,
    read_sector_nh's first act. A read into FAT_DBUF of the sector held there (DBUF_HELD = 1, DBUF_TAG its number)
    is served from the buffer; of another sector, the held one is written first (a channel's first half-sector
    record, a WRSEQ sector). dbuf_flush's own write is write_sector, so that entry is trapped too."""
    s = m.sym
    dbuf, flag, tag = s["FAT_DBUF"], s["DBUF_HELD"], s["DBUF_TAG"]

    def held_read(mm):
        cpu = mm.cpu
        if cpu.hl >> 8 == dbuf >> 8 and mm.mem[flag] == 1:
            held = mm.mem[tag] | mm.mem[tag + 1] << 8
            if held == cpu.de:
                cpu.a = 0
                cpu.f &= ~0x01
                return
            de, hl = cpu.de, cpu.hl
            cpu.de, cpu.hl = held, dbuf
            mm.poke(flag, 0)
            wr(mm)
            cpu.de, cpu.hl = de, hl
        rd(mm)

    m.trap("read_sector", held_read)
    m.trap("fatprim_write_sector", wr)
    m.trap("write_sector", wr)


# flag accessors for assertions
def carry(cpu):
    return bool(cpu.f & 0x01)


def zero(cpu):
    return bool(cpu.f & 0x40)
