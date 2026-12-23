- [ ] **D-READNUM — READ of a number takes twice the VG-8020's time**
      🎚️ TIER 1 — speed of ordinary programs (the charter), split off D-LINEPTR (filed 2026-12-23).
      🤖 **AUTONOMOUS** — a speed fix with the reference's results already recorded (`make readflt-acceptance`, `readerl`, `readvar`).
      MEASURED ([`readspeed_run.out`](../../evidence/readspeed_run.out), ticks for 300 items, the loop included, VG-8020 / ours): into `A%` 35/59,
      into `A` 47/66, into `A$` 36/38, the bare loop 14/15. So finding the item is level; the number is what takes the time.
      WHY: read_one_value copies the item to STRSCR byte by byte, then inp_num parses the copy. TO DO: parse it where it stands
      in the program. The copy, and with it RDV_MODE's second reader, go for a number; `DATA "5"` into a number stays Syntax error.
