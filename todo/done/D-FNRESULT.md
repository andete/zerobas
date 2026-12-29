- [x] **D-FNRESULT — A function's result was copied to the string space each time**
      🎚️ TIER 3 — edge case: only a program with little string space sees it.
      🤖 **AUTONOMOUS** — Found by new random programs: `DEF FNA$(X$)=A$` with A$ a constant took A$'s length from the string space at `B$=FNA$("k")`; on six originals it takes nothing. Only the function's own argument is copied there.
      ✅ **CLOSED 2026-12-29**: ours does the same now ([fn_result](../../probes/basic/answers/fn_result.out)).
