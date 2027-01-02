- [x] **D-ZERODIGITS — a zero's digit bytes through `/`, `-` and an exponent-$80 single: kept on the VG-8020, not here**
      (Found 2026-12-16 while closing D-ZEROMUL.)
      🎚️ TIER 6 — the value agrees on both machines; only the result's bytes (USR / VARPTR) differ.
      🤖 **AUTONOMOUS** — measured by [`kops.py`](../../probes/basic/spec/kops.py) (group ZM) ->
      [`KOP_run1.out`](../../evidence/KOP_run1.out). Nine of 43 cases still differ after D-ZEROMUL (zero products):
      - KOP ZM 6-11: a single poked to exponent byte $80 (`POKE VARPTR(Z!),128`, digits 12 34 56) is not a zero to
        the VG-8020's multiply: `Z!*Y` gives 80 + the product's digits (×3: 80 37 03 68; ×2.5: 80 30 86 40; ×7.25#:
        80 89 50 56, both orders). zerobas gives a clean zero.
      - KOP ZM 39, 40: `Z!/Y!` and `Z#/Y#` with an exponent-0 dividend keep the dividend's digit bytes there.
      - KOP ZM 42: `Z#-0#` keeps Z#'s digit bytes there (`Z!+0!` is 8 zero bytes on both: ZM 41).
      None is reachable from a program that does not POKE a variable or USR a FAC; same family as D-ZEROMUL.
      ➡️ When picked up: measure `+` / `-` on exponent-0 operands of each type both orders before choosing a rule;
      main ROM room is tight (the pad before PTRGET holds D-ZEROMUL's 111 B).
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept: no program is known that sees it. One that does gets an item of its own.
