"""D-NAMEWP: NAME (and COPY's date stamp) on a write-protected disk must raise 68, as on the references.

Each row: ERROR 68 first (the control: [ 68 ]), then the statement under ON ERROR, its ERR printed.
The disk is the read-only fixture openfail_probe.py uses.

    python3 -u scratchpad/namewp_probe.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import openfail_probe as of

of.CASES = {
    "name": of.prog("ERROR 68", 'NAME "HI.TXT" AS "HJ.TXT"'),
    "copy": of.prog("ERROR 68", 'COPY "HI.TXT" TO "HJ.TXT"'),
}

if __name__ == "__main__":
    sys.exit(of.main())
