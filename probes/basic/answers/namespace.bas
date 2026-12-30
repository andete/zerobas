1 REM Blanks in front of a list of subscripts, behind every kind of name
2 ON ERROR GOTO 900:DIM A(3),B$(3),C%(3),D!(3),E#(3),F1%(3),GG$(2,2):DEFSTR S:DIM S(3):A=1:B$="b":C%=3:D!=4:E#=5
10 A (2)=7:B$ (2)="q":C%  (2)=8:D! (2)=9:E# (2)=10:F1% (2)=11:GG$ (1,2)="gg":S (1)="s"
20 LPRINT A (2):LPRINT B$ (2):LPRINT C% (2):LPRINT D! (2):LPRINT E#  (2):LPRINT F1% (2):LPRINT GG$ (1,2):LPRINT S (1)
30 LPRINT B$ (2);
40 LPRINT B$ ("x")
50 LPRINT B$ (2)+"z";A (2)+1;C% (2)*2
60 X$=B$ (2):LPRINT X$:B$ (1)="w":LPRINT B$(1):IF B$ (2)="q" THEN LPRINT"yes"
70 LPRINT LEN(B$ (2));B$ (2)B$ (1);C% (2)C%;B$ 5
80 LPRINT B$ (B$;
90 LPRINT C% (B$;
100 SWAP B$ (1),B$ (2):LPRINT B$ (1):MID$(B$ (1),1)="v":LPRINT B$(1):LSET B$ (1)="u":LPRINT B$(1)
110 FOR I%=1 TO 2:LPRINT I% ;:NEXT I% :READ C% (1),B$ (3):LPRINT C% (1);B$ (3)
120 DATA 5,k
130 DEF FNA$ (X$)=X$+"!":LPRINT FNA$ ("f"):DEF FNB% (X%)=X% +1:LPRINT FNB% (2)
140 LPRINT VARPTR(B$ (1))-VARPTR(B$(1));INSTR(B$ (3),"k");CSNG (2);LEFT$ ("abc",2);CHR$ (65);HEX$ (255)
150 ERASE B$ :LPRINT"[";B$ (1);"]":LPRINT B$ [1];A [2]
160 LPRINT B$ ;C% ;D! ;E# :LPRINT B$ "x" C% "y":PRINT USING"!";B$ ;:LPRINT B$ =B$;C% =3
200 LPRINT"END":END
900 LPRINT"E";ERR;ERL:RESUME NEXT
