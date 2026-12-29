10 CLEAR 200:DEF FNA$(X$)=X$+FNB$(X$+"-")+X$:DEF FNB$(X$)=X$+FNC$(X$)+X$:DEF FNC$(X$)=LEFT$(X$+"abcdef",3)+X$
20 A$=FNA$("A"+"B"):LPRINT A$
30 B$="PQ"+"R":LPRINT FNA$(B$);FNA$(B$+"1")
40 DEF FND$(X$,Y$)=X$+MID$(Y$+STRING$(FRE("")*0+3,X$),2)+Y$:LPRINT FND$("zz","y"+"Y")
50 DEF FNE(X$,Y$)=(X$<Y$+"")+2*INSTR(X$+Y$,Y$):LPRINT FNE("A","B"+"C");FNE("C"+"C","B")
60 FOR I=1 TO 40:A$=FNA$(MID$(STR$(I),2)):IF LEN(A$)=0 THEN PRINT 1
70 NEXT:LPRINT A$;FRE("")
