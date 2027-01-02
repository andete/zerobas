#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""oldedges_probe.py -- rare differences filed in the autumn, asked again after BASIC was rewritten for size (December 2026).

    python3 evidence/oldedges_probe.py > evidence/oldedges_probe.out@a5bdd1314

One line per case: same or DIFF, the end of the case, the VG-8020's screen, ours. CLEAN-ROOM: typed lines go in, the screen is read back.
"""
import concurrent.futures, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmstmt_probe import part
def d(k,inner): 
    s=inner
    for _ in range(k): s='MID$("Z",1)+('+s+')'
    return s
U="10 FOR I=0 TO 7:READ A:POKE &HD000+I,A:NEXT:DATA 33,0,209,52,201,0,0,0:DEFUSR=&HD000:POKE &HD100,0:ONERRORGOTO 30"
def t(e): return [U,"20 X="+e,"30 PRINT ERR;PEEK(&HD100)","RUN"]
C=[t('1+"X"+USR(0)'),t('1-"X"+USR(0)'),t('1+"X"+USR(0)+1'),t('"X"+1+USR(0)'),t('"X"*USR(0)'),t('1+("X"+USR(0))'),
 ['X$='+d(9,'"19"')+':PRINT X$'],['X$='+d(10,'"19"')+':PRINT X$'],
 ["10 ON ERROR GOTO 30",'20 PLAY"","BZ"',"30 PRINT ERR:RESUME 40",'40 ON ERROR GOTO 50:PLAY""',"45 PRINT 0:END","50 PRINT ERR","RUN"],
 ["10 ON ERROR GOTO 30",'20 OPEN ":" FOR OUTPUT AS #9',"30 PRINT ERR","RUN"],
 ['10 CLEAR 300:A$="AB"+"CD":B$=LEFT$(A$,3)+MID$(A$,2,2):C$=STRING$(3,"*")+SPACE$(2)+CHR$(65)','20 D$=HEX$(255)+OCT$(8)+BIN$(5):MID$(A$,2,1)="Q":I=INSTR(A$,"C"):E=(A$<B$):F$=A$','30 V=VAL("1.5"):X=FRE(""):Y=FRE(0):PRINT A$;F$;D$',"RUN"],
 ["10 Z!=1:POKE VARPTR(Z!),128:X=Z!*3:PRINT PEEK(VARPTR(X));PEEK(VARPTR(X)+1)","RUN"],
 ["10 ON ERROR GOTO 90","20 READ C","25 RESTORE 40:READ D:END","30 DATA 12X","40 DATA 1E99","90 PRINT ERR;ERL:RESUME NEXT","RUN"],
['A$="ABC"+"D":PRINT FRE(0)=FRE(2)'],['10 A$="ABC"+"D":PRINT FRE(0)=FRE(2);FRE(0)-FRE(2);FRE(2)-FRE(0)',"RUN"],['PRINT FRE(0)-FRE(0)']]
M=["Philips_VG_8020","zerobas_MSX1_EU"]
if __name__=="__main__":
  print("# command: python3 evidence/oldedges_probe.py")
  with concurrent.futures.ThreadPoolExecutor(2) as ex:
    a,b=ex.map(part,[(m,C) for m in M])
  for c,x,y in zip(C,a,b): print("same" if x==y else "DIFF",(c[-2] if len(c)>1 else c[0])[:60],"|",repr(x)[:70],"|",repr(y)[:70])
