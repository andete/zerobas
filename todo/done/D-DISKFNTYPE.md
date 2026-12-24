- [x] **D-DISKFNTYPE — Without Disk BASIC, MKI$ / CVI and kin give error 13 here and 5 on the VG-8020**
      🎚️ TIER 6 — an error code, on the diskless target only; both refuse the call.
      🤖 **AUTONOMOUS** — measured by [`kmkcv.py`](../../probes/basic/spec/kmkcv.py) group FX ->
      [`KMC_run1.out`](../../evidence/KMC_run1.out); rules R-MKI-NODISK ... R-CVD-NODISK on the six pages: KMC FX 0,
      13, 26 (a string to MK*$) and 39, 46, 53 (a number to CV*). Without Disk BASIC the reference refuses the call
      with 5 after the argument is computed (its own error 11 still wins: `MKI$(1/0)` is 11 on both) and before its
      type is checked; zerobas checks the type first. On the DISK build both say 13, as the CF-3300 does.
      ➡️ When picked up: zerobas NODISK's MK*$ / CV* must raise 5 once the argument is evaluated, whatever its type.
      The acceptance is the six NODISK rules and the controls "without Disk BASIC the argument's type checked first
      (13) -- zerobas's" in [`kmkcv_controls.py`](../../probes/basic/spec/kmkcv_controls.py).
      Goldfish pass 1 (2026-11-24): also `S$=MKS$("A")` with S$ holding "XY" (KMC FY 12; rule R-MKS-KEEPS):
      13 here, 5 there; S$ keeps "XY" on both.
      ✅ DONE 2026-12-24 ([`mkcv_type.out`](../../evidence/mkcv_type.out), 22 calls on four machines): the type is looked at after the `)`,
      and a wrong one is 5 when no disk ROM has claimed the hooks, 13 otherwise. Fixed with it, on disk machines too: `MKI$("A"` without
      its `)` is error 2, as on both references (13 here before).
