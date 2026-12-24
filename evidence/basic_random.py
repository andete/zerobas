# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: black-box measurement only: both machines run the same BASIC program; the screen's text is read.
"""Random BASIC programs on the VG-8020 and on zerobas: numbers of every type, strings, PRINT and PRINT USING, IF, FOR, GOSUB,
ON GOTO, READ, SWAP, DEF FN, arrays, with an error handler that goes on. Compares the text on the screen.
No SIN and the like: their last digits are allowed to differ.
  python3 evidence/basic_random.py FIRST COUNT      cases by number; from 100000 on with more kinds of statement
  python3 evidence/basic_random.py show N           case N's program and both screens
"""
import sys,os,random,subprocess
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","probes","lib"))
import omsx_preflight, probe_tmp, tempfile
t=tempfile.mkdtemp(prefix="zb_rnd_"); ref,ours=os.environ.get("REF","Philips_VG_8020"),"zerobas_MSX1_EU"
NV=["A%","B!","C#","D","I%","E(1)","E(2)","F%(1)"]; SV=["S$","T$","U$","V$(1)"]
class G:
    def __init__(s,i): s.r=random.Random(i); s.wide=i>=100000
    def c(s,*a): return s.r.choice(a)
    def lit(s):
        r=s.r; k=r.randint(0,11)
        if k<4: return str(r.randint(0,12))
        if k==4: return str(r.choice([255,256,32767,32768,65535,65536,100000,999999,1000000,12345678]))
        if k==5: return "&H"+format(r.choice([0,1,15,255,32767,32768,65535,r.randint(0,65535)]),"X")
        if k==6: return "%.*f"%(r.randint(1,5),r.random()*r.choice([1,10,1000]))
        if k==7: return s.c(".5",".1",".01",".001","1.5","2.5",".25","1E6","1E-3","1D10","1.234567E12","123456.789","9.99999E5",".000012345","1E14","1E-10")
        if k==8: return str(r.randint(0,9999))+s.c("!","#","%")
        if k==9: return "(&B"+format(r.randint(0,255),"b")+")"      # a blank behind it ends the expression there
        if k==10: return "&O"+format(r.randint(0,511),"o")
        return "-"+str(r.randint(1,99))
    def num(s,d=2):
        if d<=0 or s.r.random()<.25: return s.lit() if s.r.random()<.5 else s.c(*NV)
        k=s.r.randint(0,17); n=lambda:s.num(d-1)
        if k==0: return f"{n()}/{s.c('2','4','8','10','.5','F%(1)')}"       # (other quotients differ in their last digit)
        if k<6: return f"{n()}{s.c('+','-','*')}{n()}"
        if k==6: return f"({n()}{s.c('+','-','*')}{n()})"
        if k==7: return f"{n()}{s.c(chr(92),' MOD ')}{n()}"
        if k==8: return f"({n()}{s.c('=','<','>','<=','>=','<>')}{n()})"
        if k==9: return f"({s.st(d-1)}{s.c('=','<','>','<=','>=','<>')}{s.st(d-1)})"
        if k==10: return f"({n()}{s.c(' AND ',' OR ',' XOR ',' EQV ',' IMP ')}{n()})"
        if k==11: return f"{s.c('ABS','SGN','INT','FIX','CINT','CSNG','CDBL')}({n()})"
        if k==12: return f"{s.c('LEN','VAL')}({s.st(d-1)})"
        if k==13: return f"ASC({s.st(d-1)})"
        if k==14: return f"INSTR({s.st(d-1)},{s.st(d-1)})"
        if k==15: return f"-{s.c(*NV)}"
        if k==16: return f"FNA({n()})"
        return f"NOT {s.c(*NV)}"
    def st(s,d=2):
        r=s.r
        if d<=0 or r.random()<.25: return s.c(*SV) if r.random()<.6 else '"'+s.c("","A","AB","HELLO","abc","12","-3.5E2X","&HFF"," 7 ","Zz","1.5","xAy")+'"'
        k=r.randint(0,9); m=str(r.randint(0,6)); a=lambda:s.st(d-1)
        if k<2: return f"{a()}+{a()}"
        if k==2: return f"LEFT$({a()},{m})"
        if k==3: return f"RIGHT$({a()},{m})"
        if k==4: return f"MID$({a()},{r.randint(1,5)}"+(f",{m})" if r.random()<.6 else ")")
        if k==5: return f"STR$({s.num(d-1)})"
        if k==6: return f"CHR$({r.randint(33,90)})"
        if k==7: return f"STRING$({m},{s.c('42',a())})"
        if k==8: return f"{s.c('HEX$','OCT$','BIN$')}({s.num(d-1)})"
        return f"FNB$({a()})" if r.random()<.5 else f"SPACE$({m})"
    def pr(s):
        o="PRINT"
        if s.r.random()<.25:
            if s.r.random()<.3: return o+f' USING"{s.c("!","&","&  &","@","[@]","!-!")}";{s.st(1)}'
            return o+f' USING"{s.c("###","##.##","+##.#","**###","##.##^^^^","#,###.##","####-","$$##.#","**$###.#","#.###","A##B")}";{s.num(1)}'+(f";{s.num(1)}" if s.r.random()<.3 else "")
        for k in range(s.r.randint(1,3)):
            if k: o+=s.c(";",";",",")
            if s.r.random()<.1: o+=s.c("TAB(","SPC(")+str(s.r.randint(0,20))+");"
            o+=s.num() if s.r.random()<.6 else s.st()
        return o+s.c("","","","",";",",")
    def let(s):
        k=s.r.random()
        if k<.5: return f"{s.c(*NV)}={s.num()}"
        if k<.85: return f"{s.c(*SV)}={s.st()}"
        if k<.92: return f"MID$({s.c(*SV)},{s.r.randint(1,3)}"+s.c("",",1",",2")+f")={s.st(1)}"
        a=s.c("%n","%s"); return "SWAP "+(s.c("E(1),E(2)","D,E(1)","A%,I%","A%,F%(1)") if a=="%n" else s.c("S$,T$","U$,V$(1)"))
    def big(s): return s.c("1E62","9.9999999999999E62","-1E40","1E-60","1E-63","4E31*4E31","1E-40*1E-40","99999999999999","999999.5","9999999","-32768","-32769","32767+1",".1+.2","1E14+.5","&H8000","123456789012345678","0.1#","1/F%(1)")
    def more(s,l):                                      # the second set of statements
        r=s.r; k=r.randint(0,15)
        if k==0: return f"FOR I%=1 TO {r.randint(1,3)}:FOR J={r.randint(0,2)} TO {r.randint(0,3)}:PRINT I%*J;:"+s.c("NEXT J,I%","NEXT:NEXT","NEXT J:NEXT I%","NEXT I%")
        if k==1: return f"LOCATE {r.randint(0,45)},{r.randint(0,12)}:PRINT POS({s.lit()});CSRLIN;"
        if k==2: return f"ERASE {s.c('E','F%','V$','E,F%')}:PRINT E(1);"
        if k==3: return f"DIM {s.c('E','F%','V$','W','W%')}({s.c('3','20','2,2','0','-1','A%')}):PRINT 1;"
        if k==4: return f"ON {s.num(1)} GOSUB 900,900"
        if k==5: return s.c("RESTORE","RESTORE 910","RESTORE 5")+f":READ {s.c(*SV)}"
        if k==6: return f"IF {s.num(1)} THEN IF {s.num(1)} THEN PRINT 1; ELSE PRINT 2; ELSE PRINT 3;"
        if k==7: return f"PRINT {s.big()};{s.c('CSNG','CDBL','CINT','INT','FIX','ABS','-','STR$','HEX$')}({s.big()})"
        if k==8: return f"{s.c('A%','B!','C#','I%')}={s.big()}:PRINT {s.c('A%','B!','C#','I%')};"
        if k==9: return f"POKE {s.c('&HE100','-7936','57600!')},{s.num(1)}:PRINT PEEK(&HE100);"
        if k==10: return f"W(1,{r.randint(0,12)})={s.num(1)}:PRINT W(1,1);"
        if k==11: return f"PRINT USING\"{s.c('######.##','#.##^^^^','+#.#','-##','.##','##,###,###','**#^^^^','###.#-')}\";{s.big()};{s.num(1)}"
        if k==12: return f"PRINT VAL(\"{s.c('1E','1E+','.','-','+-1','1 2','&H','&HG','1.2.3','1D2X','9E99','% ','1%','12!')}\")"+s.c(";",",","")
        if k==13: return f"PRINT TAB({r.randint(0,60)}){s.st(1)};SPC({r.randint(0,45)});1"
        if k==14: return f"ERROR {s.c('5','70','200','0','256')}"
        return f"IF {s.st(1)}{s.c('=','<','>')}{s.st(1)} GOTO {l+10} ELSE {l+10}"
    def stm(s,l):
        if s.wide and s.r.random()<.55: return s.more(l)
        k=s.r.random()
        if k<.42: return s.pr()
        if k<.68: return s.let()
        if k<.78: return f"IF {s.num()} THEN {s.c(s.pr(),s.let())}"+(f" ELSE {s.c(s.pr(),s.let())}" if s.r.random()<.6 else "")
        if k<.86:
            v=s.c("I%","J","K!"); a=s.r.randint(-3,5); p=s.c("1","2",".5","-1","-2","1.5"); return f"FOR {v}={a} TO {a+s.r.randint(0,3)*(1 if float(p)>0 else -1)} STEP {p}:PRINT {v};:NEXT"+s.c("",v[:0]+" "+v)
        if k<.91: return "GOSUB 900"
        if k<.95: return f"READ {s.c(s.c(*NV),s.c(*SV))}"
        return f"ON {s.num(1)} GOTO {l+10},{l+10}:{s.pr()}"
    def prog(s):
        L=["1 SCREEN0:WIDTH39:KEYOFF:ON ERROR GOTO 800",f"2 DEF FNA(X)={s.c('X+1','X*X','X/2','D-X','INT(X)')}:DEF FNB$(X$)={s.c('X$+X$','LEFT$(X$,2)','S$+X$')}"]
        # (in front of the DEF FN: a call that makes its X moves the arrays, and the VG-8020 then stores E(1)=FNA(1) beside E(1))
        if s.r.random()<.3: L[1]=f"2 {s.c('DEFINT','DEFSNG','DEFSTR','DEFDBL')} {s.c('D','X','E','J')}:"+L[1][2:]
        for i in range(s.r.randint(4,8)):
            l=10+10*i; L.append(f"{l} "+":".join(s.stm(l) for _ in range(s.r.randint(1,2))))
        L+=["700 POKE&HE001,9:GOTO700","800 PRINT\"E\"ERR;ERL;:RESUME NEXT",f"900 {s.let()}:RETURN",f"910 DATA {s.lit()},{s.c('X Y',chr(34)+'a,b'+chr(34),'12A','')},{s.lit()}, Q "]
        return L
