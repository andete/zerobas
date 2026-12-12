<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
# Disk ROM carve candidates (read-only scout, build of 2026-12-08, 59 B free in 3 runs)

Tools run: make basic-reloc (build/disk.rom), scratchpad/dupspan_disk.py (whole-label byte-identical spans: only
`3effc9` x5 and a few 3 B groups left, all already NET <= 0), scratchpad/disk_jr_route.py in a /tmp copy (206 jp
candidates, only 2 convert, both land in pad-before-pin: kernel-console.asm:~645 `jp lstout_body`, kernel-errtext.asm:~629
`jp k_77B8`; 2 B, pinned-entry stubs, not counted), a byte n-gram pass (diskngram-style, MIN 4..15) and an instruction
sweep for `call X / ret` (0 left), `ld a,0` (all 7 sites need the flags), `ld a,N / jp same` (0 repeated).
Conclusion: the cheap tail-merge / alias class is exhausted. What is left is helper-extraction of 8..11 B sequences:
real, but ~28 B in total, not 60-100.

## Candidates (bytes saved, risk low -> high)

1. fwd_drain / fdc_rd_drain -> `call fdc_wr_loop`   SAVES 8 (4 + 4)
   fat.asm:438-441 and kernel-dirsearch.asm:260-263 are `ld a,(FDC_STATUS) / bit 0,a / jr nz,self` (7 B), byte-for-byte
   the body of fdc_wr_loop (driver.asm:175, which ends in ret). Replace each by `call fdc_wr_loop` (3 B), delete the
   self labels (each referenced only by its own jr; checked by grep).
   Why safe: both fall straight into fwd_status / fdc_rd_status, whose first instruction reloads A from FDC_STATUS
   and whose `and` rebuilds the flags, so nothing the loop left is read. Not a per-byte loop (all 512 bytes are done;
   it waits for command end), so the 27 T of call/ret are outside the 32 us DRQ budget. Stack: one call level (+2 B),
   the same depth as the `call fdc_lostwin` that follows two instructions later, so no new maximum.
   Regions: fwd_drain $483B (run before $4C29 grows 16 -> 20), fdc_rd_drain $7990 (run before $7F7C grows 19 -> 23).
   No pinned label moves; both are mid-region. Keep the existing comments' meaning ("wait for command end").

2. `dir_index_fwr` entry in front of dir_index   SAVES 8 net (16 gross)
   Two sites do `ld de,(FWR_DIRSEC) / ld hl,(FWR_DIROFF) / call dir_index` (11 B): dout_dirpos (kernel-chanout.asm:113-115)
   and fmake_fcb_fill (kernel-errtext.asm:258-260). Add 2 loads (8 B) as a fall-in label directly above dir_index
   (kernel-errtext.asm:282; the line above is fcb_dirloc's `ret`, so the fall-in is legal) and make both sites
   `call dir_index_fwr` (3 B). Every other caller of dir_index keeps calling dir_index.
   Registers: identical (A = index, BC/DE/HL clobbered by dir_index as before; dout_dirpos stores A to (ix+25), fmake
   keeps its pop hl / ld (hl),a). Region split: dout_dirpos is at $586C (+8 in the run before $5C11), the helper
   lands in the $607C..$75A5 region beside fmake_fcb_fill ($75C4), net 0 there. Both of the helper's region
   neighbours are movable code, no pin crossed. The helper is not at a pinned address.

3. `ld (FAT_NAMEPTR),hl` fall-in above fat_dir_start   SAVES 3 net
   basic/fat-prim-body.inc:252-253 (fat_find) and :802-803 (fat_dir_create) both do `ld (FAT_NAMEPTR),hl / call
   fat_dir_start`. Add `fat_dir_start_n: ld (FAT_NAMEPTR),hl` immediately above fat_dir_start (disk/fat.asm:363,
   needs the preceding instruction to terminate; check) and make both `call fat_dir_start_n` (-3 B each, +3 B).
   fat_find's other callers (ff_name sets HL first) and the two other fat_dir_start callers (kernel-date.asm:601,
   kernel-filecmd.asm:368) are untouched. The fat-prim body is the disk's only includer (budget doc 3), so no
   main-ROM copy is affected; confirm DISK_BUILD only before editing the .inc.

4. Shared boot-environment tail (init.asm boot_sig_ok / kernel-basent.asm hsy_boot)   SAVES 4 net
   Both have `di / call page0_ram_in / call lay_page0_env / ld ix,(DPBLIST)` (11 B; boot_sig_ok+3 and hsy_boot+4).
   Make it a 12 B routine ending in ret, `call` it from both. Interrupts stay off and page 0 is RAM by then, the
   call pushes into page-3 stack RAM only. Weak (4 B) and it touches the boot path: only if a slice needs the last bytes.

