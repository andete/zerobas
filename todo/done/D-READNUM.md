- [x] **D-READNUM — READ of a number takes twice the VG-8020's time**
      🎚️ TIER 1 — speed of ordinary programs (the charter), split off D-LINEPTR (filed 2026-12-23).
      🤖 **AUTONOMOUS** — a speed fix with the reference's results already recorded (`make readflt-acceptance`, `readerl`, `readvar`).
      MEASURED (ticks for 300 items, the loop included, VG-8020 / ours): into `A%` 35/59,
      into `A` 47/66, into `A$` 36/38, the bare loop 14/15. So finding the item is level; the number is what takes the time.
      WHY: read_one_value copies the item to STRSCR byte by byte, then inp_num parses the copy. TO DO: parse it where it stands
      in the program. The copy, and with it RDV_MODE's second reader, go for a number; `DATA "5"` into a number stays Syntax error.
      🔨 **FIXED -- CLOSED (2026-12-23)**: one sub-ROM call finds the item and VAL's parser reads it where it stands (sub/strheap.asm
        sh_read_num); nothing is copied, for a string neither. A whole number of up to four digits is worked out directly, for VAL and
        INPUT too. RDV_MODE is gone: `tgt_parse` leaves the target's own type in VARTYPE, for an array element as well.
        Now ([`readspeed_run.out`](../../evidence/readspeed_run.out)) `A` 47/47, `A%` 35/41, `A$` 36/38. 14 programs print what the VG-8020 prints
        ([`readnum_probe.out`](../../evidence/readnum_probe.out)).
