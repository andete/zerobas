5 REM Files whose name begins with character 229, which marks a deleted entry in a directory: made, read, renamed and removed
10 ON ERROR GOTO 90:N$=CHR$(229)+"b":OPEN N$ FOR OUTPUT AS #1:PRINT #1,"first":CLOSE
20 OPEN"MID"+CHR$(229) FOR OUTPUT AS #1:PRINT #1,"mid":CLOSE
30 OPEN N$ FOR INPUT AS #1:LINE INPUT #1,A$:LPRINT "read:";A$:CLOSE
35 OPEN N$ FOR OUTPUT AS #1:PRINT #1,"again":CLOSE
40 NAME N$ AS CHR$(229)+"c":LPRINT "named"
45 OPEN CHR$(229)+"c" FOR INPUT AS #1:LINE INPUT #1,A$:LPRINT "read:";A$:CLOSE
50 OPEN "OTHER" FOR OUTPUT AS #1:PRINT #1,"other":CLOSE
60 KILL CHR$(229)+"c":LPRINT "killed"
70 OPEN N$ FOR OUTPUT AS #1:PRINT #1,"last":CLOSE:FILES
80 END
90 LPRINT "error";ERR;ERL:CLOSE:RESUME NEXT
