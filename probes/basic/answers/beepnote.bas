10 REM limit=170. The first note of a PLAY starts while the beep right behind it sounds: register 0 has the note's period then, else the beep's 85
20 DEFINT A-Z:FOR I=0 TO 9:READ A$:POKE &HD000+I,VAL("&H"+A$):NEXT:DEFUSR=&HD000:N=0:B=0
30 FOR W=0 TO 26:X=PLAY(0):T=TIME
40 IF TIME<T+9 THEN 40
50 FOR I=0 TO W:NEXT:PLAY"L1C":BEEP:U=USR(0):X=PEEK(&HD100):IF X=172 THEN N=N+1 ELSE IF X<>85 THEN B=B+1
60 BEEP:NEXT:LPRINT "the note's, in most places of a frame:";N>15;"  another period:";B
70 DATA F3,AF,CD,96,00,32,00,D1,FB,C9
