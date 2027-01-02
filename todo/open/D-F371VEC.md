- [ ] **D-F371VEC — Vectors $F371 / $F374 read $C9 on zerobas; the CF-3300 holds JP $F327 / JP $F32C**
      🎚️ TIER 6 — every error: no caller measured. Raise it if any software is found reading or calling either vector.
      🏗️ **JOOST 2026-11-28: *"Leave unwritten, file it"*** — after *"Measure callers first"* found none.
      MEASURED 2026-11-28 (D-COPYSLOW; [vectors_probe.py](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/vectors_probe.py),
      [AE_vectors.out](../../evidence/AE_vectors.out)): the CF-3300 has $F371 = JP $F327 and $F374 = JP $F32C at A>
      and at Ok, two 5-byte stubs in $F327-$F335 written once at boot (docs/ram-atlas.md); zerobas leaves both C9.
      [f371_probe.py](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/f371_probe.py) ([AE_f371.out](../../evidence/AE_f371.out)) counted the
      reads of both vectors over the standard 24-step MSX-DOS session: read only during boot (the CF's own, 2-4 reads
      beyond the RAM check), never by any DOS command nor by `BASIC`.
      🤖 **AUTONOMOUS** — re-measure: the disk game corpus with the same read count; a reader found reopens the question
      to Joost (write JP vectors to a zerobas RET, or real stubs).