def run(a,slow=0):
    i,m=a; f=f"{t}/o{i}_{m}"; o='set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 90 exit\nset ::L {}\n'
    for l in ["POKE&HE001,0:POKE&HE100,0"]+G(i).prog()+["RUN"]:
        e=l.replace("\\","\\\\").replace('"','\\"').replace("$","\\$").replace("[","\\[")
        o+="lappend ::L \"%s\\r\"\n"%e
    o+='proc cap {w} { set s ""; for {set c 0} {$c<960} {incr c} { set v [vpeek $c]; append s [format %02x $v] }; puts stderr "@@$w $s [prg]"; exit }\n'
    # the stored program, as each line's number and length: a lost key shows here
    o+='proc w a { expr {[peek $a]+256*[peek [expr {$a+1}]]} }\nproc prg {} { set p [w 0xF676]; set s ""; while {[set n [w $p]]>$p && [string length $s]<900} { append s [w [expr {$p+2}]]:[expr {$n-$p}],; set p $n }; return $s }\n'
    # (the next line goes in when the machine has read the last one to its end: the key buffer is empty and the cursor in column 1)
    o+='proc chk n { if {[peek 0xE001]==9} {cap done}; if {$n>60} {cap late}; after time 1 "chk [expr {$n+1}]" }\n'
    o+='proc nxt {} { if {![llength $::L]} {chk 0; return}; set l [lindex $::L 0]; set ::L [lrange $::L 1 end]; type -freq %d $l; after time [expr {[string length $l]/%g+1}] {rdy 0} }\n'%(15-3*slow,14-3*slow)
    o+='proc rdy n { if {([peek 0xF3F8]==[peek 0xF3FA]&&[peek 0xF3DD]==[expr {1}])||$n>40} nxt else {after time 0.1 "rdy [expr {$n+1}]"} }\nafter time 9 nxt\n'
    open(f+".tcl","w").write(o)
    e=subprocess.run(omsx_preflight.guarded(["openmsx","-machine",m,"-script",f+".tcl"]),capture_output=True,text=True).stderr
    for l in e.split("\n"):
        if l.startswith("@@"):
            w,h,g=(l[2:]+" ").split(" ")[:3]; b=bytes.fromhex(h); return a,(w,"\n".join("".join(chr(x) if 32<=x<127 else "." for x in b[r:r+40]).rstrip() for r in range(0,960,40)).rstrip(),g)
    return a,("none","","")
