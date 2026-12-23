; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; GENERATED FILE -- do not hand-edit. Produced by tools/gen_math_coeffs.py
; (own decimal minimax + constants; cross-checked vs Cody & Waite METHOD,
; NEVER the MSX ROM). docs/archive/spec-basic-mathpack-slice2.md §11.3.
;
; Clean-room: own design. Every constant is produced here, by our own
; decimal minimax fit; none is derived from a disassembly or byte-copy of
; any reference ROM's coefficient tables.
;
; Doubles as BASIC stores them, 8 bytes: lead byte (sign, exponent + 64), 14 packed digits.

ATAN_DEG        equ 8
ATAN_COEF:      db 9                ; term count (c[8]..c[0])
                ; c[8]
                db 03Fh,044h,037h,059h,020h,007h,090h,046h   ; .44375920079046E-1
                ; c[7]
                db 0BFh,064h,082h,080h,027h,010h,071h,093h   ; -.64828027107193E-1
                ; c[6]
                db 03Fh,076h,079h,032h,030h,048h,088h,042h   ; .76793230488842E-1
                ; c[5]
                db 0BFh,090h,090h,036h,083h,065h,076h,001h   ; -.90903683657601E-1
                ; c[4]
                db 040h,011h,011h,010h,097h,080h,044h,086h   ; .11111097804486E0
                ; c[3]
                db 0C0h,014h,028h,057h,014h,010h,011h,013h   ; -.14285714101113E0
                ; c[2]
                db 040h,019h,099h,099h,099h,099h,087h,014h   ; .19999999998714E0
                ; c[1]
                db 0C0h,033h,033h,033h,033h,033h,033h,030h   ; -.33333333333330E0
                ; c[0]
                db 041h,010h,000h,000h,000h,000h,000h,000h   ; .10000000000000E1
PI_2:
                db 041h,015h,070h,079h,063h,026h,079h,049h   ; .15707963267949E1
PI_6:
                db 040h,052h,035h,098h,077h,055h,098h,030h   ; .52359877559830E0
SQRT3:
                db 041h,017h,032h,005h,008h,007h,056h,089h   ; .17320508075689E1
BREAK:
                db 040h,026h,079h,049h,019h,024h,031h,012h   ; .26794919243112E0

; ---- math pack slice 2b: EXP + LOG (docs/archive/spec-basic-mathpack-slice2.md §12) ----
EXP_COEF_DEG    equ 9
EXP_COEF:       db 10                ; term count (c[9]..c[0]) -- E(r)=(exp(r)-1)/r, |r|<=ln10/16+pad
                ; c[9]
                db 03Ah,027h,056h,081h,030h,046h,071h,040h   ; .27568130467140E-6
                ; c[8]
                db 03Bh,027h,057h,002h,093h,011h,056h,024h   ; .27570293115624E-5
                ; c[7]
                db 03Ch,024h,080h,015h,085h,034h,022h,084h   ; .24801585342284E-4
                ; c[6]
                db 03Dh,019h,084h,012h,067h,049h,000h,011h   ; .19841267490011E-3
                ; c[5]
                db 03Eh,013h,088h,088h,088h,088h,090h,034h   ; .13888888889034E-2
                ; c[4]
                db 03Eh,083h,033h,033h,033h,033h,050h,073h   ; .83333333335073E-2
                ; c[3]
                db 03Fh,041h,066h,066h,066h,066h,066h,067h   ; .41666666666667E-1
                ; c[2]
                db 040h,016h,066h,066h,066h,066h,066h,067h   ; .16666666666667E0
                ; c[1]
                db 040h,050h,000h,000h,000h,000h,000h,000h   ; .50000000000000E0
                ; c[0]
                db 041h,010h,000h,000h,000h,000h,000h,000h   ; .10000000000000E1
LOG_COEF_DEG    equ 5
LOG_COEF:       db 6                ; term count (c[5]..c[0]) -- 2*atanh(sqrt g)/sqrt g
                ; c[5]
                db 040h,018h,042h,019h,074h,034h,020h,003h   ; .18421974342003E0
                ; c[4]
                db 040h,022h,022h,008h,024h,037h,065h,088h   ; .22220824376588E0
                ; c[3]
                db 040h,028h,057h,014h,032h,031h,060h,069h   ; .28571432316069E0
                ; c[2]
                db 040h,039h,099h,099h,099h,099h,054h,068h   ; .39999999995468E0
                ; c[1]
                db 040h,066h,066h,066h,066h,066h,066h,069h   ; .66666666666669E0
                ; c[0]
                db 041h,020h,000h,000h,000h,000h,000h,000h   ; .20000000000000E1
