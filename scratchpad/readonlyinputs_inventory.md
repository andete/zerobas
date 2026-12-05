# D-READONLYINPUTS inventory (measured by static scan; heuristic, see method)

Method: `grep -rlE -- '-diska|-diskb|cassetteplayer|diska=|cassette=' probes tools scratchpad Makefile` gives 602 files (prose and Tcl mentions included). Each was classified by a scan of its non-comment code.

## (a) through omsx_repl (diska=/cassette= keyword): fixed centrally by the launcher copy: 264 files
by tree: probes 90, scratchpad 173, tools/Makefile 1
of which the file also copies or builds the image itself (type c, heuristic): 211; no copy seen: 53

## (b) builds its own openMSX command line (-diska/-diskb/-cassetteplayer literal): NOT fixed centrally: 188 files
by tree: probes 81, scratchpad 105, tools/Makefile 2
of which the file also copies or builds the image itself (type c, heuristic): 164; no copy seen: 24

## (c) already copy the image themselves (heuristic, within (a)+(b)): 375 files

## (other) mention the flags only in prose, Tcl prologue (`cassetteplayer insert/new`, `diska` swap), argparse defaults or build scripts that call tools/omsx_run: 149 files

Tcl-prologue mounts (`cassetteplayer insert {...}` in a `prologue=`) bypass the launcher's command line and are NOT copied by step 1.

## Probes that read an image back after a run (heuristic: the mounted variable is later opened/read): 57 files
- probes/disk/allocorder_acceptance.py  (dsk)
- probes/disk/bdosf37d_acceptance.py  (dsk)
- probes/disk/bdosunop_acceptance.py  (dsk)
- probes/disk/disk_probe_append.py  (dsk)
- probes/disk/disk_probe_bootenv.py  (dsk)
- probes/disk/disk_probe_closefail.py  (dsk)
- probes/disk/disk_probe_dossession.py  (dsk)
- probes/disk/disk_probe_filewrite.py  (dsk)
- probes/disk/disk_probe_format.py  (dsk)
- probes/disk/disk_probe_kill.py  (dsk)
- probes/disk/disk_probe_kill_wildcard.py  (dsk)
- probes/disk/disk_probe_maxfiles.py  (dsk)
- probes/disk/disk_probe_mkicvi.py  (dsk)
- probes/disk/disk_probe_name.py  (dsk)
- probes/disk/disk_probe_p1multi.py  (dsk)
- probes/disk/disk_probe_phydioerr.py  (dsk)
- probes/disk/disk_probe_printusing_file.py  (dsk)
- probes/disk/disk_probe_savedate.py  (dsk)
- probes/disk/seqwmode_acceptance.py  (dsk)
- scratchpad/aliasfield_probe.py  (tmp)
- scratchpad/aliaswrite_probe.py  (tmp)
- scratchpad/asavechan_probe.py  (dsk)
- scratchpad/bdosunop_probe.py  (dsk)
- scratchpad/bfiles_probe.py  (dsk)
- scratchpad/bigcopy_watch.py  (dsk)
- scratchpad/biosformat_probe.py  (dsk)
- scratchpad/bootcallf_probe.py  (dsk)
- scratchpad/bootdate_probe.py  (dsk)
- scratchpad/bsave_hook_probe.py  (dsk)
- scratchpad/bsvfull_probe.py  (dsk)
- scratchpad/bufinctl_measure.py  (dsk)
- scratchpad/buftag_probe.py  (dsk)
- scratchpad/cfcells_probe.py  (dsk)
- scratchpad/chanside_probe.py  (dsk)
- scratchpad/copymulti_probe.py  (dsk)
- scratchpad/copytime_probe.py  (dsk)
- scratchpad/dosram_probe.py  (dsk)
- scratchpad/dskibytes_probe.py  (DSK)
- scratchpad/fatbuf_probe.py  (dsk)
- scratchpad/fatres_b_probe.py  (dsk)
- scratchpad/fatstrad_probe.py  (dsk)
- scratchpad/fattag_probe.py  (dsk)
- scratchpad/fdcchan_probe.py  (dsk)
- scratchpad/loadrun_probe.py  (dsk)
- scratchpad/m2dirty_probe.py  (dsk)
- scratchpad/m5alloc_probe.py  (dsk)
- scratchpad/nmshost_probe.py  (dsk)
- scratchpad/p1wa_probe.py  (dsk)
- scratchpad/putcut_probe.py  (dk)
- scratchpad/readtab_probe.py  (dsk)
- scratchpad/s4wrmode_probe.py  (dsk)
- scratchpad/savefull_probe.py  (dsk)
- scratchpad/seqbugs_probe.py  (dsk)
- scratchpad/wahook_probe.py  (dsk)
- scratchpad/wboot_probe.py  (dsk)
- scratchpad/wpfile_fdc.py  (dsk)
- scratchpad/xp1nonexp.py  (dsk)

