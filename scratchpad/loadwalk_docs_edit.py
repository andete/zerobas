import sys
E = {
 "docs/keywords/LOAD.md": [(
  "  [disk/runtime.asm](../../disk/runtime.asm) reads it into place and\n  `hdl_walk` (disk/kernel.asm) checks its lines there — the same split as on\n  the CF-3300, whose whole sector loop runs on the disk ROM's side.\n",
  "  [disk/runtime.asm](../../disk/runtime.asm) reads it into place — the same split as on\n  the CF-3300, whose whole sector loop runs on the disk ROM's side. BASIC then checks its\n  lines there: `lw_tenant` in [sub/loadwalk.asm](../../sub/loadwalk.asm), called from main's\n  `dpl_walk` (in the disk ROM until 2026-12-04).\n")],
 "disk/driver.asm": [("; (hdl_scan, D-LOADBASE's first-line scan, is D-LOADDIRECT's hdl_walk now.)\n",
  "; (hdl_scan, D-LOADBASE's first-line scan, became D-LOADDIRECT's hdl_walk, now sub/loadwalk.asm.)\n")],
 "disk/kernel.asm": [("; hdl_scan (disk/driver.asm) beside them; hdl_direct + hdl_walk apply the same\n",
  "; hdl_scan (disk/driver.asm) beside them; hdl_direct + the walk (sub/loadwalk.asm) apply the same\n")],
 "todo/open/X-STEP-9-RE-OPENED-WITH-AN.md": [("then disk/kernel.asm `hdl_walk` applies",
  "then the walk (disk/kernel.asm `hdl_walk`; sub/loadwalk.asm `lw_tenant` since 2026-12-04) applies")],
}
for f, pairs in E.items():
    s = open(f).read()
    for a, b in pairs:
        if s.count(a) != 1: sys.exit(f"REFUSE {f}: x{s.count(a)} {a[:60]!r}")
        s = s.replace(a, b)
    open(f, "w").write(s); print("edited", f)
