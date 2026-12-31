- [x] **D-PICNAMES — COPY of a picture file: some odd names are taken in another way than OPEN takes them**
      🎚️ TIER 5 — reason: only names that are wrong or too long show it.
      🤖 **AUTONOMOUS** — the sub-ROM reads the name itself; it should go the way of the disk ROM's own names. `COPY A% TO name`, then `COPY name TO A%`, errors:

      | | FS-A1GT | our turbo R | 2.20 | our cartridge |
      |---|---|---|---|---|
      | `..`, `.`, `A:` | 53 53, 56 53, 56 53 | 56 56 | 67 53 | 56 56 |
      | `A+B.PIC` | 56 56 | 56 56 | 56 56 | 67 53 |
      | `A B.PIC` | 56 56 | none | 56 56 | none |
      | `NEW.PICT` | 56 56 | none | none | none |

      On the turbo R also reading a directory (5), a name with `*` (56) and a file as a directory (74): ours says 53. Disk BASIC 1 is not measured yet.

      ✅ **CLOSED 2026-12-31**: BASIC's own name routine reads the name now, and on the turbo R MSX-DOS 2 opens the file by its path.
      [picname.msx2.bas](../../probes/basic/answers/picname.msx2.bas) and [picpath.tr.bas](../../probes/basic/answers/picpath.tr.bas): with and without MSX-DOS 2 as the originals.
