# Run from probes/disk/dosl: python3 <this> <outdir> <machine>.
# Does the reference's hand-over run AUTOEXEC.BAS: a program, an ASCII one, an empty file? Screen only.
import sys, shutil; sys.path[:0]=['../../lib','.']
import omsx_repl
S, m = sys.argv[1], sys.argv[2]
cases = {
 'prog':  ['NEW','10 PRINT "AUTO RAN"','SAVE "AUTOEXEC.BAS"'],
 'ascii': ['NEW','10 PRINT "ASCII RAN"','SAVE "AUTOEXEC.BAS",A'],
 'empty': ['OPEN "AUTOEXEC.BAS" FOR OUTPUT AS 1:CLOSE','FILES'],
 'none':  ['FILES'],
}
for c, setup in cases.items():
    d = f'{S}/auto_{m}_{c}.dsk'
    shutil.copy('../../../disk/test720.dsk', d)
    omsx_repl.run_cases(m, [("direct", setup)], batch=False, reset=("",), step=3.0, diska=d, boot=14.0)
    r = omsx_repl.run_cases(m, [("direct", ['PRINT "[UP]"'])], batch=False, reset=(), step=3.0, diska=d, boot=14.0)
    rows=[r[0][i:i+40].rstrip() for i in range(0,len(r[0]),40)]
    print(f'== {m} {c}:', ' | '.join(x.strip() for x in rows if x.strip())[:400])