Finding: a read-back probe that mounts a non-scratch path will see the unwritten source after step 1. Probes that mount their own temp copy (every one that copies) are unaffected, because an image under scratch space is mounted as it is.

## (b) without any copy, in probes/ and tools/ (the real leakers not covered by step 1)
- probes/basic/basic_probe_cload_ondevice.py
- probes/basic/basic_probe_cas_leader_budget.py
- probes/basic/basic_probe_tape_save.py
- probes/disk/omsx_session.py
- probes/disk/disk_probe_dosdrvbx.py
- probes/disk/disk_probe_dskio.py
- tools/install-openmsx-machine.py

## (a) without any copy, in probes/ and tools/ (covered centrally; these were the ones that wrote fixtures)
- probes/basic/basic_probe_arylv.py
- probes/basic/basic_probe_inputary.py
- probes/basic/basic_probe_nxary.py
- probes/basic/basic_probe_nxlist.py
- probes/basic/basic_probe_readvar.py
- probes/basic/basic_probe_forvar.py
- probes/lib/probe_sides.py

## (b) file list, probes/ and tools/ only
- probes/basic/basic_probe_cload_ondevice.py
- probes/basic/basic_probe_cas_match_cf3300.py (copies)
- probes/basic/basic_probe_eofcas.py (copies)
- probes/basic/basic_probe_cas_ascii.py (copies)
- probes/basic/basic_probe_msgexact.py (copies)
- probes/basic/basic_probe_cas_verbs.py (copies)
- probes/basic/basic_probe_cas_options.py (copies)
- probes/basic/basic_probe_cas_verify.py (copies)
- probes/basic/basic_probe_cas_leader_budget.py
- probes/basic/basic_probe_cloadverr.py (copies)
- probes/programs/run_sessions.py (copies)
- probes/basic/basic_probe_tape_save.py
- probes/programs/run_programs.py (copies)
- probes/lib/probe_refcache.py (copies)
- probes/lib/omsx_run.py (copies)
- probes/lib/omsx_preflight.py (copies)
- probes/disk/allocorder_acceptance.py (copies)
- probes/disk/omsx_session.py
- probes/disk/disk_probe_files.py (copies)
- probes/disk/disk_probe_bload_disk.py (copies)
- probes/disk/disk_probe_closelist.py (copies)
- probes/disk/disk_probe_merge.py (copies)
- probes/disk/disk_probe_dosmode.py (copies)
- probes/disk/disk_probe_bufinctl.py (copies)
- probes/disk/disk_probe_provider_phydio.py (copies)
- probes/disk/disk_probe_write.py (copies)
- probes/disk/disk_probe_field.py (copies)
- probes/disk/disk_probe_maxfiles.py (copies)
- probes/disk/disk_probe_autoexec.py (copies)
- probes/disk/diskbasic_probe_filechannel.py (copies)
- probes/disk/disk_probe_fwrite.py (copies)
- probes/disk/disk_probe_dossession.py (copies)
- probes/disk/diskbasic_probe_files.py (copies)
- probes/disk/disk_probe_5e10.py (copies)
- probes/disk/disk_probe_nobasicreach.py (copies)
- probes/disk/disk_probe_save.py (copies)
- probes/disk/bdosf37d_acceptance.py (copies)
- probes/disk/disk_probe_option_hygiene.py (copies)
- probes/disk/disk_probe_wrblk_roundtrip.py (copies)
- probes/disk/disk_probe_save_bas.py (copies)
- probes/disk/disk_probe_seqmix.py (copies)
- probes/disk/disk_probe_load_embedded_nul.py (copies)
- probes/disk/disk_probe_format.py (copies)
- probes/disk/disk_probe_kill_wildcard.py (copies)
- probes/disk/disk_probe_boot.py (copies)
- probes/disk/disk_probe_load_disk.py (copies)
- probes/disk/disk_probe_vram_saveload.py (copies)
- probes/disk/disk_probe_fdcdi.py (copies)
- probes/disk/seqwmode_acceptance.py (copies)
- probes/disk/disk_probe_ctlout.py (copies)
- probes/disk/disk_probe_mkicvi.py (copies)
- probes/disk/disk_probe_dskf.py (copies)
- probes/disk/disk_probe_inputdollar.py (copies)
- probes/disk/disk_probe_open_device.py (copies)
- probes/disk/disk_probe_filewrite.py (copies)
- probes/disk/disk_probe_kill.py (copies)
- probes/disk/disk_probe_dosdrvbx.py
- probes/disk/disk_probe_closefail.py (copies)
- probes/disk/disk_probe_lstout_cbios.py (copies)
- probes/disk/disk_probe_save_ascii.py (copies)
- probes/disk/disk_probe_getput.py (copies)
- probes/disk/disk_probe_load_ascii.py (copies)
- probes/disk/disk_probe_files_wildcard.py (copies)
- probes/disk/disk_probe_geteject.py (copies)
- probes/disk/diskbasic_probe_format.py (copies)
- probes/disk/disk_probe_append.py (copies)
- probes/disk/disk_probe_bootenv.py (copies)
- probes/disk/disk_probe_wrblk_alt.py (copies)
- probes/disk/disk_probe_guard.py (copies)
- probes/disk/disk_probe_eof.py (copies)
- probes/disk/bdosunop_acceptance.py (copies)
- probes/disk/disk_probe_run_disk.py (copies)
- probes/disk/disk_probe_crossbios.py (copies)
- probes/disk/disk_probe_dskio.py
- probes/disk/disk_probe_fileread.py (copies)
- probes/disk/disk_probe_bdos.py (copies)
- probes/disk/diskbasic_probe_chancost.py (copies)
- probes/disk/disk_probe_printusing_file.py (copies)
- probes/disk/disk_probe_name.py (copies)
- probes/disk/diskbasic_probe_lof.py (copies)
- probes/bios/biosl_run.py (copies)
- tools/install-openmsx-machine.py
- tools/ram_atlas.py (copies)

