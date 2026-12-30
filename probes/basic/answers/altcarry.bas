10 ' The carry of the spare register pair AF' when BLOAD ,R starts a program: loaders subtract with it.
20 CLEAR 200,&HCFFF:DEFINT A-Z
30 FOR I=0 TO 9:READ A$:POKE &HD000+I,VAL("&H"+A$):NEXT
40 BSAVE"K.BIN",&HD000,&HD010
50 FOR I=1 TO 3:POKE &HD00F,9:BLOAD"K.BIN",R:LPRINT"CARRY";PEEK(&HD00F):NEXT
60 ' ex af,af' / ld a,0 / adc a,a / ld ($D00F),a / ex af,af' / ret
70 DATA 08,3E,00,8F,32,0F,D0,08,C9,00
