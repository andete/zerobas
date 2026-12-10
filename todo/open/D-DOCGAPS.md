- [ ] **D-DOCGAPS — Gaps found while writing the disk docs: what no measurement covers yet**
      🎚️ TIER 6 — every edge; a line moves up when a program is found to depend on it.
      🤖 **AUTONOMOUS** — each line is a black-box measurement against the CF-3300 (and the NMS 1200 where it has a
        probe row), then a gated row, then the page's "Not yet measured" line goes.
      🧭 JOOST 2026-12-10: "Any gaps we find while documenting should be filed?" -- yes. D-DISKROMGUIDE writes a page's
        "Not yet measured" list only after checking the spec pages, the `bdos-acceptance` rows and the items (open
        and done); every line left on a page is a line here, by page. A page's list and this item must agree.
      **bdos/** (first batch, 2026-12-10):
        - [FMAKE](../../disk/docs/bdos/FMAKE.md): FMAKE over a file that holds data -- are its clusters freed? (Ours
          truncates.) An explicit drive byte in +0.
        - [FOPEN](../../disk/docs/bdos/FOPEN.md): over an FCB pre-filled with other bytes; a middle extent of a file of
          three extents or more.
        - [FCLOSE](../../disk/docs/bdos/FCLOSE.md): of a file never opened.
        - [SFIRST](../../disk/docs/bdos/SFIRST.md): volume labels, directories, other attributes.
        - [SNEXT](../../disk/docs/bdos/SNEXT.md): without SFIRST first; after the FCB changed; after another file
          call between them.
        - [FREN](../../disk/docs/bdos/FREN.md): a wildcard set refused part-way (what is left); a write-protected
          disk; an explicit drive byte.
        - [FDEL](../../disk/docs/bdos/FDEL.md): a write-protected disk; an explicit drive byte.
      **bdos/**, the record functions (2026-12-10):
        - [WRSEQ](../../disk/docs/bdos/WRSEQ.md): inside a file (overwriting); a record size other than 0 at +14.
        - [RDSEQ](../../disk/docs/bdos/RDSEQ.md): a partial last record (the DTA's tail); past the first extent.
        - [SETRND](../../disk/docs/bdos/SETRND.md): past the first extent.
        - [RDRND](../../disk/docs/bdos/RDRND.md): record numbers with +35 / +36 set.
        - [WRRND](../../disk/docs/bdos/WRRND.md): the cluster words after a write to a multi-cluster file; a
          write-protected disk.
        - [RDBLK](../../disk/docs/bdos/RDBLK.md): a read crossing from a held WRSEQ sector into the disk.
        - [WRBLK](../../disk/docs/bdos/WRBLK.md): a write refused part-way on a write-protected disk.
        - [WRZER](../../disk/docs/bdos/WRZER.md): a full disk; a write-protected disk.
      **bdos/**, the console (2026-12-10):
        - [CONOUT](../../disk/docs/bdos/CONOUT.md): whether the references make the console checks for BASIC's
          $F37D calls (ours does not); per space or once for a TAB's count; the registers other than A.
        - [DIRIO](../../disk/docs/bdos/DIRIO.md): whether output makes the console checks (ours does not).
        - [CONIN](../../disk/docs/bdos/CONIN.md): Ctrl-C / Ctrl-S / Ctrl-P typed at it; keys of $80 and above; an
          echo at the right edge; whether CHGET / KILBUF see or clear the held key.
        - [DIRIN](../../disk/docs/bdos/DIRIN.md) / [INNOE](../../disk/docs/bdos/INNOE.md): a control key or a
          key of $80 and above -- do $07 and $08 differ?
        - [CONST](../../disk/docs/bdos/CONST.md): what empties the hold (a boot, CTRL+STOP, KILBUF).
        - [BUFIN](../../disk/docs/bdos/BUFIN.md): a full buffer; a maximum of 0 or 255; why Ctrl-X drops the next
          key.
      **bdos/**, the system functions (2026-12-10):
        - [TERM](../../disk/docs/bdos/TERM.md): under MSX-DOS itself; through $F37D with no BASIC.
        - [AUXIN](../../disk/docs/bdos/AUXIN.md) / [AUXOUT](../../disk/docs/bdos/AUXOUT.md): with an RS-232
          interface installed.
        - [LSTOUT](../../disk/docs/bdos/LSTOUT.md): ours with no printer ready (D-DISKCONTRACT gap 9 has it).
        - [SELDSK](../../disk/docs/bdos/SELDSK.md): a drive number past the last drive.
        - [ALLOC](../../disk/docs/bdos/ALLOC.md): a drive that is not there; an empty drive.
        - [SDATE](../../disk/docs/bdos/SDATE.md): February 29 in leap and other years; years before 1980 or
          past 2079.
        - [VERIFY](../../disk/docs/bdos/VERIFY.md): a sector that fails its read-back; the read order (the CF-3300
          reads back after a whole multi-sector write, ours after each sector).
        - [RDABS](../../disk/docs/bdos/RDABS.md) / [WRABS](../../disk/docs/bdos/WRABS.md): a sector past the end
          of the disk (the NMS 1200 does not answer).
      **bios/**, the disk BIOS entries (2026-12-10):
        - [DSKIO](../../disk/docs/bios/DSKIO.md): HL after a multi-sector write; a drive other than 0; a buffer in
          page 1 or across a page boundary; the faulty-disk codes on the NMS 1200.
        - [DSKCHG](../../disk/docs/bios/DSKCHG.md): which on-disk byte it compares (boot sector or FAT); a real swap
          to another format; what else restarts its count.
        - [GETDPB](../../disk/docs/bios/GETDPB.md): media bytes below $F8 and $FB; the CF-3300 beyond $F9.
        - [CHOICE](../../disk/docs/bios/CHOICE.md): whether any interface answers HL = 0.
        - [MTOFF](../../disk/docs/bios/MTOFF.md): the motor itself.
        - [DSKFMT](../../disk/docs/bios/DSKFMT.md): whether the data area and root are cleared; drive B.
      **hooks/** and **overview/**, the channel hooks (2026-12-10; the list carried over from disk-basic-hooks.md):
        - [file-channels](../../disk/docs/overview/file-channels.md): +5 of the block; the width of +6; how a `B:`
          device reaches NULO; which random-file statement causes which GETP; MERGE of an ASCII file; the chain's
          error cases (a missing file, a file already open).
        - [H.DGET](../../disk/docs/hooks/H.DGET.md): where the record lands for GET.
        - [H.NOFO](../../disk/docs/hooks/H.NOFO.md): the other registers on return.
        - [H.LOC](../../disk/docs/hooks/H.LOC.md) / [H.LOF](../../disk/docs/hooks/H.LOF.md): a random file.
      **hooks/**, the statements and the system (2026-12-10):
        - [H.FILE](../../disk/docs/hooks/H.FILE.md): LFILES's errors (a printer case waits for the printer).
        - [H.COPY](../../disk/docs/hooks/H.COPY.md): a disk filling up mid-copy; a write-protected disk; device names.
        - [H.DSKF](../../disk/docs/hooks/H.DSKF.md): an error raised with a file open.
        - [H.DSKI](../../disk/docs/hooks/H.DSKI.md): what sector −1 reads.
        - [H.DSKO](../../disk/docs/hooks/H.DSKO.md): a write-protected disk.
        - [H.RUNC](../../disk/docs/hooks/H.RUNC.md): which calls after the cold start the handler must ignore.
        - [H.FORM](../../disk/docs/hooks/H.FORM.md): the keys the dialogue takes besides the choices.
      **fixed/** (2026-12-10):
        - [$4025](../../disk/docs/fixed/4025.md): what FORMAT returns to MSX-DOS; the dialogue's other keys.
        - The ten boot-cluster stubs ([$402D](../../disk/docs/fixed/402D.md) and the rest) and
          [$607B](../../disk/docs/fixed/607B.md): whether anything after the boot calls them. This is D-PINWORTH's
          step 1; it answers both.
      **overview/** (2026-12-10):
        - [boot-and-init](../../disk/docs/overview/boot-and-init.md): H.RUNC on LOAD; the date question's format by
          locale; the references move their stack below each new STKTOP, ours does not.
        - [msx-dos](../../disk/docs/overview/msx-dos.md): AUTOEXEC.BAS after `A>BASIC`; MSX-DOS addressing B: on
          the one mechanism.
        - [hardware-and-driver](../../disk/docs/overview/hardware-and-driver.md): the other interfaces' controllers.
      ➡️ Likely first: FREN / FDEL on a write-protected disk (the everyday error, as D-WPFILE was), with BDOSXW's
        handler; then FMAKE over a file with data (COPY onto an existing name does it).
