import sys, clingo
args = sys.argv[1:]
files = [a for a in args if a.endswith('.lp')]; opts = [a for a in args if not a.endswith('.lp')]
ctl = clingo.Control(opts + ["--warn=none"])
for f in files: ctl.load(f)
ctl.ground([("base", [])])
last = []
with ctl.solve(on_model=lambda m: last.__setitem__(slice(None), [str(s) for s in m.symbols(shown=True)]), async_=True) as h:
    h.wait(240); h.cancel(); print(h.get())
for s in sorted(last): print(s)
