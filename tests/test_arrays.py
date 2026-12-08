# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: BASIC arrays, split design (repack build only): sub/arrays.asm
(the sub-ROM page-0 tenant half) and basic/sysvars.inc's ARY_* param block.

sub/arrays.asm and basic/sysvars.inc ARY_OP..ARY_ERR (the split contract). Cases: ary_find stride
walk, column-major offset arithmetic, bound/negative/wrong-ndim dispositions,
auto-dim, DIM/store/load round-trip, ERASE, scalar relocation, string scalars.

  - The engine (ary_find/ary_alloc/ary_resolve/ary_stride/ary_count_elems/
    ary_mul16_checked) is part of the sub-ROM (sub/sub.asm, pasmo -I sub), so
    this file builds sub.rom directly (as msxtest.py's _build_subrom does) and
    calls the routines by label at rom_base=0, the sub-ROM's page-0 org. These
    are the tenant's own internal routines, not a main-ROM call through the
    dispatch ABI, so no subrom_call/CALSLT bridging is needed.
  - ary_alloc/ary_resolve return A = the ARY_ERR code (0 ok; 1 Subscript-oor;
    2 Illegal-fn; 4 Out of memory), basic/sysvars.inc's numbering beside ARY_ERR. It is distinct from the
    main-ROM FPERR numbers the glue (basic/arrays.asm ary_engine_call) maps it
    to.
  - Their transient bookkeeping is a per-call hardware stack frame (IY-
    addressed), invisible here.
  - ary_engine (the tenant's dispatch entry, SUBROM_IDX_ARY) is exercised end
    to end through the ARY_OP/ARY_KEY/ARY_TYPE/ARY_NIDX/ARY_IDXP/ARY_ADDR/
    ARY_ERR param block (basic/sysvars.inc), the surface
    basic/arrays.asm's `ary_engine_call` drives via subrom_call.

Oracle basis: docs/keywords/DIM.md (VG-8020 black-box capture) for every
semantic; sub/arrays.asm's header for the own-design descriptor layout (never ROM
disassembly -- the byte layout is zerobas's own choice, like VARTAB/STRTAB).
"""

import os
from _tmp import tp
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine, carry  # noqa: E402

ROM = tp("zb_arrays_sub.rom")
SYM = tp("zb_arrays_sub.sym")

# Scratch program-text area: PRGEND points at a fixed address well inside RAM,
# clear of any other structure, so ARYBASE (= PRGEND+2) is a known address.
PROG_END_ADDR = 0x9000
ARYBASE = PROG_END_ADDR + 2


def build():
    src = os.path.join(ROOT, "sub", "sub.asm")
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "sub"), "--bin", src, ROM, SYM],
                    check=True, capture_output=True, cwd=ROOT)


def make_machine():
    m = Machine(ROM, SYM, rom_base=0)
    s = m.sym
    # PRGEND -> PROG_END_ADDR; the 2-byte $0000 terminator lives there (PRGEND
    # addresses the end-of-program marker word).
    m.poke_w(s["PRGEND"], PROG_END_ADDR)
    m.poke(PROG_END_ADDR, b"\x00\x00")
    # HIMEM=0: the ceiling defaults to TXTMAX (never CLEARed).
    m.poke_w(s["HIMEM"], 0)
    # ARYTAB is the stored cell every array-anchor site (ary_find/ary_alloc/
    # strheap_aryend/sg_walk_arrays) reads (docs/spec-basic-arrays-slice4b-
    # scalar-reloc.md §2/Q3). These tests use an always-empty scalar region, so
    # ARYTAB == ARYBASE throughout.
    m.poke_w(s["ARYTAB"], ARYBASE)
    # "no arrays" sentinel at ARYBASE.
    m.poke(ARYBASE, b"\x00\x00")
    # TEMPTOP = TEMPBASE (empty temp-descriptor stack). A fresh Machine zeroes
    # all RAM, and with TEMPTOP=0 strheap_gc's root walk (sg_walk_temps) scans
    # every 3-byte stride from $0000 up to TEMPBASE ($E3E1) as a bogus live
    # entry, enough visits to blow the harness's step budget; any ary_alloc
    # forces a strheap_gc. Seeding the cold-boot value (heap_reset's contract)
    # makes the walk a no-op. FRETOP stays 0 on purpose, so the OOM cases can
    # pick up a later HIMEM override (Case 5).
    m.poke_w(s["TEMPPT"], s["TEMPPOOL"])
    return m


def descriptor_bytes(name0, name1, dtype, bounds):
    """Build one own-design array descriptor (layout in sub/arrays.asm): [name0][name1]
    [type][ndim][stride:2][bounds...][zero data]. Returns (bytes, stride)."""
    ndim = len(bounds)
    count = 1
    for b in bounds:
        count *= (b + 1)
    data_bytes = count * dtype
    stride = 6 + 2 * ndim + data_bytes
    body = bytearray()
    body.append(name0)
    body.append(name1)
    body.append(dtype)
    body.append(ndim)
    body.append(stride & 0xFF)
    body.append((stride >> 8) & 0xFF)
    for b in bounds:
        body.append(b & 0xFF)
        body.append((b >> 8) & 0xFF)
    body.extend(bytes(data_bytes))
    assert len(body) == stride
    return bytes(body), stride


# --- how a subscript/bound list reaches the tenant --------------------------
# Every poke site goes through these helpers, so the param-block layout lives
# in one place. The tenant takes ARY_IDXP, a pointer at subscript 0: the high
# end of a caller-owned block that it walks downward (docs/spec-basic-arrdim-c.md
# §4).
SUBS_BUF = 0x9280   # scratch subscript/bound block, clear of BOUNDS_BUF and ARYBASE


def put_list(m, addr, vals):
    """Lay `vals` out the way ary_parse_subs's on-stack block is laid out:
    subscript 0 is pushed first, so it lands at the highest address and
    subscript n-1 at `addr`. Returns the pointer the tenant is handed, &subscript
    0 (the high end), which it walks downward from.

    Writing these ascending and pointing at the high end would hand the tenant
    a reversed list that still resolves, on the wrong element. Case 2b's
    asymmetric bounds catch that."""
    n = len(vals)
    for k, v in enumerate(vals):
        m.poke_w(addr + 2 * (n - 1 - k), v & 0xFFFF)
    return addr + 2 * (n - 1)


def set_subs(m, s, *vals):
    """Publish a subscript list (ary_resolve / ary_engine's input) the way the
    main ROM's parse does: count in ARY_NIDX, pointer in ARY_IDXP, values in a
    block the caller owns."""
    m.poke(s["ARY_NIDX"], len(vals))
    m.poke_w(s["ARY_IDXP"], put_list(m, SUBS_BUF, vals))


def alloc_bounds(m, s, *vals):
    """Publish a bound list for a direct `ary_alloc` call and return the value
    to pass in IX (its bounds-source register). ARY_IDXP is set too, so the
    same list also serves an `ary_engine` op=DIM."""
    m.poke(s["ARY_NIDX"], len(vals))
    ptr = put_list(m, SUBS_BUF, vals)
    m.poke_w(s["ARY_IDXP"], ptr)
    return ptr


def run():
    build()
    m = Machine(ROM, SYM, rom_base=0)  # just to read symbols cheaply
    s = m.sym
    fails = 0

    # ==================================================================
    # Case 1: ary_find stride walk over two back-to-back descriptors.
    # "CF set + HL=descriptor base if found; CF clear + HL=terminator/tail
    # slot if not found" (sub/arrays.asm ary_find header), walking by each
    # descriptor's cached stride field.
    # ==================================================================
    m = make_machine()
    # Descriptor 1: "A" (single, type=4), 1-D, bound0=4 (5 elements).
    desc1, stride1 = descriptor_bytes(ord("A"), 0, 4, [4])
    m.poke(ARYBASE, desc1)
    # Descriptor 2: "B" (int, type=2), 1-D, bound0=2 (3 elements).
    desc2_addr = ARYBASE + stride1
    desc2, stride2 = descriptor_bytes(ord("B"), 0, 2, [2])
    m.poke(desc2_addr, desc2)
    term_addr = desc2_addr + stride2
    m.poke(term_addr, b"\x00\x00")

    cpu = m.call("ary_find", b=ord("B"), c=0, a=2)
    ok_found = carry(cpu) and (cpu.hl == desc2_addr)
    fails += not ok_found
    print(f"{'PASS' if ok_found else 'FAIL'} ary_find locates 'B' (int) at "
          f"desc2 (HL={cpu.hl:#06x}, want {desc2_addr:#06x}, CF={carry(cpu)})")

    cpu = m.call("ary_find", b=ord("A"), c=0, a=4)
    ok_found2 = carry(cpu) and (cpu.hl == ARYBASE)
    fails += not ok_found2
    print(f"{'PASS' if ok_found2 else 'FAIL'} ary_find locates 'A' (single) "
          f"at ARYBASE (HL={cpu.hl:#06x}, want {ARYBASE:#06x})")

    # 'A' as an INT (type=2) is a distinct array from 'A' single (docs/concepts/variables.md,
    # type is part of the key): must not be found.
    cpu = m.call("ary_find", b=ord("A"), c=0, a=2)
    ok_distinct = (not carry(cpu)) and (cpu.hl == term_addr)
    fails += not ok_distinct
    print(f"{'PASS' if ok_distinct else 'FAIL'} ary_find: 'A' int is NOT "
          f"'A' single (CF={carry(cpu)}, HL={cpu.hl:#06x}, want "
          f"not-found at terminator {term_addr:#06x})")

    cpu = m.call("ary_find", b=ord("Z"), c=0, a=2)
    ok_notfound = (not carry(cpu)) and (cpu.hl == term_addr)
    fails += not ok_notfound
    print(f"{'PASS' if ok_notfound else 'FAIL'} ary_find: absent key -> "
          f"CF clear, HL=terminator ({cpu.hl:#06x}, want {term_addr:#06x})")

    # ==================================================================
    # Case 2: column-major offset arithmetic, a 2-D DIM(2,3) array.
    # off(i0,i1) = i0 + (b0+1)*i1; data_start = desc_base + 6 + 2*ndim.
    # ==================================================================
    m = make_machine()
    ix = alloc_bounds(m, s, 2, 3)   # bound0 = 2, bound1 = 3
    cpu = m.call("ary_alloc", b=ord("C"), c=0, a=2, ix=ix)
    ok_alloc = carry(cpu)
    fails += not ok_alloc
    desc_base = cpu.hl
    print(f"{'PASS' if ok_alloc else 'FAIL'} ary_alloc creates DIM C(2,3) "
          f"(CF={carry(cpu)}, desc={desc_base:#06x})")

    data_start = desc_base + 6 + 2 * 2  # header(6) + ndim(2)*2 bounds bytes

    def resolve(i, j):
        set_subs(m, s, i, j)
        return m.call("ary_resolve", b=ord("C"), c=0, a=2)

    # (0,0) -> off=0
    cpu = resolve(0, 0)
    want = data_start + 0 * 2
    ok = (cpu.hl == want) and (cpu.a == 0)
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} C(0,0) -> {cpu.hl:#06x} (want {want:#06x})")

    # (1,0) -> off=1
    cpu = resolve(1, 0)
    want = data_start + 1 * 2
    ok = (cpu.hl == want) and (cpu.a == 0)
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} C(1,0) -> {cpu.hl:#06x} (want {want:#06x})")

    # (0,1) -> off=(2+1)*1=3
    cpu = resolve(0, 1)
    want = data_start + 3 * 2
    ok = (cpu.hl == want) and (cpu.a == 0)
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} C(0,1) -> {cpu.hl:#06x} (want {want:#06x})")

    # (2,3) -> off = 2 + 3*3 = 11 (last valid element, both at their bound --
    # inclusive upper)
    cpu = resolve(2, 3)
    want = data_start + 11 * 2
    ok = (cpu.hl == want) and (cpu.a == 0)
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} C(2,3) (at both bounds) -> {cpu.hl:#06x} "
          f"(want {want:#06x})")

    # ==================================================================
    # Case 2b: walk-direction witness (docs/spec-basic-arrdim-c.md §8 witness
    # 3). A 3-D array with three different bounds.
    #
    # Every other multi-dimensional case here is blind to the walk direction.
    # The tenant gets a pointer at subscript 0, the high end of the block, and
    # walks it downward. A wrong end or direction reads the subscripts (or the
    # bounds) in reverse: silent memory corruption, not an error, since the
    # resolve still succeeds and lands inside the array on the wrong element.
    # On equal bounds a reversed walk is arithmetically invisible, and equal
    # bounds are what the 41^3 and auto-dim (10,10,...) cases use. Case 2's
    # (2,3) is asymmetric but only 2-D, so it cannot separate a reversed walk
    # from a rotated one.
    #
    # Bounds (1,2,3) -> multipliers 1, 2, 6 and 2*3*4 = 24 elements:
    #   off(i,j,k) = i + 2*j + 6*k        (column-major)
    # A reversed subscript walk computes k + 2*j + 6*i; a reversed bounds walk
    # computes i + 4*j + 12*k. The probe points below tell all three apart:
    # (1,0,2) reads 13, 8 and 25 respectively.
    #
    # Not on a fresh machine: `K` is allocated alongside case 2's `C`, which
    # case 3 still resolves against. Arrays the tests share are state.
    # ==================================================================
    ix = alloc_bounds(m, s, 1, 2, 3)
    cpu = m.call("ary_alloc", b=ord("K"), c=0, a=2, ix=ix)
    ok_alloc3 = carry(cpu)
    fails += not ok_alloc3
    k_base = cpu.hl
    print(f"{'PASS' if ok_alloc3 else 'FAIL'} ary_alloc creates DIM K(1,2,3) "
          f"(CF={carry(cpu)}, desc={k_base:#06x})")

    k_data = k_base + 6 + 2 * 3          # header(6) + 3 bounds

    for (i, j, k) in [(1, 0, 2), (0, 1, 0), (0, 0, 1), (1, 2, 3), (0, 0, 0)]:
        set_subs(m, s, i, j, k)
        cpu = m.call("ary_resolve", b=ord("K"), c=0, a=2)
        off = i + 2 * j + 6 * k          # the column-major oracle, in Python
        want = k_data + off * 2
        ok = (cpu.hl == want) and (cpu.a == 0)
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'} K({i},{j},{k}) -> {cpu.hl:#06x} "
              f"(want {want:#06x}, off={off})")

    # The last element must be the last one inside the array: 24 elements *
    # 2 B = 48, so K(1,2,3) sits at data+46 and nothing may resolve past it. A
    # reversed bounds walk breaks this first (it would size the array 2*5*13
    # and read bounds 3,2,1 back).
    set_subs(m, s, 1, 2, 3)
    cpu = m.call("ary_resolve", b=ord("K"), c=0, a=2)
    ok_last = cpu.hl == k_data + 46
    fails += not ok_last
    print(f"{'PASS' if ok_last else 'FAIL'} K(1,2,3) is the LAST element "
          f"(data+46) -> {cpu.hl:#06x} (want {k_data + 46:#06x})")

    # One past each bound is still rejected at three dimensions.
    for (i, j, k) in [(2, 0, 0), (0, 3, 0), (0, 0, 4)]:
        set_subs(m, s, i, j, k)
        cpu = m.call("ary_resolve", b=ord("K"), c=0, a=2)
        ok = cpu.a == 1
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'} K({i},{j},{k}) over its bound -> "
              f"A=1 (got {cpu.a})")

    # ==================================================================
    # Case 2c: six dimensions (no cap on the dimension count). Bounds
    # (1,1,1,1,1,2) -> multipliers 1,2,4,8,16,32 and 96 elements. Five bounds
    # are equal on purpose: what matters is the dimension count past four, and
    # the differing last bound keeps the top multiplier honest.
    #
    # Tenant-side counterpart of the probe's `cap-8`/`use-8` rows: the engine
    # allocates, addresses and bounds an array of more than four dimensions.
    # ==================================================================
    ix = alloc_bounds(m, s, 1, 1, 1, 1, 1, 2)
    cpu = m.call("ary_alloc", b=ord("M"), c=0, a=2, ix=ix)
    ok_alloc6 = carry(cpu)
    fails += not ok_alloc6
    m_base = cpu.hl
    print(f"{'PASS' if ok_alloc6 else 'FAIL'} ary_alloc creates a SIX-dimension "
          f"M(1,1,1,1,1,2) (CF={carry(cpu)}, desc={m_base:#06x})")

    m_data = m_base + 6 + 2 * 6
    mult = [1, 2, 4, 8, 16, 32]
    for subs in [(1, 0, 1, 0, 0, 2), (0, 0, 0, 0, 0, 1), (1, 1, 1, 1, 1, 2)]:
        set_subs(m, s, *subs)
        cpu = m.call("ary_resolve", b=ord("M"), c=0, a=2)
        off = sum(v * mult[k] for k, v in enumerate(subs))
        want = m_data + off * 2
        ok = (cpu.hl == want) and (cpu.a == 0)
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'} M{subs} -> {cpu.hl:#06x} "
              f"(want {want:#06x}, off={off})")

    # The sixth dimension is still bounded (bound5 = 2).
    set_subs(m, s, 0, 0, 0, 0, 0, 3)
    cpu = m.call("ary_resolve", b=ord("M"), c=0, a=2)
    ok = cpu.a == 1
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} M(0,0,0,0,0,3) over bound5 -> A=1 "
          f"(got {cpu.a})")

    # The wrong-ndim check still fires at six (5 subscripts on a 6-D array).
    set_subs(m, s, 0, 0, 0, 0, 0)
    cpu = m.call("ary_resolve", b=ord("M"), c=0, a=2)
    ok = cpu.a == 1
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} M(0,0,0,0,0) wrong ndim (5 on a 6-D) -> "
          f"A=1 (got {cpu.a})")

    # ==================================================================
    # Case 2d: auto-dim past four subscripts is the size rule (spec §4.3). An
    # undeclared array touched with 5 subscripts auto-dims every bound to 10 ->
    # 11^5 = 161051 elements = 322102 B even at the narrowest element width,
    # which cannot fit a 16-bit byte count. The reference answers `Subscript
    # out of range` (characterization §3), so the tenant answers ARY_ERR=1
    # without walking a bound table.
    #
    # The probe rows (`auto-5d` and friends) run the whole statement, so this
    # case pins the allocator route on its own.
    # ==================================================================
    for n in (5, 6, 8):
        set_subs(m, s, *([1] * n))
        cpu = m.call("ary_resolve", b=ord("N"), c=0, a=2)
        ok = cpu.a == 1
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'} auto-dim N() at {n} subscripts -> "
              f"A=1 (subscript oor, not OOM) (got {cpu.a})")

    # Two-sided control: FOUR subscripts on an undeclared array is 11^4 * 2 =
    # 29282 B, under $FFFF, so the size rule must not fire and the request
    # reaches the allocator, where it dies of RAM (A=4). A shortcut written
    # `>= 4` rather than `> 4` reads A=1 here.
    #
    # A=4 is the reference's answer to exactly this program: `Q%(1,1,1,1)=1`
    # (the probe's `auto-4d-int` row) measures `Out of memory` on the VG-8020,
    # against `Subscript out of range` for the 5-subscript form.
    set_subs(m, s, 1, 1, 1, 1)
    cpu = m.call("ary_resolve", b=ord("P"), c=0, a=2)
    ok = cpu.a == 4
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} auto-dim P() at FOUR subscripts reaches "
          f"the ALLOCATOR -> A=4 (out of memory), not the size rule "
          f"(got {cpu.a})")

    # ==================================================================
    # Case 3: bound / negative / wrong-ndim dispositions (docs/keywords/DIM.md).
    # ARY_ERR codes (beside ARY_ERR in basic/sysvars.inc): 1 Subscript-oor, 2 Illegal-fn (negative).
    # ==================================================================
    cpu = resolve(3, 0)  # i=3 > bound0=2 -> Subscript out of range
    ok = cpu.a == 1
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} C(3,0) over bound0 -> A=1 (subscript "
          f"oor) (got {cpu.a})")

    cpu = resolve(0, 4)  # j=4 > bound1=3 -> Subscript out of range
    ok = cpu.a == 1
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} C(0,4) over bound1 -> A=1 (got {cpu.a})")

    cpu = resolve(-1, 0)  # negative subscript -> Illegal function call
    ok = cpu.a == 2
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} C(-1,0) negative -> A=2 (illegal fn) "
          f"(got {cpu.a})")

    # wrong dimension count (1 subscript on a 2-D array) -> Subscript o.o.r.
    set_subs(m, s, 0)
    cpu = m.call("ary_resolve", b=ord("C"), c=0, a=2)
    ok = cpu.a == 1
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} C(0) wrong ndim -> A=1 (got {cpu.a})")

    # ==================================================================
    # Case 4: auto-dim on first reference (docs/keywords/DIM.md: undeclared array -> bound
    # 10 per dimension) + DIM/store round-trip via ary_alloc/ary_find.
    # ==================================================================
    m = make_machine()
    # Auto-dim: D(5) with no prior DIM -- ary_resolve creates it with ndim=1,
    # bound0=10.
    set_subs(m, s, 5)
    cpu = m.call("ary_resolve", b=ord("D"), c=0, a=2)
    ok_auto = cpu.a == 0
    fails += not ok_auto
    print(f"{'PASS' if ok_auto else 'FAIL'} D(5) auto-dims cleanly (A={cpu.a})")

    # D(11) on the same (now auto-dimmed to 10) array -> Subscript o.o.r.
    set_subs(m, s, 11)
    cpu = m.call("ary_resolve", b=ord("D"), c=0, a=2)
    ok_autobound = cpu.a == 1
    fails += not ok_autobound
    print(f"{'PASS' if ok_autobound else 'FAIL'} D(11) over auto-dim bound "
          f"10 -> A=1 (got {cpu.a})")

    # DIM E(3) as type 4 (single); ary_find must now see it.
    ix = alloc_bounds(m, s, 3)
    cpu = m.call("ary_alloc", b=ord("E"), c=0, a=4, ix=ix)
    ok_alloc_e = carry(cpu)
    fails += not ok_alloc_e
    print(f"{'PASS' if ok_alloc_e else 'FAIL'} ary_alloc DIM E(3) single "
          f"(CF={carry(cpu)})")

    cpu = m.call("ary_find", b=ord("E"), c=0, a=4)
    ok_e_exists = carry(cpu)
    fails += not ok_e_exists
    print(f"{'PASS' if ok_e_exists else 'FAIL'} ary_find sees the newly "
          f"DIM'd E(3) (CF={carry(cpu)})")

    # ==================================================================
    # Case 5: OOM disposition -- an allocation whose data would cross the
    # ceiling (min(HIMEM,TXTMAX)) returns CF clear + A=4, not FPERR
    # (the tenant has no such concept; basic/arrays.asm ary_engine_call maps
    # it).
    # ==================================================================
    m = make_machine()
    # Lower HIMEM to just above ARYBASE so even a modest array overflows.
    m.poke_w(s["HIMEM"], ARYBASE + 8)
    # bound0=1000 -> 1001 elements * 8B (double), far over
    ix = alloc_bounds(m, s, 1000)
    cpu = m.call("ary_alloc", b=ord("F"), c=0, a=8, ix=ix)
    ok_oom = (not carry(cpu)) and (cpu.a == 4)
    fails += not ok_oom
    print(f"{'PASS' if ok_oom else 'FAIL'} ary_alloc OOM under a tight "
          f"HIMEM ceiling -> CF clear, A=4 (CF={carry(cpu)}, A={cpu.a})")

    # ==================================================================
    # Case 5b: terminator-wrap guard. If data_end lands exactly on $FFFE/$FFFF,
    # the 2-byte terminator reservation wraps candidate_end to $0000/$0001,
    # which slips the ceiling sbc (compared against the wrapped value); two
    # unchecked 16-bit `inc hl` (no carry) would accept the alloc and let the
    # descriptor write + zero-fill corrupt top-of-RAM instead of raising OOM.
    # The terminator is reserved with a carry-checked `add hl,2 / jp c`. With
    # HIMEM=0 the ceiling is TXTMAX and the wrapped candidate is below any
    # ceiling, so only this guard can catch it (without it this case returns
    # CF set / A=0, a wrapped alloc).
    # data_end = TAIL + header(6+2*ndim=8) + data_bytes(1 elem * elsize 2) =
    # TAIL + 10, so TAIL=$FFF4 -> data_end=$FFFE (PRGEND=$FFF2); TAIL=$FFF5 ->
    # $FFFF. 65-B string elements widen the window.
    # ==================================================================
    for prgend, dend in ((0xFFF2, 0xFFFE), (0xFFF3, 0xFFFF)):
        m = make_machine()
        arybase = prgend + 2
        m.poke_w(s["PRGEND"], prgend)
        m.poke_w(s["ARYTAB"], arybase)  # re-anchor ARYTAB with PRGEND
        m.poke_w(s["HIMEM"], 0)        # ceiling = TXTMAX (the wrapped candidate slips it)
        m.poke_w(arybase, 0)           # empty array region: $0000 terminator at TAIL
        ix = alloc_bounds(m, s, 0)     # bound0=0 -> 1 element
        cpu = m.call("ary_alloc", b=ord("W"), c=0, a=2, ix=ix)
        ok_wrap = (not carry(cpu)) and (cpu.a == 4)
        fails += not ok_wrap
        print(f"{'PASS' if ok_wrap else 'FAIL'} ary_alloc terminator-wrap "
              f"(data_end={dend:#06x}) -> OOM not corruption "
              f"(CF={carry(cpu)}, A={cpu.a})")

    # ==================================================================
    # Case 5c: the size rule (docs/spec-basic-arrdim.md §3). An array whose
    # element data would not fit a 16-bit byte count is `Subscript out of
    # range` (A=1), not `Out of memory`: the reference bounds it before it
    # allocates, on the byte product, excluding the header
    # (docs/arrdim-vg8020-characterization.md §1.1-§1.3).
    #
    # The pair matters, not either row alone. Both rows have a ceiling far
    # above them (HIMEM untouched), so neither reaches the OOM path by
    # accident; they straddle $FFFF by one element. If the rule were dropped,
    # or applied one element early or late, exactly one of them flips.
    #   bound0=32766 -> 32767 elements * 2 = 65534 B  -- fits, not the rule
    #   bound0=32767 -> 32768 elements * 2 = 65536 B  -- overflows -> A=1
    # The `%`-width (2 B) form puts the boundary at the largest representable
    # bound, so the accepted row cannot be confused with a small allocation
    # that merely succeeded.
    # ==================================================================
    for bound, want, why in ((32766, 4, "65534 B fits -> falls through to OOM"),
                             (32767, 1, "65536 B overflows -> the size rule")):
        m = make_machine()
        ix = alloc_bounds(m, s, bound)
        cpu = m.call("ary_alloc", b=ord("S"), c=0, a=2, ix=ix)
        ok_sz = (not carry(cpu)) and (cpu.a == want)
        fails += not ok_sz
        print(f"{'PASS' if ok_sz else 'FAIL'} ary_alloc bound0={bound} -> A={want} "
              f"({why}; CF={carry(cpu)}, A={cpu.a})")

    # The same rule on the element product rather than the byte product:
    # ary_count_elems overflows on its own here (3 dims of 41 -> 68921 >
    # $FFFF). It is the other of the two sites and fails independently (spec
    # §5).
    m = make_machine()
    ix = alloc_bounds(m, s, 40, 40, 40)   # 41^3 = 68921 elements
    cpu = m.call("ary_alloc", b=ord("T"), c=0, a=2, ix=ix)
    ok_cnt = (not carry(cpu)) and (cpu.a == 1)
    fails += not ok_cnt
    print(f"{'PASS' if ok_cnt else 'FAIL'} ary_alloc 41^3 elements -> A=1 "
          f"(the element-product site; CF={carry(cpu)}, A={cpu.a})")

    # ==================================================================
    # Case 6: ary_engine, the tenant's dispatch entry (SUBROM_IDX_ARY), driven
    # through the ARY_OP..ARY_ERR param block directly. op=1 DIM:
    # allocate, then redim-check a repeat. op=0 RESOLVE: read the just-DIM'd
    # array's element address.
    # ==================================================================
    m = make_machine()

    def set_key(name0, name1=0):
        # ARY_KEY is a 16-bit BC round-trip cell: main writes it with
        # `ld (ARY_KEY),bc` (B=name0, C=name1, var_name_key's convention),
        # which stores [C][B], so word = name1 | (name0<<8). A manual poke must
        # write the same word.
        m.poke_w(s["ARY_KEY"], name1 | (name0 << 8))

    # DIM G(4) as type 2 (int).
    set_key(ord("G"))
    m.poke(s["ARY_TYPE"], 2)
    set_subs(m, s, 4)
    m.poke(s["ARY_OP"], 1)         # op = DIM
    m.call("ary_engine")
    ok_dim = m.peek(s["ARY_ERR"])[0] == 0
    fails += not ok_dim
    print(f"{'PASS' if ok_dim else 'FAIL'} ary_engine op=DIM: G(4) declares "
          f"cleanly (ARY_ERR={m.peek(s['ARY_ERR'])[0]})")

    # Re-DIM of the same array -> ARY_ERR=3 (Redimensioned array).
    m.poke(s["ARY_OP"], 1)
    m.call("ary_engine")
    ok_redim = m.peek(s["ARY_ERR"])[0] == 3
    fails += not ok_redim
    print(f"{'PASS' if ok_redim else 'FAIL'} ary_engine op=DIM: re-DIM G(4) "
          f"-> ARY_ERR=3 (got {m.peek(s['ARY_ERR'])[0]})")

    # RESOLVE G(2) hits the already-DIM'd descriptor (no auto-dim), giving a
    # real ARY_ADDR and ARY_ERR=0.
    set_subs(m, s, 2)
    m.poke(s["ARY_OP"], 0)         # op = RESOLVE
    m.call("ary_engine")
    err = m.peek(s["ARY_ERR"])[0]
    addr = m.peek(s["ARY_ADDR"] + 0)[0] | (m.peek(s["ARY_ADDR"] + 1)[0] << 8)
    ok_resolve = (err == 0) and (ARYBASE <= addr)
    fails += not ok_resolve
    print(f"{'PASS' if ok_resolve else 'FAIL'} ary_engine op=RESOLVE: G(2) "
          f"-> ARY_ERR=0, ARY_ADDR={addr:#06x} (err={err})")

    # RESOLVE G(9): out of range (bound0=4) -> ARY_ERR=1.
    set_subs(m, s, 9)
    m.poke(s["ARY_OP"], 0)
    m.call("ary_engine")
    err2 = m.peek(s["ARY_ERR"])[0]
    ok_oob = err2 == 1
    fails += not ok_oob
    print(f"{'PASS' if ok_oob else 'FAIL'} ary_engine op=RESOLVE: G(9) over "
          f"bound -> ARY_ERR=1 (got {err2})")

    # A different undeclared array via op=RESOLVE auto-dims (bound 10).
    set_key(ord("H"))
    m.poke(s["ARY_TYPE"], 2)
    set_subs(m, s, 7)
    m.poke(s["ARY_OP"], 0)
    m.call("ary_engine")
    err3 = m.peek(s["ARY_ERR"])[0]
    ok_autoh = err3 == 0
    fails += not ok_autoh
    print(f"{'PASS' if ok_autoh else 'FAIL'} ary_engine op=RESOLVE: H(7) "
          f"(undeclared) auto-dims cleanly (err={err3})")

    # ==================================================================
    # Case 7: ERASE (docs/spec-basic-arrays-slice2-erase.md §4.2). aeng_erase
    # (op=2): ary_find, then compact the descriptor list by sliding every
    # following descriptor + the $0000 terminator down over the erased one (the
    # moved terminator is the fix-up; no stored ARYEND). Not-found ->
    # ARY_ERR=2; type is part of the key. Descriptors are hand-built
    # (descriptor_bytes) with a distinct 16-bit marker in element 0, so a
    # surviving neighbour's data (not just its header) is asserted intact after
    # the LDIR compaction.
    # ==================================================================
    def peek_w(mm, a):
        b = mm.peek(a, 2)
        return b[0] | (b[1] << 8)

    def build_three(mm):
        """Three back-to-back int arrays A/B/C (each 1-D bound0=2, type 2),
        distinct element-0 markers. Returns the common stride."""
        dA, st = descriptor_bytes(ord("A"), 0, 2, [2])
        dB, _ = descriptor_bytes(ord("B"), 0, 2, [2])
        dC, _ = descriptor_bytes(ord("C"), 0, 2, [2])
        mm.poke(ARYBASE + 0 * st, dA)
        mm.poke(ARYBASE + 1 * st, dB)
        mm.poke(ARYBASE + 2 * st, dC)
        mm.poke(ARYBASE + 3 * st, b"\x00\x00")   # terminator
        mm.poke_w(ARYBASE + 0 * st + 8, 0xAAAA)   # A.elem0 (data starts at desc+8)
        mm.poke_w(ARYBASE + 1 * st + 8, 0xBBBB)   # B.elem0
        mm.poke_w(ARYBASE + 2 * st + 8, 0xCCCC)   # C.elem0
        return st

    def erase(mm, name0, dtype):
        mm.poke_w(s["ARY_KEY"], (name0 << 8))     # name1 = 0
        mm.poke(s["ARY_TYPE"], dtype)
        mm.poke(s["ARY_OP"], 2)                   # op = ERASE
        mm.call("ary_engine")
        return mm.peek(s["ARY_ERR"])[0]

    # -- erase the MIDDLE of three: A stays, C slides down over B --------
    m = make_machine()
    st = build_three(m)
    err = erase(m, ord("B"), 2)
    a_ok = (m.peek(ARYBASE)[0] == ord("A")) and (peek_w(m, ARYBASE + 8) == 0xAAAA)
    c_slid = (m.peek(ARYBASE + st)[0] == ord("C")) and (peek_w(m, ARYBASE + st + 8) == 0xCCCC)
    term_ok = peek_w(m, ARYBASE + 2 * st) == 0    # terminator moved down by one stride
    ok = (err == 0) and a_ok and c_slid and term_ok
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} ERASE middle: B freed, A intact@base, C+data "
          f"slid down, term relocated (err={err}, A={a_ok}, C={c_slid}, term={term_ok})")

    # -- erase the LAST of three: A,B stay, terminator lands after B -----
    m = make_machine()
    st = build_three(m)
    err = erase(m, ord("C"), 2)
    ab_ok = (m.peek(ARYBASE)[0] == ord("A") and peek_w(m, ARYBASE + 8) == 0xAAAA
             and m.peek(ARYBASE + st)[0] == ord("B") and peek_w(m, ARYBASE + st + 8) == 0xBBBB)
    term_ok = peek_w(m, ARYBASE + 2 * st) == 0
    ok = (err == 0) and ab_ok and term_ok
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} ERASE last: C freed, A/B+data intact, term "
          f"after B (err={err}, AB={ab_ok}, term={term_ok})")

    # -- erase the ONLY array: terminator lands at ARYBASE (no-arrays) ---
    m = make_machine()
    dA, st = descriptor_bytes(ord("A"), 0, 2, [2])
    m.poke(ARYBASE, dA)
    m.poke(ARYBASE + st, b"\x00\x00")
    err = erase(m, ord("A"), 2)
    ok = (err == 0) and (peek_w(m, ARYBASE) == 0)  # ARYBASE now the $0000 sentinel
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} ERASE only: A freed, terminator at ARYBASE "
          f"= no-arrays state (err={err}, term@base={peek_w(m, ARYBASE):#06x})")

    # -- not-found -> ARY_ERR=2, descriptors untouched ------------------
    m = make_machine()
    st = build_three(m)
    err = erase(m, ord("Z"), 2)
    untouched = (m.peek(ARYBASE)[0] == ord("A")
                 and m.peek(ARYBASE + 2 * st)[0] == ord("C")
                 and peek_w(m, ARYBASE + 3 * st) == 0)
    ok = (err == 2) and untouched
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} ERASE absent 'Z' -> ARY_ERR=2, list untouched "
          f"(err={err}, untouched={untouched})")

    # -- type-scoped key: ERASE A as type 8 does NOT match the int 'A' --
    m = make_machine()
    st = build_three(m)           # A/B/C are all type 2 (int)
    err = erase(m, ord("A"), 8)   # ask to erase the DOUBLE 'A' (distinct key)
    a_intact = (m.peek(ARYBASE)[0] == ord("A") and m.peek(ARYBASE + 2)[0] == 2
                and peek_w(m, ARYBASE + 8) == 0xAAAA)
    ok = (err == 2) and a_intact
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} ERASE type-scoped: A#(double) misses A%(int) "
          f"-> ARY_ERR=2, int A intact (err={err}, intact={a_intact})")

    # -- A string-typed key (type 1) never matches a numeric descriptor. A
    # default bare `A` is stored as type 8 (double); ex_erase forces a `$` name
    # to type 1, so ary_find must not match, else `ERASE A$` would
    # destructively free the numeric `A`.
    m = make_machine()
    dA, st = descriptor_bytes(ord("A"), 0, 8, [2])   # 'A' as DOUBLE (default bare)
    m.poke(ARYBASE, dA)
    m.poke(ARYBASE + st, b"\x00\x00")
    m.poke_w(ARYBASE + 8, 0x1234)                    # A.elem0 marker (double field low word)
    err = erase(m, ord("A"), 1)                      # string-typed key (type 1)
    a_intact = (m.peek(ARYBASE)[0] == ord("A") and m.peek(ARYBASE + 2)[0] == 8
                and peek_w(m, ARYBASE + 8) == 0x1234)
    ok = (err == 2) and a_intact
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} ERASE F1: string key (type 1) misses numeric "
          f"A (type 8) -> ARY_ERR=2, A intact (err={err}, intact={a_intact})")

    # ==================================================================
    # Case 8: numeric scalar relocation (docs/spec-basic-arrays-slice4b-
    # scalar-reloc.md): the insert-and-shift mechanism (§3a) + the FRETOP
    # collision math (§3a step 3/4), exercised through ary_engine's dispatch
    # entry (ARY_OP=4 SCALAR_FIND / 5 SCALAR_ALLOC, Q4), the same ABI surface
    # vars.asm's var_find_typed/var_alloc_or_find glue drives via
    # ary_engine_call. Moving the array block unconditionally and then
    # checking FRETOP would turn case 8e into a corrupting move instead of a
    # clean OOM; the "ARYTAB unchanged" assertion there catches it, not just
    # CF/ARY_ERR=4.
    # ==================================================================
    def scalar_find(name0, dtype, name1=0):
        set_key(name0, name1)
        m.poke(s["ARY_TYPE"], dtype)
        m.poke(s["ARY_OP"], 4)             # op = SCALAR_FIND
        m.call("ary_engine")
        return peek_w(m, s["ARY_ADDR"]), m.peek(s["ARY_ERR"])[0]

    def scalar_alloc(name0, dtype, name1=0):
        set_key(name0, name1)
        m.poke(s["ARY_TYPE"], dtype)
        m.poke(s["ARY_OP"], 5)             # op = SCALAR_ALLOC
        m.call("ary_engine")
        return peek_w(m, s["ARY_ADDR"]), m.peek(s["ARY_ERR"])[0]

    # -- 8a: find on an empty scalar region -> not-found (ARY_ADDR=0) -----
    m = make_machine()
    addr, err = scalar_find(ord("X"), 8)
    ok = (addr == 0) and (err == 0)
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'} SCALAR_FIND on empty region: not "
          f"found (ARY_ADDR={addr:#06x}, ARY_ERR={err})")

    # -- 8b: alloc creates the entry at the scalar base, zero-filled; ARYTAB
    # advances by stride (type+3=11 for a double); a second find sees the same
    # entry unchanged (no re-insert on a hit).
    m = make_machine()
    addr, err = scalar_alloc(ord("X"), 8)      # double, stride 11
    ok_new = (addr == ARYBASE) and (err == 0)
    fails += not ok_new
    print(f"{'PASS' if ok_new else 'FAIL'} SCALAR_ALLOC 'X#' creates at "
          f"ARYBASE (addr={addr:#06x}, err={err})")
    entry = m.peek(addr, 11)
    ok_entry = (entry[0] == ord("X") and entry[1] == 0 and entry[2] == 8
                and entry[3:] == bytes(8))
    fails += not ok_entry
    print(f"{'PASS' if ok_entry else 'FAIL'} 'X#' entry = "
          f"[name0][name1][type][value:8=0] ({entry.hex()})")
    new_arytab = peek_w(m, s["ARYTAB"])
    ok_arytab = new_arytab == ARYBASE + 11
    fails += not ok_arytab
    print(f"{'PASS' if ok_arytab else 'FAIL'} ARYTAB advanced by stride 11 "
          f"({new_arytab:#06x}, want {ARYBASE + 11:#06x})")
    addr2, err2 = scalar_find(ord("X"), 8)
    ok_refind = (addr2 == ARYBASE) and (err2 == 0)
    fails += not ok_refind
    print(f"{'PASS' if ok_refind else 'FAIL'} re-find 'X#' unchanged "
          f"(addr={addr2:#06x})")

    # -- 8c: insert-and-shift -- an existing array survives a scalar's
    # insertion (content, not just its new address). Array 'A' (int, 1-D
    # bound0=2) sits at ARYBASE; a scalar 'Z%' (stride 5) must shift the whole
    # array block up by 5 and leave its element-0 marker intact.
    m = make_machine()
    dA, stA = descriptor_bytes(ord("A"), 0, 2, [2])
    m.poke(ARYBASE, dA)
    m.poke_w(ARYBASE + stA, 0)             # array-region terminator
    m.poke_w(ARYBASE + 8, 0xBEEF)          # elem0 marker (data starts at +8)
    addr_z, err_z = scalar_alloc(ord("Z"), 2)   # int, stride 5
    ok_z = (addr_z == ARYBASE) and (err_z == 0)
    fails += not ok_z
    print(f"{'PASS' if ok_z else 'FAIL'} SCALAR_ALLOC 'Z%' inserted at the "
          f"old ARYBASE (addr={addr_z:#06x}, err={err_z})")
    new_base = peek_w(m, s["ARYTAB"])
    ok_shift = new_base == ARYBASE + 5
    fails += not ok_shift
    print(f"{'PASS' if ok_shift else 'FAIL'} ARYTAB (array base) shifted by "
          f"stride 5 ({new_base:#06x}, want {ARYBASE + 5:#06x})")
    a_name0 = m.peek(new_base)[0]
    a_elem0 = peek_w(m, new_base + 8)
    ok_content = (a_name0 == ord("A")) and (a_elem0 == 0xBEEF)
    fails += not ok_content
    print(f"{'PASS' if ok_content else 'FAIL'} array 'A' CONTENT survived "
          f"the shift (name0={chr(a_name0)}, elem0={a_elem0:#06x}, want beef)")
    # ary_find must now see 'A' at its new (shifted) address.
    cpu = m.call("ary_find", b=ord("A"), c=0, a=2)
    ok_find = carry(cpu) and (cpu.hl == new_base)
    fails += not ok_find
    print(f"{'PASS' if ok_find else 'FAIL'} ary_find locates shifted 'A' at "
          f"{cpu.hl:#06x} (want {new_base:#06x})")

    # -- 8d: FRETOP does not bound the scalar region -----------------------
    # The string-pool partition (docs/spec-basic-clearpool.md §3) bounds scalar
    # allocation by the pool floor, `min(HIMEM,TXTMAX)-POOLSIZE`, in
    # scv_ceil_try. GC compacts string bodies upward and moves FRETOP; it
    # cannot move that boundary, so a retry would re-run the same comparison
    # and there is none. A tight FRETOP is therefore irrelevant to a scalar
    # allocation, and no GC is provoked (FRETOP stays exactly where it was
    # poked).
    #
    # Restoring `ld hl,(FRETOP)` in scv_ceil_try turns this red: the alloc
    # would collide and the GC would move FRETOP to TXTMAX.
    m = make_machine()
    m.poke_w(s["HIMEM"], 0)                 # ceiling = TXTMAX
    m.poke_w(s["FRETOP"], ARYBASE + 8)      # would collide with 'Y#' (11 B)
    addr_y, err_y = scalar_alloc(ord("Y"), 8)
    ok_gc = (addr_y == ARYBASE) and (err_y == 0)
    fails += not ok_gc
    print(f"{'PASS' if ok_gc else 'FAIL'} SCALAR_ALLOC 'Y#' ignores a tight "
          f"FRETOP (addr={addr_y:#06x}, err={err_y})")
    ok_fretop = peek_w(m, s["FRETOP"]) == ARYBASE + 8
    fails += not ok_fretop
    print(f"{'PASS' if ok_fretop else 'FAIL'} ...and provoked NO GC -- FRETOP "
          f"untouched at {peek_w(m, s['FRETOP']):#06x} "
          f"(want {ARYBASE + 8:#06x})")

    # -- 8d2: the pool floor bounds it -------------------------------------
    # The converse of 8d, and the row that stays green if the ceiling were
    # deleted rather than moved. FRETOP is loose (TXTMAX, no collision there)
    # and POOLSIZE is set so the derived floor `min(HIMEM,TXTMAX)-POOLSIZE`
    # lands just above ARYBASE: the allocation must fail with ARY_ERR=4 (ERR 7
    # "Out of memory" main-side), not the string-space error, since a variable
    # that will not fit ran out of variable space. HIMEM=0 -> ceiling =
    # TXTMAX, so POOLSIZE = TXTMAX-(ARYBASE+4).
    m = make_machine()
    m.poke_w(s["HIMEM"], 0)
    m.poke_w(s["FRETOP"], s["TXTMAX"])      # loose: FRETOP cannot be the blocker
    m.poke_w(s["POOLSIZE"], s["TXTMAX"] - (ARYBASE + 4))
    before_pool = peek_w(m, s["ARYTAB"])
    addr_p, err_p = scalar_alloc(ord("P"), 8)
    ok_pool = (addr_p == 0) and (err_p == 4)
    fails += not ok_pool
    print(f"{'PASS' if ok_pool else 'FAIL'} SCALAR_ALLOC 'P#' blocked by the "
          f"POOL FLOOR with FRETOP loose -> ARY_ERR=4 "
          f"(addr={addr_p:#06x}, err={err_p})")
    ok_pool_notouch = peek_w(m, s["ARYTAB"]) == before_pool
    fails += not ok_pool_notouch
    print(f"{'PASS' if ok_pool_notouch else 'FAIL'} ...and left ARYTAB "
          f"UNTOUCHED ({peek_w(m, s['ARYTAB']):#06x})")

    # -- 8e: genuine OOM, no room at all. ----------------------------------
    # Asserts CF clear + ARY_ERR=4 and that ARYTAB did not move: nothing was
    # written or shifted (collision check before move, §3a step 3).
    m = make_machine()
    m.poke_w(s["HIMEM"], ARYBASE + 4)      # tight ceiling
    m.poke_w(s["FRETOP"], ARYBASE + 4)     # tight FRETOP too
    before = peek_w(m, s["ARYTAB"])
    addr_oom, err_oom = scalar_alloc(ord("Q"), 8)
    ok_oom = (addr_oom == 0) and (err_oom == 4)
    fails += not ok_oom
    print(f"{'PASS' if ok_oom else 'FAIL'} SCALAR_ALLOC 'Q#' exhausts the "
          f"chain -> ARY_ERR=4 (addr={addr_oom:#06x}, err={err_oom})")
    after = peek_w(m, s["ARYTAB"])
    ok_notouch = after == before
    fails += not ok_notouch
    print(f"{'PASS' if ok_notouch else 'FAIL'} OOM left ARYTAB UNTOUCHED "
          f"(before={before:#06x}, after={after:#06x})")

    # ==================================================================
    # Case 9: the elsize_from_type-driven scalar stride (scv_alloc/scv_find,
    # sub/arrays.asm) and the sg_walk_scalars GC-root descriptor offset
    # (sub/strheap.asm); see docs/spec-basic-arrays-slice4c-string-scalar-
    # unification.md §3a/§3b. Reverting the stride to raw "type+3" (a type=1
    # entry would stride 4 instead of 6) or the sg_walk_scalars visit offset
    # (entry+3 -> entry+2) turns the assertions below red.
    # ==================================================================
    # -- 9a: SCALAR_ALLOC of a string scalar (type=1) strides by --------
    # elsize_from_type(1)+3 = 6, not raw type+3 = 4; the fresh entry's 3-byte
    # value field ([len][ptr]) is zero-filled in full (a reverted "B=type"
    # zero-fill count would clear only 1 byte).
    m = make_machine()
    addr_s, err_s = scalar_alloc(ord("S"), 1)          # string, elsize 3
    ok_s = (addr_s == ARYBASE) and (err_s == 0)
    fails += not ok_s
    print(f"{'PASS' if ok_s else 'FAIL'} SCALAR_ALLOC 'S$' (type=1) creates "
          f"at ARYBASE (addr={addr_s:#06x}, err={err_s})")
    entry_s = m.peek(addr_s, 6)
    ok_entry_s = (entry_s[0] == ord("S") and entry_s[1] == 0
                  and entry_s[2] == 1 and entry_s[3:] == bytes(3))
    fails += not ok_entry_s
    print(f"{'PASS' if ok_entry_s else 'FAIL'} 'S$' entry = "
          f"[name0][name1][type=1][len=0][ptr=0] fully zero-filled 3 B "
          f"({entry_s.hex()})")
    arytab_s = peek_w(m, s["ARYTAB"])
    ok_stride6 = arytab_s == ARYBASE + 6
    fails += not ok_stride6
    print(f"{'PASS' if ok_stride6 else 'FAIL'} ARYTAB advanced by "
          f"elsize_from_type(1)+3=6, NOT raw type+3=4 "
          f"({arytab_s:#06x}, want {ARYBASE + 6:#06x})")

    # -- 9b: scv_find's skip walk (scvf_skip) over a string entry uses the
    # same elsize-driven stride: a numeric scalar allocated after a string one
    # must land 6 bytes past it, and both must re-SCALAR_FIND at their correct
    # (distinct) addresses.
    m = make_machine()
    scalar_alloc(ord("S"), 1)                          # 'S$' at ARYBASE, stride 6
    addr_n, err_n = scalar_alloc(ord("N"), 8)           # 'N#' double, stride 11
    ok_n_addr = (addr_n == ARYBASE + 6) and (err_n == 0)
    fails += not ok_n_addr
    print(f"{'PASS' if ok_n_addr else 'FAIL'} SCALAR_ALLOC 'N#' lands at "
          f"ARYBASE+6 (past the 6-byte string entry), not ARYBASE+4 "
          f"(addr={addr_n:#06x}, want {ARYBASE + 6:#06x})")
    addr_s2, err_s2 = scalar_find(ord("S"), 1)
    ok_refind_s = (addr_s2 == ARYBASE) and (err_s2 == 0)
    fails += not ok_refind_s
    print(f"{'PASS' if ok_refind_s else 'FAIL'} re-SCALAR_FIND 'S$' still "
          f"at ARYBASE (addr={addr_s2:#06x})")
    addr_n2, err_n2 = scalar_find(ord("N"), 8)
    ok_refind_n = (addr_n2 == ARYBASE + 6) and (err_n2 == 0)
    fails += not ok_refind_n
    print(f"{'PASS' if ok_refind_n else 'FAIL'} SCALAR_FIND 'N#' locates "
          f"it past the string entry's 6-byte stride (addr={addr_n2:#06x}, "
          f"want {ARYBASE + 6:#06x}) -- proves scvf_skip's own walk used "
          f"elsize_from_type, not raw type+3")

    # -- 9c: sg_walk_scalars (sub/strheap.asm) visits a string scalar's
    # descriptor at entry+3 (past [name0][name1][type]), not entry+2. Built
    # directly against sg_walk_scalars (skipping strheap_gc's sort/compaction):
    # a hand-built chain of [numeric 'N#'][string 'S$'], with 'S$'.ptr inside
    # the [OLD_FRETOP,CEIL) window and its [len][ptr] bytes chosen so that
    # reading one byte early (the entry+2 error: the type byte taken as "len",
    # the true [len][ptr_lo] as a bogus 2-byte "ptr") lands outside that
    # window. The MODE=0 (count) root tally is then 1 with the correct +3
    # offset and 0 with +2.
    m = make_machine()
    FRAME = 0x9500                      # scratch IX frame (strheap_gc's 22-byte
                                        # layout, strheap.asm `shc_have`); only
                                        # the fields the MODE=0 path touches
                                        # are seeded
    OLD_FRETOP = 0xE000
    CEIL = 0xF000
    STR_PTR = 0xE500                    # inside [OLD_FRETOP,CEIL); MODE=0 only
                                        # range-checks the ptr (sg_inrange)
    m.poke_w(FRAME + 0, OLD_FRETOP)     # +0 OLD_FRETOP
    m.poke_w(FRAME + 2, CEIL)           # +2 CEIL
    m.poke_w(FRAME + 4, 0)              # +4 N (count) = 0
    m.poke(FRAME + 20, 0)               # +20 MODE = 0 (count)
    entry_n = bytes([ord("N"), 0, 8]) + bytes(8)    # [name0][name1][type=8][val:8=0]
    entry_str = bytes([ord("S"), 0, 1, 5,
                        STR_PTR & 0xFF, (STR_PTR >> 8) & 0xFF])  # [S][0][1][len=5][ptr]
    m.poke(ARYBASE, entry_n)                        # 11 B numeric entry
    m.poke(ARYBASE + 11, entry_str)                 # 6 B string entry
    m.poke_w(s["ARYTAB"], ARYBASE + 11 + 6)          # scalar-region end
    m.call("sg_walk_scalars", ix=FRAME)
    count = peek_w(m, FRAME + 4)
    ok_walk = count == 1
    fails += not ok_walk
    print(f"{'PASS' if ok_walk else 'FAIL'} sg_walk_scalars visits exactly "
          f"1 root (the string entry's descriptor at entry+3) -- N={count}, "
          f"want 1 (a +3->+2 offset regression reads the TYPE byte as "
          f"[len] and the true [len][ptr_lo] as a bogus out-of-range ptr, "
          f"which sg_inrange rejects -> N would read 0)")

    # ary_mul16_checked skips the multiplier's leading 0 bits (a whole zero
    # high byte, then single bits). Contract: DE = low 16 bits of HL*DE, CF iff
    # the product needs more. Sweep the edges the skip creates: multiplier 0,
    # 1, a lone top bit in either byte, 255/256, all ones, against multiplicands
    # 0, 1, small, and big.
    import random
    rng = random.Random(20261105)
    mults = [0, 1, 2, 3, 7, 8, 11, 127, 128, 255, 256, 257, 0x7FFF, 0x8000, 0xFFFF]
    cands = [0, 1, 2, 10, 255, 256, 4095, 4096, 0x7FFF, 0x8000, 0xFFFF]
    pairs = [(a, b) for a in cands for b in mults]
    pairs += [(rng.randrange(65536), rng.randrange(65536)) for _ in range(300)]
    pairs += [(rng.randrange(65536), rng.randrange(16)) for _ in range(100)]
    bad = []
    for hl, de in pairs:
        cpu = m.call("ary_mul16_checked", hl=hl, de=de, ix=0x1234)
        p = hl * de
        got = (cpu.d << 8 | cpu.e, carry(cpu), cpu.ix)
        if got != (p & 0xFFFF, p > 0xFFFF, 0x1234):
            bad.append((hl, de, got))
    ok_mul = not bad
    fails += not ok_mul
    print(f"{'PASS' if ok_mul else 'FAIL'} ary_mul16_checked: {len(pairs)} pairs "
          f"(DE = low 16 of HL*DE, CF = overflow, IX kept){'' if ok_mul else ' first bad ' + repr(bad[:3])}")

    print()
    print("ALL PASS -- arrays slice-1+2+4b+4c split (sub/arrays.asm)" if not fails
          else f"{fails} CASE(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