EXP_RC:  ; 8/ln10 (n8 := nearest-int(x*RC))
                db 041h,034h,074h,035h,058h,055h,022h,060h   ; .34743558552260E1
EXP_C1:  ; ln10/8 hi split, 10 sig (n8*C1 EXACT)
                db 040h,028h,078h,023h,013h,066h,000h,000h   ; .28782313660000E0
EXP_C2:  ; ln10/8 lo split (C - C1)
                db 036h,024h,025h,057h,010h,050h,022h,049h   ; .24255710502249E-10
LN10_C1:  ; ln10 hi split, 12 sig (e'*C1 EXACT)
                db 041h,023h,002h,058h,050h,092h,099h,000h   ; .23025850929900E1
LN10_C2:  ; ln10 lo split (ln10 - C1)
                db 035h,040h,045h,068h,040h,017h,099h,015h   ; .40456840179915E-11
POW8_TBL:       ; [m] = round14(10^(m/8)), m=0..7 ([0] exactly 1.0; EXP's T-hat AND LOG's K-hat)
                ; [0]
                db 041h,010h,000h,000h,000h,000h,000h,000h   ; .10000000000000E1
                ; [1]
                db 041h,013h,033h,052h,014h,032h,016h,033h   ; .13335214321633E1
                ; [2]
                db 041h,017h,078h,027h,094h,010h,003h,089h   ; .17782794100389E1
                ; [3]
                db 041h,023h,071h,037h,037h,005h,066h,017h   ; .23713737056617E1
                ; [4]
                db 041h,031h,062h,027h,076h,060h,016h,084h   ; .31622776601684E1
                ; [5]
                db 041h,042h,016h,096h,050h,034h,028h,058h   ; .42169650342858E1
                ; [6]
                db 041h,056h,023h,041h,032h,051h,090h,035h   ; .56234132519035E1
                ; [7]
                db 041h,074h,098h,094h,020h,093h,032h,046h   ; .74989420933246E1
EXP_TCOR:       ; [m] = round14(ln(POW8[m]) - m*ln10/8), m=1..7 (T-hat representation-error absorber)
                ; [1]
                db 0B3h,018h,001h,067h,015h,025h,064h,092h   ; -.18016715256492E-13
                ; [2]
                db 0B3h,012h,082h,020h,071h,031h,093h,019h   ; -.12822071319319E-13
                ; [3]
                db 033h,018h,086h,060h,005h,002h,050h,032h   ; .18866005025032E-13
                ; [4]
                db 032h,065h,035h,079h,058h,017h,092h,080h   ; .65357958179280E-14
                ; [5]
                db 0B2h,053h,032h,019h,074h,033h,064h,063h   ; -.53321974336463E-14
                ; [6]
                db 032h,016h,035h,031h,047h,023h,093h,038h   ; .16353147239338E-14
                ; [7]
                db 032h,055h,064h,038h,019h,067h,020h,095h   ; .55643819672095E-14
LNK_TBL:        ; [j] = round14(ln(POW8[j])), j=1..7 (ln of the ROUNDED K-hat -- absorption)
                ; [1]
                db 040h,028h,078h,023h,013h,066h,024h,024h   ; .28782313662424E0
                ; [2]
                db 040h,057h,056h,046h,027h,032h,048h,050h   ; .57564627324850E0
                ; [3]
                db 040h,086h,034h,069h,040h,098h,072h,079h   ; .86346940987279E0
                ; [4]
                db 041h,011h,051h,029h,025h,046h,049h,070h   ; .11512925464970E1
                ; [5]
                db 041h,014h,039h,011h,056h,083h,012h,013h   ; .14391156831213E1
                ; [6]
                db 041h,017h,026h,093h,088h,019h,074h,055h   ; .17269388197455E1
                ; [7]
                db 041h,020h,014h,076h,019h,056h,036h,098h   ; .20147619563698E1
NEGLNK_TBL:     ; [j] = round14(ln(POW8[j]) - ln10), j=0..7 (the e'=-1 decade's merged additive -- kills the cancellation)
                ; [0]
                db 0C1h,023h,002h,058h,050h,092h,099h,040h   ; -.23025850929940E1
                ; [1]
                db 0C1h,020h,014h,076h,019h,056h,036h,098h   ; -.20147619563698E1
                ; [2]
                db 0C1h,017h,026h,093h,088h,019h,074h,055h   ; -.17269388197455E1
                ; [3]
                db 0C1h,014h,039h,011h,056h,083h,012h,013h   ; -.14391156831213E1
                ; [4]
                db 0C1h,011h,051h,029h,025h,046h,049h,070h   ; -.11512925464970E1
                ; [5]
                db 0C0h,086h,034h,069h,040h,098h,072h,077h   ; -.86346940987277E0
                ; [6]
                db 0C0h,057h,056h,046h,027h,032h,048h,051h   ; -.57564627324851E0
                ; [7]
                db 0C0h,028h,078h,023h,013h,066h,024h,025h   ; -.28782313662425E0
LOG_BP:         ; [j] = round14(10^((2j-1)/16)), j=1..8 (j-scan breakpoints)
                ; [1]
                db 041h,011h,054h,078h,019h,084h,068h,095h   ; .11547819846895E1
                ; [2]
                db 041h,015h,039h,092h,065h,026h,005h,095h   ; .15399265260595E1
                ; [3]
                db 041h,020h,053h,052h,050h,026h,045h,071h   ; .20535250264571E1
                ; [4]
                db 041h,027h,038h,041h,096h,034h,026h,044h   ; .27384196342644E1
                ; [5]
                db 041h,036h,051h,074h,012h,072h,054h,084h   ; .36517412725484E1
                ; [6]
                db 041h,048h,069h,067h,052h,051h,065h,086h   ; .48696752516586E1
                ; [7]
                db 041h,064h,093h,081h,063h,015h,076h,021h   ; .64938163157621E1
                ; [8]
                db 041h,086h,059h,064h,032h,033h,060h,007h   ; .86596432336007E1

; ---- math pack slice 2d: SIN + COS (docs/archive/spec-basic-mathpack-slice2.md §14) ----
SIN_COEF_DEG    equ 6
SIN_COEF:       db 7                ; term count (c[6]..c[0]) -- S(w)=sin(2pi sqrt w)/sqrt w, sin(2pi d)=d*S(d^2), d in turns
                ; c[6]
                db 041h,037h,080h,086h,085h,070h,034h,072h   ; .37808685703472E1
                ; c[5]
                db 0C2h,015h,009h,038h,004h,019h,032h,073h   ; -.15093804193273E2
                ; c[4]
                db 042h,042h,005h,086h,085h,001h,098h,094h   ; .42058685019894E2
                ; c[3]
                db 0C2h,076h,070h,058h,059h,070h,042h,073h   ; -.76705859704273E2
                ; c[2]
                db 042h,081h,060h,052h,049h,027h,059h,048h   ; .81605249275948E2
                ; c[1]
                db 0C2h,041h,034h,017h,002h,024h,004h,000h   ; -.41341702240400E2
                ; c[0]
                db 041h,062h,083h,018h,053h,007h,017h,096h   ; .62831853071796E1
COS_COEF_DEG    equ 6
COS_COEF:       db 7                ; term count (c[6]..c[0]) -- C(u)=cos(sqrt u), cos(r)=C(r^2)
                ; c[6]
                db 038h,020h,063h,004h,051h,093h,000h,071h   ; .20630451930071E-8
                ; c[5]
                db 0BAh,027h,055h,052h,033h,084h,032h,091h   ; -.27555233843291E-6
                ; c[4]
                db 03Ch,024h,080h,015h,078h,053h,083h,001h   ; .24801578538301E-4
                ; c[3]
                db 0BEh,013h,088h,088h,088h,086h,099h,078h   ; -.13888888869978E-2
                ; c[2]
                db 03Fh,041h,066h,066h,066h,066h,064h,072h   ; .41666666666472E-1
                ; c[1]
                db 0C0h,049h,099h,099h,099h,099h,099h,099h   ; -.49999999999999E0
                ; c[0]
                db 041h,010h,000h,000h,000h,000h,000h,000h   ; .10000000000000E1
INV_TWO_PI:  ; 1/(2pi), 14 digits (turns t := |x|*this)
                db 040h,015h,091h,054h,094h,030h,091h,090h   ; .15915494309190E0
HALF_PI:  ; pi/2, 14 digits (the cosine branch: r := 4d*this)
                db 041h,015h,070h,079h,063h,026h,079h,049h   ; .15707963267949E1
