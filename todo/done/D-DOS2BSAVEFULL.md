- [x] **D-DOS2BSAVEFULL — MSX-DOS 2: a BSAVE that finds the disk full leaves another file than 2.20**
      🎚️ TIER 6 — reason: a file that is of no use anyway, after an error the user sees.
      🤖 **AUTONOMOUS** — the rule is measured; what is missing is room in the Disk BASIC bank (2.31 has the least).
      📏 2027-01-01, kernels 2.20 and 2.31, 42 programs: when the bytes behind the 7-byte header do not fit, the file is the header and one
      Ctrl-Z, 8 bytes, and the rest of the disk stays free. Ours leaves the header alone, 7 bytes. With `,S` the originals write pieces as large
      as the free memory (14,871 bytes there), so a picture up to that size leaves 8 bytes too; ours writes pieces of 256 bytes and
      keeps those that did fit, which fills the disk.
      🔧 In `bs_7`'s two writes ([disk2/basbin.asm](../../disk2/basbin.asm)): by `dosq`, and on an error one byte 1Ah to the same handle before `dos_e`, about
      20 bytes. For `,S`: first one byte at the last place (seek, write 1), which takes the clusters or fails, then back to 7.
      Seeds that show it: `random_baddisk.py --hunt 394-394 220b`, `--hunt 197-197 220s`.
      ✅ **CLOSED 2027-01-01**: both as 2.20 now. The Disk BASIC bank was not full at all, the kernel is. `,S` goes through the free memory (FRE(0) less 512 bytes), so a
      picture is saved and loaded about five times faster, and a write that fails leaves the header and a Ctrl-Z ([35 rows](../../evidence/savefail_dos2.out)).
