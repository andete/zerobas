import sys
p = "tests/test_loadrun.py"
s = open(p).read()
def r(a, b, n=1):
    global s
    if s.count(a) != n:
        sys.exit(f"REFUSE x{s.count(a)}: {a[:70]!r}")
    s = s.replace(a, b)
r('''def load(data, size, at, fail=()):''', '''def walk(m):
    """main's half since D-FOREIGNBASIC step 3 (2026-12-04): disk.rom answers 0 with END in CLPTR, and main's
    dpl_walk runs the sub ROM's lw_tenant (sub/loadwalk.asm, the old hdl_walk) before the commit. Run it here
    over the same RAM; return CLPTR as the commit sees it."""
    s = m.sym
    if m.mem[s["DISKOP_STATUS"]] == 0:
        w = D.Machine(D.SUB_ROM, D.SUB_SYM, rom_base=0)
        w.mem[0x8000:] = m.mem[0x8000:]
        w.call("lw_tenant")
        m.mem[0x8000:] = w.mem[0x8000:]
    return m.mem[s["CLPTR"]] | m.mem[s["CLPTR"] + 1] << 8


def load(data, size, at, fail=()):''')
r('''    m.call("hk_dpload")
    clptr = m.mem[s["CLPTR"]] | m.mem[s["CLPTR"] + 1] << 8''', '''    m.call("hk_dpload")
    clptr = walk(m)''')
r('''        m.call("hk_dpload")
        st = m.mem[s["DISKOP_STATUS"]]
        clptr = m.mem[s["CLPTR"]] | m.mem[s["CLPTR"] + 1] << 8''', '''        m.call("hk_dpload")
        st = m.mem[s["DISKOP_STATUS"]]
        clptr = walk(m)''')
r('''        m.call("hk_dpload")
        end = m.mem[s["CLPTR"]] | m.mem[s["CLPTR"] + 1] << 8''', '''        m.call("hk_dpload")
        end = walk(m)''', 2)
r("hdl_direct, disk/kernel.asm hdl_walk; hk_dpload hands over after the marker).",
  "hdl_direct; the walk is the sub ROM's lw_tenant since D-FOREIGNBASIC step 3, run here by walk();\n"
  "hk_dpload hands over after the marker).")
open(p, "w").write(s)
print("edited", p)