## (a) file list, probes/ and tools/ only
- probes/basic/basic_probe_penderr.py (copies)
- probes/basic/basic_probe_diskalias.py (copies)
- probes/basic/basic_probe_arylv.py
- probes/basic/basic_probe_fldwidth.py (copies)
- probes/basic/basic_probe_casquote.py (copies)
- probes/basic/basic_probe_errtxt60.py (copies)
- probes/basic/basic_probe_lineerr.py (copies)
- probes/basic/basic_probe_castype.py (copies)
- probes/basic/basic_probe_casprdir.py (copies)
- probes/basic/basic_probe_screenerr.py (copies)
- probes/basic/basic_probe_nodiskopen.py (copies)
- probes/basic/basic_probe_inputary.py
- probes/basic/basic_probe_tanbig.py (copies)
- probes/basic/basic_probe_tapetail.py (copies)
- probes/basic/basic_probe_posdummy.py (copies)
- probes/basic/basic_probe_fcbhdr.py (copies)
- probes/basic/basic_probe_castail.py (copies)
- probes/basic/basic_probe_tmfp.py (copies)
- probes/basic/basic_probe_runtail.py (copies)
- probes/basic/basic_probe_lvfix.py (copies)
- probes/basic/basic_probe_fldary.py (copies)
- probes/basic/basic_probe_bloadrtail.py (copies)
- probes/basic/basic_probe_namegate.py (copies)
- probes/basic/basic_probe_lrvar.py (copies)
- probes/basic/basic_probe_expwrap.py (copies)
- probes/basic/basic_probe_namspc.py (copies)
- probes/basic/basic_probe_stmtpend.py (copies)
- probes/basic/basic_probe_tgtspc.py (copies)
- probes/basic/basic_probe_nxary.py
- probes/basic/basic_probe_listflt.py (copies)
- probes/basic/basic_probe_nxlist.py
- probes/basic/basic_probe_readvar.py
- probes/basic/basic_probe_wprotect.py (copies)
- probes/basic/basic_probe_locarg.py (copies)
- probes/basic/basic_probe_casrbrk.py (copies)
- probes/basic/basic_probe_blds.py (copies)
- probes/basic/basic_probe_forvar.py
- probes/basic/basic_probe_wszero.py (copies)
- probes/basic/basic_probe_lvsites.py (copies)
- probes/basic/basic_probe_lnblank.py (copies)
- probes/basic/basic_probe_cassave.py (copies)
- probes/basic/basic_probe_sysvarsweep.py (copies)
- probes/basic/basic_probe_tapionlead.py (copies)
- probes/basic/basic_probe_curgeo.py (copies)
- probes/basic/basic_probe_lptverb.py (copies)
- probes/basic/basic_probe_asciidigit.py (copies)
- probes/basic/basic_probe_width.py (copies)
- probes/basic/basic_probe_onerr0.py (copies)
- probes/basic/basic_probe_casbin.py (copies)
- probes/basic/basic_probe_dskmsg.py (copies)
- probes/basic/basic_probe_basicint.py (copies)
- probes/basic/spec/ramrec.py (copies)
- probes/lib/probe_sides.py
- probes/disk/disk_probe_bloadofs.py (copies)
- probes/disk/disk_probe_inpquote.py (copies)
- probes/disk/disk_probe_savetail.py (copies)
- probes/disk/disk_probe_endclose.py (copies)
- probes/disk/foreignbasic_acceptance.py (copies)
- probes/disk/disk_probe_nohash.py (copies)
- probes/disk/diskbasic_probe_nodiskerr.py (copies)
- probes/disk/disk_probe_bootkeys.py (copies)
- probes/disk/disk_probe_diskfre.py (copies)
- probes/disk/disk_probe_dskib.py (copies)
- probes/disk/disk_probe_loaddi.py (copies)
- probes/disk/disk_probe_bsavevar.py (copies)
- probes/disk/disk_probe_clearclose.py (copies)
- probes/disk/disk_probe_inputdn.py (copies)
- probes/disk/disk_probe_loadtail.py (copies)
- probes/disk/disk_probe_diskfull.py (copies)
- probes/disk/diskbasic_probe_copy.py (copies)
- probes/disk/disk_probe_fat_error_disposition.py (copies)
- probes/disk/disk_probe_recbig.py (copies)
- probes/disk/disk_probe_asavechan.py (copies)
- probes/disk/disk_probe_f37dterm.py (copies)
- probes/disk/disk_probe_putdir.py (copies)
- probes/disk/disk_probe_dout.py (copies)
- probes/disk/disk_probe_phydioerr.py (copies)
- probes/disk/disk_probe_asavedev.py (copies)
- probes/disk/disk_probe_p1multi.py (copies)
- probes/disk/diskbasic_probe_loc.py (copies)
- probes/disk/disk_probe_recauto.py (copies)
- probes/disk/disk_probe_wcache.py (copies)
- probes/disk/disk_probe_phydio.py (copies)
- probes/disk/disk_probe_namecase.py (copies)
- probes/disk/disk_probe_filesbare.py (copies)
- probes/disk/disk_probe_savedate.py (copies)
- probes/disk/diskbasic_probe_dskio.py (copies)
- probes/disk/disk_probe_drvinf.py (copies)
- probes/disk/disk_probe_callsystem.py (copies)
- probes/disk/disk_probe_filesnl.py (copies)
- tools/check_disk_mount.py (copies)

