# BLOAD with the disk ejected partway: an 8 KB BSAVE of &H9000..&HAFFF, then BLOAD with a RAM write watchpoint
# at a destination address that ejects disk A the first time BLOAD writes it. Screen only.
# Run from probes/disk/dosl: python3 <this> <outdir> <machine> [hex address ...].
import sys, shutil; sys.path[:0]=['../../lib','.']
import omsx_repl
S, m = sys.argv[1], sys.argv[2]
for at in sys.argv[3:] or ['9100', 'A000']:
    d = f'{S}/bej_{m}_{at}.dsk'
    shutil.copy('../../../disk/test720.dsk', d)
    omsx_repl.run_cases(m, [("direct", ['BSAVE "BIG.BIN",&H9000,&HAFFF', 'FILES'])], batch=False, reset=("",),
                        step=3.0, diska=d, boot=14.0)
    pro = ("set ::__ej 0",
           f"debug set_watchpoint write_mem 0x{at} {{$::__ej == 0}} {{ set ::__ej 1; diska eject }}")
    r = omsx_repl.run_cases(m, [("direct", ['BLOAD "BIG.BIN"', 'PRINT "[UP]"'])], batch=False, reset=(),
                            step=4.0, diska=d, boot=14.0, prologue=pro)
    rows = [r[0][i:i+40].rstrip() for i in range(0, len(r[0]), 40)]
    print(f'== {m} eject at {at}:', ' | '.join(x.strip() for x in rows if x.strip())[:400])
