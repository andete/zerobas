- [ ] **D-CBIOSVENDOR — C-BIOS's source in zerobas instead of eight repack patches; retire the IPS / BPS files**
      🎚️ TIER 1 — Joost 2026-12-21: the next focus, before the MSX2 and higher BIOS calls (D-MSX2STAGE).
      🤖 **AUTONOMOUS** — unparked by Joost 2026-12-21: *"the next focus should be the build change (how we integrate
        C-BIOS) and then test and complete the msx2 and higher bios calls"*. That is also his word that zerobas holds and
        edits its own copy of C-BIOS's source (the copy is zerobas's; still never commit in ~/projects/cbios).
      📌 **JOOST 2026-12-21: the copy starts from C-BIOS 0.35 (fde59b7, released 2026-12-20)**, not the repack's
        c0c0b31: the ten cbios-repack patches are ported onto 0.35 once, in place.
      (Parked 2026-12-19 to 2026-12-21: *"let me come back to that later, file it, but parked"*.)
      (Filed 2026-12-19 after the cbios-disk-rom-5 hand-off, which found the C-BIOS pin a1be29b stale.)

      📍 **WHY (Joost):** a patch makes optimisations harder (each one a diff on top of diffs against C-BIOS's
        layout), and it gets worse with MSX2, MSX2+, ... support. The repack base is c0c0b31 (2026-11-23) while
        C-BIOS is at dc19880 (0.34): four weeks behind.
      🧭 **THE CHOICE SO FAR (Joost's option 3):** zerobas holds C-BIOS's source itself (a plain copy, not a
        subtree or a C-BIOS branch), edited in place and rebased by hand:
        - a file naming the upstream C-BIOS commit the copy is based on;
        - following C-BIOS: `git diff <base>..<new>` from C-BIOS applied with `-3`, then the base moves;
        - giving back: a diff of the copy against its base, which C-BIOS merges (instead of an inbox item C-BIOS
          rewrites from a patch);
        - BIOS layout and BASIC's islands change in one commit, gated together; CI no longer clones C-BIOS.
      🗑️ **ALSO RETIRE (Joost: "not convinced the ips bps patches are of use for anyone"):** dist/zerobas-main-eu.ips
        / .bps and tape/zerobas-tape-msx1.ips. Only zerobas's own tools read them: the openMSX installer loads the
        IPS as a load-time patch, make_dist rebuilds the ROM from it, precommit regenerates both and
        check_patch_freshness checks them. The installer would copy the built ROM instead, as make_dist ships.
      ➡️ **WHEN UNPARKED:** copy C-BIOS dc19880 (or newer) in; apply the eight cbios-repack patches with `-3`
        (the layout ones will need work: 0.34 moved code); point build_repacked_cbios.py, build_mainrom.py and CI
        at the copy; drop the IPS / BPS path; rewrite decision D1 in docs/cbios-repack-provenance.md, the
        README's shipping / provenance sections and cbios-repack/README.md; the FULL gate. Needs Joost's word
        that zerobas may hold and edit C-BIOS code (today: never commit in ~/projects/cbios -- unchanged, the
        copy is zerobas's).