def pair(i):
    """both machines on case i; slower again when they did not store the same program, or when only one of them finished:
    openMSX's typing lost a key (of RUN, in the second case). What stays after four times is a difference."""
    for k in range(4):
        x,y=run((i,ref),k)[1],run((i,ours),k)[1]
        if x[2]==y[2] and (x[0]==y[0] or k==3): return i,x[:2],y[:2]
    return i,("typing",""),("typing","")
if __name__=="__main__":
    if sys.argv[1]=="show":
        n=int(sys.argv[2]); print("\n".join(G(n).prog()))
        for m,r in zip((ref,ours),pair(n)[1:]): print(f"---- {m} {r[0]}\n{r[1]}")
        sys.exit()
    a,n=int(sys.argv[1]),int(sys.argv[2])
    with ThreadPoolExecutor(8) as p: R={(i,m):r for i,x,y in p.map(pair,range(a,a+n)) for m,r in ((ref,x),(ours,y))}
    d=0
    for i in range(a,a+n):
        x,y=R[i,ref],R[i,ours]
        if x!=y and (x[0],y[0])!=("late","late"):      # (a loop without an end is caught somewhere in it)
            d+=1; u,v=x[1].split("\n"),y[1].split("\n"); k=next((k for k in range(max(len(u),len(v))) if (u+[""]*99)[k]!=(v+[""]*99)[k]),0)
            print(f"case {i}: {x[0]}/{y[0]} row {k}: {(u+['']*99)[k]!r} || {(v+['']*99)[k]!r}")
    print(f"{d} differ of {n}; not finished on the reference: {sum(R[i,ref][0] in ('late','none') for i in range(a,a+n))}; not compared (typing): {sum(R[i,ref][0]=='typing' for i in range(a,a+n))}")
