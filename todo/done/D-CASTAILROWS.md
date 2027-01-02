- [x] **D-CASTAILROWS — The tokenised tape reader's failure exits have no row**
      🎚️ APPARATUS — a failure exit no row reaches.
      🤖 **AUTONOMOUS** — mechanical: find or add the rows.
      Of overflow/tapeprog.asm's exits only the header search (the Ctrl-STOP abort) is scored by a row; a TAPION /
      TAPIN failure in the data block, an unknown file id and CLOAD? of an $EA file are reached by no row in the
      battery. Moved here from a source comment (D-COMMENTSTYLE: comments say what the code does, not test
      coverage). Re-measure before acting: confirm with a grep over the probes which exits are reached.
      📏 **RE-MEASURED 2026-12-15:** of the four exits named above, two were already reached (castail's `cas-cut-link`,
        `cas-cut-body`: TAPIN failures inside the data) and two could not be reached at all: the search takes only the
        type its verb asked for ($D3 for CLOAD / CLOAD?, $EA for LOAD / RUN; basic_probe_castype.py measured the VG-8020
        doing the same), so `do_tape_prog`'s unknown-id and CLOAD?-of-$EA branches were dead and are gone (17 B of the
        overflow ROM's page 1); cas_verify's B4 now expects the step-over, with the echoed command as its witness.
        A new row `cas-cut-hdr` (a tape that ends after the header block) reaches `ctp_line`'s first exit, the link-low
        read, knife-proven (that exit redirected to Out of memory moves only this row; a knife on the search's exit or
        on the data TAPION's moves nothing). All three sides `<load-failed>`, back to a working prompt.
      ➡️ **LEFT: the data block's TAPION failure exit.** No `.cas` fixture reaches it: with nothing after the header
        the header read itself fails (the search's exit), and with any bytes after it C-BIOS's TAPION locks onto them.
        It needs a WAV tape with silence after the header block.
      ✅ **CLOSED 2026-12-30**: a tape with a header and then silence, ended by CTRL+STOP, for all seven statements that read a tape
      ([tapesilence_probe.py](../../probes/tape/tapesilence_probe.py), in `make tapeload-acceptance`): five originals and three of ours give the same.
