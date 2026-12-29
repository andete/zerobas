# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""expressions -- random expressions, LPRINT USING, string functions, FOR loops: gen(seed, n) -> a BASIC program's text.

One test per line, 100 and up; each prints its line number, a colon and its answer on the printer. An error prints E and its number and the
program goes on.

Loops: a FOR gets random bounds and a random step (0, tiny, huge and of the wrong sign as well) and prints its first 8 values and the number of
rounds, 9 at most. Each is in a subroutine of its own (line 10000 + twice the test's), as RETURN drops the loops that are still open: without that a
NEXT behind a FOR that failed goes on with a loop of an earlier line, for ever.
The GOTO behind the RETURN is for a RETURN that fails (after a NEXT with an Overflow).
"""
import random
class G:
    def __init__(s, seed): s.r=random.Random(seed)
    def c(s,*a): return s.r.choice(a)
    def lit(s):
        r=s.r; k=r.randrange(14)
        if k<4: return str(r.choice([0,1,2,3,5,7,9,10,16,100,255,256,999,1000,32767,32768,65535,65536,r.randrange(40000)]))
        if k==4: return "-"+str(r.randrange(33000))
        if k==5: return "&H%X"%r.randrange(65536)
        if k==6: return s.c("&O%o","&B{:b}").replace("{:b}","%s")%(r.randrange(65536) if 0 else r.randrange(32768)) if 0 else "&O%o"%r.randrange(65536)
        if k==7: return "(&B"+bin(r.randrange(65536))[2:]+")"
        d="".join(r.choice("0123456789") for _ in range(r.randrange(1,8)))
        if k==8: p=r.randrange(len(d)+1); return d[:p]+"."+d[p:]+"!"
        if k==9: p=r.randrange(len(d)+1); return d[:p]+"."+d[p:]
        D="".join(r.choice("0123456789") for _ in range(r.randrange(1,17)))
        if k==10: p=r.randrange(len(D)+1); return D[:p]+"."+D[p:]+"#"
        if k==11: p=r.randrange(len(D)+1); return D[:p]+"."+D[p:]
        if k==12: return d[:1]+"."+d[1:]+"E%+d"%r.randrange(-62,61)
        return D[:1]+"."+D[1:]+"D%+d"%r.randrange(-62,61)
    def var(s): return s.c("A%","B%","C!","D!","E#","F#","G","Z%","Z!","N(1)","N(2)","M%(3)")
    def num(s,d):
        r=s.r
        if d<=0: return s.lit() if r.random()<.6 else s.var()
        k=r.randrange(22)
        if k<8: return "("+s.num(d-1)+s.c("+","-","*","/")+s.num(d-1)+")" if r.random()<.5 else s.num(d-1)+s.c("+","-","*","/")+s.num(d-1)
        if k==8: return s.num(d-1)+"\\"+s.num(d-1)
        if k==9: return s.num(d-1)+" MOD "+s.num(d-1)
        if k==10: return s.num(d-1)+s.c(" AND "," OR "," XOR "," EQV "," IMP ")+s.num(d-1)
        if k==11: return s.c("NOT ","-","+","--")+s.num(d-1)
        if k==12: return "("+s.num(d-1)+s.c("=","<",">","<=",">=","<>","=<","=>","><")+s.num(d-1)+")"
        if k==13: return "("+s.st(d-1)+s.c("=","<",">","<=",">=","<>")+s.st(d-1)+")"
        if k<17: return s.c("INT","FIX","ABS","SGN","CINT","CSNG","CDBL")+"("+s.num(d-1)+")"
        if k==17: return "LEN("+s.st(d-1)+")"
        if k==18: return "ASC("+s.st(d-1)+")"
        if k==19: return "VAL("+s.st(d-1)+")"
        if k==20: return "INSTR("+(s.small(d-1)+"," if r.random()<.5 else "")+s.st(d-1)+","+s.st(d-1)+")"
        return "("+s.num(d-1)+")"
    def small(s,d): return str(s.r.randrange(0,12)) if s.r.random()<.75 else s.num(min(d,1))
    def st(s,d):
        r=s.r
        if d<=0:
            if r.random()<.35: return s.c("A$","B$","C$","E$")
            return '"'+"".join(r.choice("0123456789.+-E D&HabcXYZ,#%!") for _ in range(r.randrange(0,9)))+'"'
        k=r.randrange(13)
        if k<2: return s.st(d-1)+"+"+s.st(d-1)
        if k==2: return "LEFT$("+s.st(d-1)+","+s.small(d-1)+")"
        if k==3: return "RIGHT$("+s.st(d-1)+","+s.small(d-1)+")"
        if k==4: return "MID$("+s.st(d-1)+","+s.small(d-1)+(","+s.small(d-1) if r.random()<.6 else "")+")"
        if k<8: return "STR$("+s.num(d-1)+")"
        if k==8: return s.c("HEX$","OCT$","BIN$")+"("+s.num(d-1)+")"
        if k==9: return "CHR$(%d)"%r.randrange(33,126)
        if k==10: return "SPACE$("+s.small(0)+")"
        if k==11: return "STRING$("+s.small(0)+","+(str(r.randrange(33,126)) if r.random()<.5 else s.st(d-1))+")"
        return s.st(d-1)
    def fmt(s):
        r=s.r; f=r.choice(["","","+","**","\\\\","**\\"]) if 0 else r.choice(["","","+","**","**"])
        f+="#"*r.randrange(0,8)
        if r.random()<.2: f+=","
        if r.random()<.6: f+="."+"#"*r.randrange(0,9)
        if r.random()<.2: f+="^^^^"
        if r.random()<.2: f+=r.choice("+-")
        return r.choice(["","","","x","_#"," "])+f+r.choice(["","","","y"," % "])
    def line(s):
        r=s.r; k=r.randrange(20); d=r.randrange(1,4)
        if k<6: return "LPRINT "+s.num(d)
        if k<8: return 'LPRINT "[";'+s.st(d)+';"]"'
        if k<10: return 'LPRINT USING "'+s.fmt()+'";'+s.num(r.randrange(0,2))
        if k==10: v=s.c("A%","C!","E#","G"); return "V%s=%s:LPRINT V%s"%(v[1:],s.num(d),v[1:])
        if k==12:
            a,b,c=s.num(r.randrange(0,2)),s.num(r.randrange(0,2)),s.num(0); v=s.c("I%","I!","I#","I")
            return f"J=0:FOR {v}={a} TO {b} STEP {c}:J=J+1:IF J<9 THEN LPRINT {v};:NEXT:LPRINT J ELSE LPRINT J"
        if k==13: return f"IF {s.num(d)} THEN LPRINT 1 ELSE LPRINT {s.num(1)}"
        if k==14: return f"P=0:ON {s.num(1)} GOSUB 8001,8002,8003:LPRINT P"
        if k==15: return f"N(2)=5:N({s.num(1)})={s.num(1)}:LPRINT N(0);N(1);N(2);N(3)"
        if k==16: v=s.c("%","!","#"); return f"S1{v}={s.num(1)}:S2{v}={s.num(1)}:SWAP S1{v},S2{v}:LPRINT S1{v};S2{v}"
        if k==17: return f"LPRINT {s.num(1)}{s.c(',',';',' ')}{s.st(1)}{s.c(',',';')}TAB({s.small(1)}){s.num(1)}{s.c('',',',';')}:LPRINT"
        if k==18: return 'LPRINT USING "'+r.choice(["!","&","\\ \\","\\   \\","& &","!#","&&","_!!"]) .replace("\\\\","\\")+'";'+s.st(d-1)+(","+s.st(0) if r.random()<.3 else "")
        if k==19: return f"LPRINT CVI(MKI$({s.num(1)}));CVS(MKS$({s.num(1)}));CVD(MKD$({s.num(1)}));LEN(MKS$(1))"
        return "Q$=A$+B$+C$:MID$(Q$,%s%s)=%s:LPRINT Q$"%(s.small(0),","+s.small(0) if r.random()<.5 else "",s.st(d-1))
HEAD=['10 CLEAR 2000:ON ERROR GOTO 9000:DIM N(3),M%(3)','20 A%=7:B%=-12345:C!=3.14159:D!=-.00271828:E#=123456789.012345#:F#=-1D-20:G=1/3:N(1)=65535!:N(2)=-32768!:M%(3)=32767',
 '30 A$="HELLO":B$="-12.5E3":C$="abc,DEF":E$=""']
def gen(seed,n=150):
    g=G(seed); L=list(HEAD); S=[]; i=100
    while i<100+n:
        t=g.line()
        if len(t)>220: continue
        if ":FOR " in t: S+=[f"{10000+2*i} {t}",f"{10001+2*i} RETURN:GOTO {i+1}"]; t=f"GOSUB {10000+2*i}"
        L.append(f'{i} LPRINT"{i}:";:{t}'); i+=1
    L+=[f'{i} END','8001 P=1:RETURN','8002 P=2:RETURN','8003 P=3:RETURN','9000 LPRINT"E";ERR:RESUME NEXT']
    L+=S
    return "\r\n".join(L)+"\r\n"
