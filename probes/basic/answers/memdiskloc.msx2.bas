1 ' The RAM disk: LOC, EOF and LOF behind INPUT#, LINE INPUT# and INPUT$, when the item's end had to be looked for one byte further.
2 ' In DATA: / is CR, \ is LF, _ a space, ~ a quote; N reads a number, S a string, L a line, 1 one byte. The four characters are written by lines 30 to 40.
10 CALL MEMINI
20 READ A$,K$:IF A$="*" THEN END
30 OPEN"MEM:A" FOR OUTPUT AS#1:FOR I=1 TO LEN(A$):B$=MID$(A$,I,1):IF B$="/" THEN PRINT#1,CHR$(13);:GOTO 50
35 IF B$="\" THEN PRINT#1,CHR$(10);:GOTO 50
36 IF B$="~" THEN PRINT#1,CHR$(34);:GOTO 50
40 IF B$="_" THEN PRINT#1," "; ELSE PRINT#1,B$;
50 NEXT:CLOSE
60 OPEN"MEM:A" FOR INPUT AS#1:LPRINT A$;" ";K$;
70 FOR I=1 TO LEN(K$)
80 ON ERROR GOTO 200:C$=MID$(K$,I,1):X$="":Y=-9
90 IF C$="N" THEN INPUT#1,Y:GOSUB 180:LPRINT" N";Y;
100 IF C$="S" THEN INPUT#1,X$:GOSUB 180:LPRINT" S[";X$;"]";
110 IF C$="1" THEN X$=INPUT$(1,1):GOSUB 180:LPRINT" 1[";HEX$(ASC(X$));"]";
120 IF C$="L" THEN LINE INPUT#1,X$:GOSUB 180:LPRINT" L[";LEN(X$);"]";
130 ON ERROR GOTO 0:LPRINT LOC(1);EOF(1);LOF(1);
140 NEXT:LPRINT:CLOSE:GOTO 20
180 RETURN
200 LPRINT" ERR";ERR;:RESUME 130
300 DATA "5_E","N","5_E","N1","5_E","NS","5_E","NN","5_EF","N1","5_EF","N11","5_EF","NS","5_E,7","NSN"
310 DATA "5/E","N","5/E","N1","5/EF","N1","5/EF","N1S","A/B","S","A/B","S1","A/B","SS","A/BC","S1S","A/BC","SL"
320 DATA "5/\E","N","5/\E","N1","5_/E","N1","5__,E","N1","5__","N","5","N","5/","N","5,","N"
330 DATA "~A~B","S","~A~B","S1","~A~_BC","S1","~A~_BC","SL","A/B","L","A/B","L1","A/BC","LL"
340 DATA "*","*"
