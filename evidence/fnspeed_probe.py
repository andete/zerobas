#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long a DEF FN call takes: the VG-8020 against zerobas.

CLEAN-ROOM: a BASIC program times itself with TIME (both machines 50 Hz) and prints the count.

    python3 -u evidence/fnspeed_probe.py

Each row is 300 rounds, in ticks. `X=B` is the loop with a plain assignment.
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "evidence"), os.path.join(REPO, "probes", "lib")]
import flowspeed_probe as flow  # noqa: E402

ROWS = {    # name: (the DEF, the statement timed)
    "FNA(2)": ("DEFFNA(X)=X", "X=FNA(2)"),
    "FNA(B)=X*X+1": ("DEFFNA(X)=X*X+1", "Y=FNA(B)"),
    "FNN=5": ("DEFFNN=5", "X=FNN"),
    "FNC(1,2,3)": ("DEFFNC(X,Y,Z)=X+Y+Z", "W=FNC(1,2,3)"),
    "FNI%(K%)": ("DEFFNI%(X%)=X%+1", "J%=FNI%(K%)"),
    "FNA$(B$)": ("DEFFNA$(X$)=X$", "A$=FNA$(B$)"),
    "nested": ("DEFFNA(X)=X:DEFFNB(X)=FNA(X)", "Y=FNB(B)"),
    "X=B": ("X=1", "X=B"),
}
flow.C = {k: ['5 B=3:K%=3:B$="Q":' + d, "20 FORI%=1TO300:" + e + ":NEXT"] for k, (d, e) in ROWS.items()}

if __name__ == "__main__":
    flow.main()
