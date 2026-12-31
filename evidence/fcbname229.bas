10 REM File calls through $F37D with a name that begins with character 229 (E5), 5, or 129 (81). After each call: A, the FCB's first two name bytes (rename: the new name's too), and for a search the two bytes in the DTA
20 CLEAR 900,&HBFFF:DEFINT A-Z:FOR I=0 TO 14:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000
30 READ K:IF K=0 THEN END
40 LPRINT "name ";HEX$(K):M$=CHR$(K)+"A         ":F=26:D=&HC400:GOSUB 800
50 F=22:T$="make":GOSUB 700:F=16:T$="close":GOSUB 710:F=15:T$="open":GOSUB 700
60 F=17:T$="search":GOSUB 700:GOSUB 760:F=35:T$="size":GOSUB 700
70 M$="?A         ":F=17:T$="search ?":GOSUB 700:GOSUB 760
80 M$="Z"+CHR$(K)+"         ":F=22:T$="make":GOSUB 700:F=16:T$="close":GOSUB 710:F=17:T$="search":GOSUB 700:GOSUB 760
90 M$="ZZ         ":F=22:T$="make":GOSUB 700:F=16:T$="close":GOSUB 710:GOSUB 750:POKE &HC311,K:POKE &HC312,66:FOR I=3 TO 11:POKE &HC310+I,32:NEXT:F=23:T$="rename to":GOSUB 710:LPRINT "  new: ";HEX$(PEEK(&HC311));" ";HEX$(PEEK(&HC312))
100 M$=CHR$(K)+"B         ":F=17:T$="search":GOSUB 700:GOSUB 760
110 GOSUB 750:POKE &HC311,89:POKE &HC312,89:FOR I=3 TO 11:POKE &HC310+I,32:NEXT:F=23:T$="rename from":GOSUB 710
120 M$="YY         ":F=17:T$="search":GOSUB 700:GOSUB 760
130 M$="???????????":F=19:T$="remove all":M$=CHR$(K)+"?         ":GOSUB 700:M$="Z?         ":GOSUB 700:M$="YY         ":GOSUB 700
140 GOTO 30
700 GOSUB 750
710 D=&HC300:GOSUB 800:LPRINT "  ";T$;":";A;" fcb ";HEX$(PEEK(&HC301));" ";HEX$(PEEK(&HC302)):RETURN
750 FOR I=0 TO 39:POKE &HC300+I,0:NEXT:FOR I=1 TO 11:POKE &HC300+I,ASC(MID$(M$,I,1)):NEXT:RETURN
760 IF A=0 THEN LPRINT "    dta ";HEX$(PEEK(&HC401));" ";HEX$(PEEK(&HC402)):RETURN ELSE RETURN
800 POKE &HC0F0,F:POKE &HC0F2,D AND 255:POKE &HC0F3,(D AND &HFF00)\256 AND 255:U=USR(0):A=PEEK(&HC0F6):RETURN
950 DATA 3A,F0,C0,4F,ED,5B,F2,C0,CD,7D,F3,32,F6,C0,C9
960 DATA &HE5,5,&H81,0
