"""The three D-FOREIGNCHAN residuals Joost asked fixed (2026-12-10), measured on the VG-8020 + NMS 1200 against the
VG-8020 + this disk ROM, whole screens, the foreignbasic acceptance's runner:

  bsvwild   BSAVE / BLOAD of a wildcard name with too few arguments (the reference parses arguments first)
  wildq/s   OPEN in each mode, SAVE, LOAD, BLOAD of a name with `?` / `*`: Bad file name on the reference
  closefull a CLOSE whose flush fails (a full disk, built on the host): what the file is afterwards
  rndprint  PRINT # to a random file and to an input file
  loadr     LOAD ,R keeps the other open files open (tokenised and ASCII)
  posdcell  the five bytes of the H.POSD cell ($FEBC) after boot

    python3 -u scratchpad/fix3_probe.py [row ...]
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
import foreignbasic_acceptance as fa

mtd = fa.mtd
def full_disk():
    img = mtd.Fat12Image()
    img.add_file("HI", "TXT", b"Hello\r\n")
    n = (mtd.TOTAL_SECTORS - mtd.FIRST_DATA) // mtd.SEC_PER_CLUS - 1      # every cluster but HI.TXT's
    img.add_file("FILL", "DAT", b"\0" * (n * mtd.CLUSTER_BYTES))
    return img.finish()

ROWS = {
    "posdcell": ['FOR I=0 TO 4:PRINT HEX$(PEEK(&HFEBC+I));" ";:NEXT'],
    "bsvwild": ['BSAVE "*.BIN"', 'BSAVE "*.BIN",&HC000', 'BLOAD "*.BIN"', 'BSAVE "A?.BIN",&HC000,&HC001',
                'BLOAD "*"', 'PRINT "[E]"'],
    "closefull": ['PRINT DSKF(0)', 'OPEN "X.TXT" FOR OUTPUT AS 1:PRINT #1,"AB":CLOSE 1', 'PRINT "[1]"',
                  'PRINT #1,"CD"', 'CLOSE 1', 'PRINT "[2]"', 'FILES', 'OPEN "X.TXT" FOR INPUT AS 1:PRINT LOF(1):CLOSE',
                  'KILL "X.TXT":PRINT "[K]"'],
    "wildq": ['OPEN "A?.TXT" FOR OUTPUT AS 1:CLOSE', 'OPEN "A?.TXT" FOR INPUT AS 1', 'OPEN "A?.TXT" AS 1:CLOSE',
              '10 REM', 'SAVE "A?.BAS"', 'SAVE "A?.BAS",A', 'LOAD "A?.BAS"', 'BLOAD "A?.BIN"', 'FILES'],
    "wilds": ['OPEN "A*.TXT" FOR OUTPUT AS 1:CLOSE', 'OPEN "AB.T*" FOR OUTPUT AS 1:CLOSE', 'SAVE "B*"', 'FILES'],
    "rndprint": ['OPEN "R.DAT" AS 1 LEN=10', 'PRINT #1,"X"', 'CLOSE', 'OPEN "HI.TXT" FOR INPUT AS 2', 'PRINT #2,"X"',
                 'CLOSE', 'OPEN "R.DAT" FOR INPUT AS 1:PRINT LOF(1):CLOSE'],
    "loadr": ['10 LINE INPUT #1,A$:PRINT "[";A$;"]"', 'SAVE "R.BAS"', 'SAVE "S.BAS",A', 'NEW',
              'OPEN "HI.TXT" FOR INPUT AS 1', 'LOAD "R.BAS",R', 'CLOSE:OPEN "HI.TXT" FOR INPUT AS 1',
              'LOAD "S.BAS",R', 'CLOSE'],
}
fa.BOOT_DISKS["closefull"] = full_disk
for name in sys.argv[1:] or ROWS:
    lines = ROWS[name]
    if name in fa.BOOT_DISKS:                   # a host-built disk, but typed lines: run() boots it, types them
        pass
    ref, zb = fa.run(fa.REF, name, lines), fa.run(fa.ZB, name, lines)
    same = fa.norm(ref) == fa.norm(zb)
    print(f"{'SAME' if same else 'DIFF'}  {name}")
    print("  ref: " + fa.norm(ref).replace("\n", "\n       "))
    if not same:
        print("  zb:  " + fa.norm(zb).replace("\n", "\n       "))
