- [x] **D-FCBCHARS — A BDOS call with an impossible file name goes to the disk on ours; the originals refuse it first**
      🎚️ TIER 5 — reason: only a program that fills in such a name itself meets it, or `TYPE B:` on a machine with one drive (one question for the disk too many)
      🤖 **AUTONOMOUS** —
      FMAKE on six originals answers $FF when a letter of the FCB's name is a control character, `?` or one of `" + , . / : ; = [ ]`, and when the first letter is a
      blank ([fcbchars_probe.out](../../evidence/fcbchars_probe.out)). Ours refuses only `?` and makes the file.
      SFIRST, FOPEN and FDEL were asked on three originals with a blank first letter and with code 1: they too answer $FF, without touching the disk. Ours looks for the file.
      Not measured: these three with the other characters.
      The ten characters are already in the disk ROM, as `k56_sep`. A check before the drive is chosen takes about 40 bytes; the disk ROM is full, so room first (`tools/placer.py --need`).
      It also shows in `COPY A% TO "A:"` and `COPY A% TO "A+B"` with an original's BASIC and our disk ROM: a file is made where the maker's disk ROM gives error 67.
      When it is done, take picname.msx2 and picpath.tr out of SKIP in probes/disk/foreigndisk_acceptance.py.
      ✅ **CLOSED 2027-01-01**: `name_fcb` (disk/kernel-basent.asm) checks the name before the drive is chosen, for FOPEN, FCLOSE, SFIRST, FDEL, FMAKE, FREN (both names) and
      FSIZE. All seven were measured on six originals with every doubtful character (probes/disk/fcbodd_probe.py): 140 rows on five of our machines are as theirs, but for the
      accented letters of D-NAMECAPS. picname.msx2 and picpath.tr run in foreigndisk-acceptance now. The room came from sharing the two name comparisons and other small steps.
