<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The disk ROM's notebooks (archive)

The investigation notebooks and specs from building the disk ROM: how each piece was measured, specified and
signed off. They are kept as evidence, and source comments cite their sections, but they do not describe the
disk ROM as it is now. For that read [the disk ROM's documentation](../../../disk/docs/README.md). Four pages
that still describe the code now live in [docs/disk/](../../disk/): disk-code-home, openmsx-probing-toolbox,
oracle-artifacts and cbios-diskrom-status.

The index below is the old one, kept as it was.

The docs sort into genres ([cadence](../../documentation-deliverable.md)):
investigation **notebooks** distil settled contracts into **product specs**. Every
file in this directory is linked once below.

## Start here — how the disk ROM works now
- [disk-basic-hooks.md](disk-basic-hooks.md) — how a disk ROM plugs into MS-BASIC through the RAM hooks: entry, exits, the file block, the order of the hooks per statement, measured on the reference. The contract this ROM answers.
- [disk-code-home.md](../../disk/disk-code-home.md) — where each statement's work runs, the 35 hook cells this ROM claims, the shared FAT engine and the RAM it uses.
- [spec-diskrom-kernel.md](spec-diskrom-kernel.md) — the MSX-DOS-1 disk-ROM kernel ABI ($4030/$50A9/$5454 entries + the $F100–$F3FF resident work area).
- [expansion-protocol.md](expansion-protocol.md) — the expansion-ROM header, slot and DSKIO transport (Phase 1.5) and the reference's control flow (§8).
- zerobas BASIC's side of the hooks (in progress): [spec-main-mschain.md](../../spec-main-mschain.md).

## Reference — how things work / status
- [openmsx-probing-toolbox.md](../../disk/openmsx-probing-toolbox.md) — the emulator probing catalogue (reverse-replay, watchpoints, slot/VRAM reads, symbol load).
- [oracle-artifacts.md](../../disk/oracle-artifacts.md) — Tier-2 oracle artifact identity & provenance (hashes).
- [cbios-diskrom-status.md](../../disk/cbios-diskrom-status.md) — C-BIOS disk-ROM status; what a `cbios-disk` effort faces.
- [tier2-workarea-map.md](tier2-workarea-map.md) — the $F100–$F3FF DOS work area the disk ROM builds at boot.
- [tier2-alloc-order-findings.md](tier2-alloc-order-findings.md) — the CF-3300's cluster allocation order.
- [tier2-lstout-characterisation.md](tier2-lstout-characterisation.md) — BDOS `$05` LSTOUT, characterised.

## Disk BASIC — history (superseded by the hook convention; each carries a banner)
- [spec-diskbasic-verbs.md](spec-diskbasic-verbs.md) — the verb surface as built in 2026-07.
- [diskbasic-verb-coverage.md](diskbasic-verb-coverage.md) — the 2026-07 verb scoreboard and acceptance-gate scope.
- [diskbasic-option-surface.md](diskbasic-option-surface.md) · [spec-diskbasic-option-closure.md](spec-diskbasic-option-closure.md) — the option-surface sweep and its closure plan.
- [file-channel-protocol.md](file-channel-protocol.md) — the Phase-2 channel spike (the EXTEND choice).
- [spec-diskbasic-relocation.md](spec-diskbasic-relocation.md) · [spec-diskbasic-relocation-seam.md](spec-diskbasic-relocation-seam.md) · [spec-diskbasic-relocation-impl.md](spec-diskbasic-relocation-impl.md) — moving the verbs from main into the disk ROM.
- [spec-diskbasic-hook-rearchitecture.md](spec-diskbasic-hook-rearchitecture.md) — the 2026-09 plan to reach the disk verbs through the hooks.
- [autoexec-bas-spec.md](autoexec-bas-spec.md) — the first `AUTOEXEC.BAS` design.
- [diskbasic-acceptance-spec.md](diskbasic-acceptance-spec.md) · [diskbasic-bas-harness-spec.md](diskbasic-bas-harness-spec.md) — the `make diskbasic-acceptance` gate and the `.bas`-on-disk harness.

## MSX-DOS — the Tier-2 trail
- [tier2-STATE.md](tier2-STATE.md) — the DOS-boot hunt's resume board (2026-07; no longer updated).
- [provider-oracle-scope.md](provider-oracle-scope.md) — the big Phase-1.5 provider-oracle notebook (the §8.x trail; settled facts promote into spec-diskrom-kernel.md).
- [tier2-review-queue.md](tier2-review-queue.md) · [tier2-review-archive.md](tier2-review-archive.md) — judgment calls taken without per-step sign-off, and their reviewed history.
- [tier2-kernel-plan.md](tier2-kernel-plan.md) — the plan to host COMMAND.COM to `A>`.
- [tier2-architecture-audit.md](tier2-architecture-audit.md) — BIOS-agnostic disk ROM for C-BIOS (CF-3300 = oracle).
- [tier2-bdos-scope.md](tier2-bdos-scope.md) · [tier2-bdos-spec.md](tier2-bdos-spec.md) · [tier2-bdos-coverage.md](tier2-bdos-coverage.md) — BDOS sizing fork, the $0005-intercept spec, and the coverage scoreboard.
- [tier2-bdos-exerciser-spec.md](tier2-bdos-exerciser-spec.md) · [tier2-bdos-fcbread-spec.md](tier2-bdos-fcbread-spec.md) · [tier2-bdos-remaining-spec.md](tier2-bdos-remaining-spec.md) — the `BDOSX.COM` exerciser, the FCB-read cluster, the remaining functions.
- [tier2-autoexec-bat-harness-spec.md](tier2-autoexec-bat-harness-spec.md) · [tier2-cbios-bdos-selfcheck-spec.md](tier2-cbios-bdos-selfcheck-spec.md) — the `AUTOEXEC.BAT` harness and the C-BIOS self-check gate.
- [tier2-cbios-bdos-login-f347.md](tier2-cbios-bdos-login-f347.md) · [tier2-cbios-dosboot-autoexec-f340.md](tier2-cbios-dosboot-autoexec-f340.md) — two C-BIOS DOS root causes ($F347, $F340).
- [tier2-remediation-spec.md](tier2-remediation-spec.md) · [tier2-writepath-remediation-spec.md](tier2-writepath-remediation-spec.md) · [tier2-tierC-spec.md](tier2-tierC-spec.md) — the FDC-window and write-path remediations, the adversarial Tier-C suite.

## Milestone specs — clean-room provenance (cited from the `.asm` source; keep)
Each is the pre-implementation spec for one landed milestone; the source files cite
them as the clean-room paper trail, so they are provenance, not stale scaffolding.
- [tier2-a2-spec.md](tier2-a2-spec.md) · [tier2-a2b-spec.md](tier2-a2b-spec.md) · [tier2-a3-spec.md](tier2-a3-spec.md) · [tier2-a5-spec.md](tier2-a5-spec.md) — the `int_h` / interrupt-relocation arc.
- [tier2-m5.4-spec.md](tier2-m5.4-spec.md) · [tier2-m5.6-spec.md](tier2-m5.6-spec.md) · [tier2-m6-spec.md](tier2-m6-spec.md) · [tier2-m8-spec.md](tier2-m8-spec.md) — COMMAND.COM-load, segment-switch hooks, work-area build, CONOUT.
- [tier2-f338-default-spec.md](tier2-f338-default-spec.md) · [tier2-gdate-spec.md](tier2-gdate-spec.md) · [tier2-phase1-spec.md](tier2-phase1-spec.md) — the DOS-default / date-path / work-area-clear slices.
- [tier2-conin-spec.md](tier2-conin-spec.md) · [tier2-oi3-spec.md](tier2-oi3-spec.md) — console input; the leftover BASIC banner before the DOS sign-on.
- [tier2-m15-spec.md](tier2-m15-spec.md) · [tier2-m17-spec.md](tier2-m17-spec.md) · [tier2-m18-spec.md](tier2-m18-spec.md) · [tier2-m19-spec.md](tier2-m19-spec.md) · [tier2-m20-spec.md](tier2-m20-spec.md) · [tier2-m21-spec.md](tier2-m21-spec.md) — STROUT, the SELDSK / CURDRV entries, directory search, the DIR footer, running a `.COM`.
- [tier2-m22-cpmver-spec.md](tier2-m22-cpmver-spec.md) · [tier2-m22b-conout53a7-spec.md](tier2-m22b-conout53a7-spec.md) · [tier2-m22b-slice2-reloc-spec.md](tier2-m22b-slice2-reloc-spec.md) — the console tier's page-1 entries and the relocation above the FDC hole.
- [tier2-m24-fclose-multicluster-spec.md](tier2-m24-fclose-multicluster-spec.md) · [tier2-m26-spec.md](tier2-m26-spec.md) · [tier2-m27-lstout-spec.md](tier2-m27-lstout-spec.md) · [tier2-m28-blockrandom-spec.md](tier2-m28-blockrandom-spec.md) — the write tier, delete / rename / random / absolute I/O, LSTOUT, block and random I/O.
- [tier2-m29-wrblk-position-cursor-spec.md](tier2-m29-wrblk-position-cursor-spec.md) · [tier2-m30-alloc-hint-spec.md](tier2-m30-alloc-hint-spec.md) · [tier2-m31-rdblk-randrecord-spec.md](tier2-m31-rdblk-randrecord-spec.md) — the WRBLK cursor, the allocation hint, RDBLK's random record.
- [tier2-m32-setrnd-char.md](tier2-m32-setrnd-char.md) · [tier2-m33-crbookkeeping-char.md](tier2-m33-crbookkeeping-char.md) · [tier2-m33-m32-fcb-position-spec.md](tier2-m33-m32-fcb-position-spec.md) — SETRND and the RDSEQ position write-back.
- [tier2-m34-wrseq-diskfull-spec.md](tier2-m34-wrseq-diskfull-spec.md) · [tier2-m35-m36-tierc-fixes-spec.md](tier2-m35-m36-tierc-fixes-spec.md) — disk-full onset; the Tier-C rename and past-EOF fixes.