## scratchpad/ (historical probes, same classification) -- (a) 173, (b) 105, other 97; lists omitted, regenerate with the scan above

## What is mounted
- Tracked images: none. `git ls-files` lists no .dsk/.cas/.wav at all.
- Build outputs (gitignored `*.dsk`): `disk/test720.dsk`, `disk/empty720.dsk` (both 737280 bytes), made by `make test-dsk`; `tools/check_fixture_integrity.py` already regenerates and compares the directory.
- Probe-built images (`probes/disk/build_*_disk.py`, `--out` under temp), tapes built by cas_encode into scratch: small, own copies.
- External: the disk collection under `~/Documents/msx/msx/disks` (212 files, disks are 737280 bytes each) and tapes under `~/Documents/msx/msx/tapes` (largest mounted tape-type files about 20 MB WAV; one 274 MB .raw is not mounted); `$TAPECORPUS_DIR` (required by tools/gate_wt.py).

## Copy cost
720 KB disk image: 1.2 ms per copy (mean of 50). A 20 MB WAV: about 0.3 s (estimated from a measured 4.6 s for the 274 MB file). A launch itself takes seconds, so copy-per-launch is cheap; openMSX offers no read-only mount that still lets a program write to a disk (a read-only image is mounted write-protected, which is a different machine state), so the copy is the way.

## Leak measured
- Disk: `run_cases("National_CF-3300", ..., diska=<fixture>)` with a `SAVE`: the fixture hash changed with the old launcher, unchanged with the copy.
- Cassette: `CSAVE` onto a mounted `-cassetteplayer` .cas left the file byte-identical even with the old launcher (play mode does not record). Recording happens through `cassetteplayer new` in a Tcl prologue, to a path the probe names.


## Done and left (type b)
- Fixed mechanically: `probes/disk/omsx_session.py` (`OmsxRun.run_job_raw`, the `diska` mount; used by the disk acceptance probes).
- Left, listed above under (b): own command lines in individual probes (most already mount their own scratch copy, so they never touched a fixture; the 24 probes/tools files marked "no copy seen" need a per-file look), `probes/lib/omsx_run.py` (CLI `--cassette`, mounts through the refcache path), `tools/install-openmsx-machine.py`.
- Not covered by any command-line copy: Tcl-prologue mounts (`cassetteplayer insert`) and the `swap_image` swap in `omsx_session`.
