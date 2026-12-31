5 REM names for a picture file: COPY of an array to the name, then back; the errors   limit=300
10 ON ERROR GOTO 90
20 DIM A%(50):A%(0)=16:A%(1)=2:COPY A% TO "NEW.PIC":COPY A% TO "ABCDEFGH.PIC"
30 READ N$:IF N$="END" THEN END
40 E=0:COPY A% TO N$:LPRINT N$;" w";E;:E=0:COPY N$ TO A%:LPRINT "r";E:GOTO 30
50 DATA "..",".","A:",":","","A+B.PIC","A..B",".PIC","A B.PIC","A B","NEW.PICT","ABCDEFGHI.PIC","ABCDEFGHI","A.B.C","NEW .PIC","NEW. PIC"
55 DATA "NEW.P C","NEW.PIC ","NEW.PIC X"," NEW.PIC","N*.PIC","?EW.PIC","A;B","A,B","A/B","A=B","A<B","A|B","A[B","a.pic","CAS:A","LPT:","Z:A","1:A","A:B:C","NEW.PIC:","AB:C"
56 DATA "A:Q.PIC:","A:B:","A:QQ.P:C","QQ.P:C","A.BCD.E","A.BC.E","A.B.","A.","A: B"," B","B ","A:B.C:D","::","A::","A:.","A]B","A<B.C"
60 DATA "END"
90 E=ERR:RESUME NEXT
