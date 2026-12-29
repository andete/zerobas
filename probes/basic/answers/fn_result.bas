10 CLEAR 200:A$="HE"+"LLO":K$="CONST":DEF FNA$(X$)=A$:DEF FNB$(X$)=X$:DEF FNK$(X$)=K$:DEF FNO$(X$)=FNB$(X$):DEF FNP$(X$)=FNK$(X$):DEF FNQ$(X$)=FNA$(X$)+"z":DIM T$(3):T$(2)="ar":DEF FNT$(I)=T$(I):DEF FNZ$(X)=Z$:DEF FNY$(X$)=(X$)
20 LPRINT FRE("");:B$=FNA$("k"):LPRINT FRE("");
30 C$=FNK$("k"):LPRINT FRE("");
40 D$=FNO$("abc"):LPRINT FRE("");
50 E$=FNP$("abcd"):LPRINT FRE("");
60 F$=FNQ$("ab"):LPRINT FRE("");
70 G$=FNT$(2):LPRINT FRE("");
80 H$=FNZ$(1):LPRINT FRE("")
90 I$=FNB$(FNK$("x")):LPRINT FRE("");
100 J$=FNB$(FNB$(K$)):LPRINT FRE("");
110 L$=FNK$("a"+"b")+FNK$("c"):LPRINT FRE("");
120 M$=FNB$(K$+""):LPRINT FRE("");
130 IF FNK$("a")=FNA$("b") THEN LPRINT "?" ELSE LPRINT FRE("");
140 N$=FNY$("pqr"):LPRINT FRE("");
150 K$=FNK$("x"):A$=FNA$("y"):LPRINT FRE("")
160 LPRINT B$;C$;D$;E$;F$;G$;H$;I$;J$;L$;M$;N$;K$;A$
170 CLEAR 5:K$="CONST":DEF FNK$(X$)=K$:DEF FNB$(X$)=X$
180 ON ERROR GOTO 220:B$=FNK$("x"):LPRINT B$;FRE("");
190 C$=FNB$("abcdef"):LPRINT C$;FRE("")
200 MID$(B$,1)="k":LPRINT B$;K$;FRE("")
210 END
220 LPRINT "E";ERR;:RESUME NEXT
