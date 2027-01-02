- [x] **D-DOS2QUOTENAME — MOVE to a name with a quote asks for the other disk before it refuses the name**
      🎚️ TIER 6 — reason: one drive as A: and B: only, a mistyped name, and the command fails either way.
      🤖 **AUTONOMOUS** — with B: in the drive, `MOVE B:C "X.TXT"` gives `Invalid pathname` at once on kernel 2.20. Ours asks for A:'s disk first, then gives the
      same error and asks for B: again. `COPY` and `REN` are right. Found by `random_msxdos2.py --swap`, seed 158. The turbo R's kernel has no free bytes left.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
