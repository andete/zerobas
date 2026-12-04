import sys
E = {
 "tools/docs_tier.py": [
  ("  - todo/open/*.md, todo/done/*.md, TODO.md;\n",
   "  - todo/open/*.md, todo/done/*.md, todo/history/*.md (an item's moved-out history, 2026-12-04), TODO.md;\n"),
  ('re.compile(r"^todo/(?:open|done)/[^/]+\\.md$")', 're.compile(r"^todo/(?:open|done|history)/[^/]+\\.md$")'),
  ("todo/{open,done}/*.md, TODO.md, scratchpad/*.md)\"))", "todo/{open,done,history}/*.md, TODO.md, scratchpad/*.md)\"))"),
 ],
 "tools/gate_wt.py": [("todo/{open,done}/*.md, TODO.md, scratchpad/*.md)", "todo/{open,done,history}/*.md, TODO.md, scratchpad/*.md)")],
}
for f, pairs in E.items():
    s = open(f).read()
    for a, b in pairs:
        n = s.count(a)
        if n != 1: sys.exit(f"REFUSE {f}: anchor x{n}: {a!r}")
        s = s.replace(a, b)
    open(f, "w").write(s); print("edited", f)
