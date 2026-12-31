5 REM paths for a picture file, with MSX-DOS 2; without it CALL MKDIR and the paths are errors   limit=300
10 ON ERROR GOTO 90
20 DIM A%(50):A%(0)=16:A%(1)=2:CALL MKDIR("DIR"):COPY A% TO "A.TXT"
30 READ N$:IF N$="END" THEN 70
40 E=0:COPY A% TO N$:LPRINT N$;" w";E;:E=0:COPY N$ TO A%:LPRINT "r";E:GOTO 30
50 DATA "DIR\A+B","DIR\N*.P","NO\N*","DIR\..","DIR\.","DIR\A B","DIR\LONGERNAME.PICT","DIR\\A","\\A","A.TXT\B","\","DIR\","DIR","..\A","DIR\..\..\A","H:A","H:DIR\A","A:\DIR\A","A:DIR\B","DIR/A","DIR\A:B"
60 DATA "END"
70 E=0:LFILES "DIR\":LPRINT E:E=0:LFILES:LPRINT E:END
90 E=ERR:RESUME NEXT
