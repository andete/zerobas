- [x] **DOS Tier-2 regression: host unit test of the sector-0 read and handoff, plus a pinned A> screen** Host-unit-test the sector-0 read + handoff setup;
      pin the `A>` screen in `disk_probe_provider_dosboot.py`.
      🎚️ APPARATUS — a regression pin for the Tier-2 DOS-boot path
      🤖 **AUTONOMOUS** — host unit test + a pinned screen; no decision needed (marked 2026-12-05: its old marker came from TODO.md prose that followed its stub, not from the item)
      ✅ **DONE 2026-12-15.** The host test is `tests/test_bootrd.py` (in `make unit-test`): boot_rd's DSKIO request
        (read, drive A, one sector, sector 0, to $C000) and its answer for $EB / $E9 / other first bytes / a failed
        read; dos_handoff_keep's $C01E entry (CY set, DE $F368, HL $F323, $F338 / $F23B / $F237 / $F30D-E at the
        MSX-DOS defaults, BASENT_REQ = DOS_TRY) and the host's cells put back for a returning disk. Four knives
        (the $E9 compare, the sector number, the `scf`, the $F23B default) each turn it red. The A> screen needs no
        separate pin: dossession-acceptance (`probes/disk/disk_probe_dossession.py`; `disk_probe_provider_dosboot.py`
        was never tracked) compares every screen of an MSX-DOS session, the boot's A> first, against the CF-3300.