5. NEG HL helper (xor a / sub l / ld l,a / sbc a,a / sub h / ld h,a)   SAVES 2 net
   Three sites (fat.asm:~196 rnp_flt, kernel-date.asm:335 hkmi_neg, runtime.asm:809 fbi_sign), all leave A = H.
   A 7 B routine and three 3 B calls: 18 -> 16. Only worth it if a fourth site appears.

6. hcc_entry / wrblk_fcbstate common `call root_pos_ix / ld (FWR_DIRSEC),de / ld (FWR_DIROFF),hl` (10 B at kernel-chanout.asm
   :592 and :619, both identical bytes since BDOS_DIRSEC = FWR_DIRSEC)   SAVES 3 net
   Needs an 11 B helper; only worth it with a third site.

Total identified: 8 + 8 + 3 + 4 + 2 + 3 = 28 B. The first two (16 B) are the clean ones.

## Examined and rejected (do not retry)
- FDC per-byte loops (fwd_wait/fdc_rd_wait, fwd_byte/fdc_rd_byte, fwd_blk/fdc_rd_blk): timed, already ruled out in D-FOREIGNBASIC.
- fwd_chk / fdc_rd_status (10 B common): the two continue with different commands (CMD_WRITE / CMD_READ) and fall into
  different bodies; a merge needs a flag, costs >= what it saves.
- fw_refuse / fw_io (`ld hl,16 / add hl,sp / ld sp,hl`, 5 B x2): reached by jump, the stack drop removes the return address,
  so it cannot be a call; each continues differently.
- `or (hl)` 4-byte-zero test (7 B x3-4: hdg_have, k47b2_nextbyte, hka_probe, wrblk_shrink): the helper pays 4 B at best, and
  k47b2_nextbyte is the ~750 T/byte transfer path (call+ret = speed tier violation).
- push bc/de/hl; di; call br_mainin_tmpl (innoe/dirio_in/const/lstout, 7 B x4): a call-based prologue puts the return
  address above the saved registers, the shared exit (dirioin_done) pops them in the wrong order; needs a rework of the exits.
- conout_emit_e / lstout_body (15 B common): lstout_body sits in a pad before pin $5474 and conout_emit_e is pinned at
  $7FD1 above the FDC window; merging costs a parameter register and a push/pop pair ~ the saving.
- `3effc9` x5 (bp_bad, sd_bad, bsw_err, ...): the callers are `jr`s that must stay local; dupspan_disk says NET -4.
- dsl_text_nl vs disk_crlf (3 B x2) and the "double track" text twins (14 B x2 inside choice_txt): strings printed linearly
  from their start; an alias of dsl_text_nl onto disk_crlf would need an equ defined above its first user (pasmo 0.5.3 assembles
  an equ used above its line as 0), 3 B at best.
- fat_find / fat_dir_create 14 B common prologue: continues into different loops; only the 3 B of candidate 3 is shareable.
- ld a,0 -> xor a (7 sites): every one keeps flags on purpose (comments say so); runtime.asm:122 returns the restored caller
  flags, so xor a would change them.

## Not a carve, but where the room is
Zero runs >= 3 B excluding the dead FDC window: 177 B in 25 holes, of which only 59 B are in the three runs >= 16 B
($4354 24, $4C19 16, $7F69 19). The rest (3..10 B holes at $4251, $44EF, $46E0, $4717, $4E75, $4E7D, $4FE4, $5049, $5468, $5538,
$55FA, $759E, $77B2 ...) are unusable for a 60-100 B routine unless call-entered code is moved to close them (the earlier
"defragment" step: dout_row_b, dwr_secidx, fw_refuse ...). Moving whole small ret-ended routines into the 5..10 B holes
and the freed space into the neighbouring run is the only source of tens of bytes left, and it needs pin-by-pin work.

## Unsure
- Candidate 3: need to confirm what precedes fat_dir_start (fat.asm:363) terminates, and that fat-prim-body.inc is assembled
  only into the disk ROM under DISK_BUILD (budget doc says one includer).
- Candidate 1: confirm with the gate that nothing relies on `fwd_drain` / `fdc_rd_drain` being a label (grep says only self-jumps).
- All savings are before pad-before-pin effects: a freed byte lands in the pad in front of the NEXT pin, so it only helps new
  code placed in that same region (regions: 1 -> run before $4C29 and run before $7F7C; 2 -> run before $5C11).
