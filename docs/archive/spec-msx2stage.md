# Spec — staging C-BIOS's MSX2 / MSX2+ BIOS-call fixes in zerobas (D-MSX2STAGE)

**Status: BUILT (2026-12-21).** Joost, 2026-12-03: *"the prime goal is be able to use zerobas as a staging area for
fixes for the msx2 and higher bios calls, basic comes later."* Since 2026-12-27 these machines have BASIC too: there are no others.

## 1. The staging area

- **The source.** zerobas holds one copy of C-BIOS's source, [cbios/](../../cbios/) (based on 0.37, cbios/UPSTREAM).
  A fix to an MSX2 / MSX2+ BIOS call is an edit under `cbios/src/`.
- **The machines.** `make machines` builds every C-BIOS main ROM from that copy and installs each as
  `zerobas_<GEN>_<REGION>[_DISK]` ([variants.md](../variants.md)). The rows below use `zerobas_MSX2_EU_DISK`,
  `zerobas_MSX2_JP_DISK` and `zerobas_MSX2P_JP_DISK`: each reference has a drive, so each of these
  machines carries zerobas's disk ROM (Joost 2026-12-21).
- **The measurements.** The MSX2 spec probes (`probes/bios/spec/x*.asm` whose header names a [docs/msx2/](../msx2/index.md)
  page) run through `probes/bios/biosl_run.py --row msx2eu|msx2jp|msx2p`: the Philips NMS 8250, the Sony HB-F900 and
  the Panasonic FS-A1WSX against our matching machine, capture byte by capture byte.
- **The gate.** `make msx2stage-acceptance` ([probes/bios/msx2stage_acceptance.py](../../probes/bios/msx2stage_acceptance.py))
  runs every such probe on its three rows and compares each row's state with
  [tests/msx2stage-pin.txt](../../tests/msx2stage-pin.txt): SAME, DIFFERS, OURS-NO-READING (the probe never finished on
  C-BIOS) or REF-NO-READING (it never finished on the reference); DIFFERS carries the number of differing capture
  bytes, so a fix to one of several calls in a probe shows. A changed state turns it red: SAME to anything else is
  a regression; anything to SAME is a fix landing, moved into the pin with `--update` in the commit that made it.
  A moved count is reported, not gating: it is stable on one host but differs by a few bytes between this Mac's
  openMSX and CI's Linux one on some rows. Two probes that go through the clock chip (`xclk`, `xsubscr`) pin DIFFERS without a
  count: theirs moves from run to run. The references replay from
  tests/recorded/biosl_run.json; the gate takes about 20 s and runs in CI. `xsubbltd` and `xknj2` run
  through their own scripts, which build the disk image and the test font.
- **The work list.** The wrong and missing calls are fixed
  ([D-CBIOSMSX2FIX](../../todo/done/D-CBIOSMSX2FIX.md)). A row that turns DIFFERS is a regression; each row's docs/msx2 page says
  what differs.

## 2. The state

The pin is the state: `make msx2stage-acceptance` prints the count of each kind. No row is OURS-NO-READING. The three
REF-NO-READING rows are `xchkslz0` and `xchkslzd`: those references never return from CHKSLZ
([CHKSLZ](../msx2/main/CHKSLZ.md)). A DIFFERS row left now differs in registers and flags the call does not define, in timing, or
in something chosen; its docs/msx2 page says which.

## 3. The order

1. One fix at a time, smallest first (a no-op call such as TRIGHT): edit `cbios/src`, `make machines`, run the gate
   (`make msx2stage-acceptance ONLY=<probe>`), move the rows that turn SAME into the pin, commit.
2. A fix is offered to C-BIOS when its rows are SAME on all three references (zerobas is C-BIOS's staging area;
   the hand-off is Joost's).
3. Turbo R alongside (answer 5 below): zerobas's copy of C-BIOS has a turbo R build (`main_msxtr_jp`), checked by
   `make msxtr-acceptance`; what it lacks is in [D-CBIOSTURBOR](../../todo/done/D-CBIOSTURBOR.md).

## 4. Questions for Joost

**Answered 2026-12-21.** (1) and (2) are settled by D-CBIOSVENDOR: zerobas holds one copy of C-BIOS's source,
based on 0.35 (fde59b7), and the IPS / BPS patches are retired. (3) Yes: the ZB machines carry zerobas's disk ROM.
(4) `msx2stage-acceptance` joins the gate battery once it has rows. (5) Turbo R alongside MSX2: the split plans a
turbo R C-BIOS machine from the start. The patch-set parts of §2 (`cbios-repack/msx2/*.patch`) become edits to the
copy. The questions as asked:

1. **The pin.** The MSX2 ROMs build from the same commit (`c0c0b31`) as MSX1, so one bump moves both. Or should
   MSX2 track C-BIOS's newer `prepare-0.33` head on its own pin?
2. **Shipping.** Is the staging build internal only, or does it ship MSX2 IPS / BPS patches the way the MSX1
   main ROM does?
3. **The disk ROM.** Should the ZB machines carry zerobas's disk ROM? D-DISKMSX2HOST already hosts it on C-BIOS
   MSX2 EU and MSX2+ EU, without BASIC. This would make the MSX2 rows also a disk-host check.
4. **The gate.** Should `msx2stage-acceptance` join the battery once it has rows, or stay a run-on-request
   suite? It boots three references, but the reference cache serves them after the first run.
5. **Turbo R.** Your 2026-12-03 request named turbo R too. C-BIOS has no turbo R target, so staging its fixes
   means building one: a new C-BIOS machine, not a patch. Should that wait until the MSX2 / MSX2+ list is done?
