"""Driver for engine.lp: generate, check, several repairs, several explanations.

Families are the atoms enf(F,K). Hard families: the regulation and the
exogenous input. Soft families: the student's decisions (soft/1 in engine.lp).

  repairs(k)      minimal correction sets over soft families, smallest first
  explanations(k) minimal unsatisfiable subsets over all families (MARCO)
"""
import clingo

class Planner:
    def __init__(self, files, extra="", horizon=6):
        self.files, self.extra, self.horizon = files, extra, horizon

    # ---------------------------------------------------------------- utils
    def _control(self, extra="", opt="opt", parts=()):
        ctl = clingo.Control([f"-c", f"horizon={self.horizon}", f"--opt-mode={opt}"])
        for f in self.files:
            ctl.load(f)
        ctl.add("base", [], self.extra + "\n" + extra)
        for name, text in parts:
            ctl.add(name, [], text)
        ctl.ground([("base", [])] + [(n, []) for n, _ in parts])
        enf = {str(a.symbol): a.symbol for a in ctl.symbolic_atoms.by_signature("enf", 2)}
        soft = {str(a.symbol.arguments[0]) for a in ctl.symbolic_atoms.by_signature("soft", 1)}
        for s in enf.values():
            ctl.assign_external(s, None)
        return ctl, enf, soft

    @staticmethod
    def _solve(ctl, enf, on, off=(), want_core=False):
        model, core = [], []
        lit = {a.literal: str(a.symbol) for a in ctl.symbolic_atoms.by_signature("enf", 2)}
        def on_model(m):
            model[:] = [str(s) for s in m.symbols(shown=True)]
        def on_core(c):
            core[:] = [lit[l] for l in c if l in lit]
        assumptions = [(enf[k], True) for k in on] + [(enf[k], False) for k in off]
        res = ctl.solve(assumptions=assumptions, on_model=on_model,
                        on_core=on_core if want_core else None)
        return res.satisfiable, model, core

    # ---------------------------------------------------------------- modes
    def generate(self):
        ctl, enf, _ = self._control()
        ok, model, _ = self._solve(ctl, enf, enf)
        return ok, model

    def check(self, draft):
        ctl, enf, _ = self._control("mode(check). " + draft)
        ok, model, _ = self._solve(ctl, enf, [])
        if not ok:  # no family is on, so only an unrepresentable draft (e.g. an unknown course) gets here
            raise ValueError("the draft cannot be checked: it has a cell the engine cannot represent")
        return [a for a in model if a.startswith("viol(")]

    def repairs(self, k=3, draft=""):
        """Up to k minimal correction sets, in order of increasing size.
        Each found set is blocked as a whole, so the next optimum is not a
        superset of an earlier one; minimum cardinality then makes it minimal."""
        ctl, enf, soft = self._control("mode(repair). " + draft)
        hard = [key for key in enf if key[4:].split(",")[0] not in soft]
        found = []
        for i in range(k):
            ok, model, _ = self._solve(ctl, enf, hard)
            if not ok:
                break
            relaxed = sorted(a for a in model if a.startswith("relaxed("))
            found.append((relaxed, [a for a in model if a.startswith(("take(", "grad("))]))
            if not relaxed:
                break                      # nothing to give up: the input is feasible
            body = ", ".join(f"viol({a[8:-1]},_)" for a in relaxed)
            ctl.add(f"block{i}", [], f":- {body}.")
            ctl.ground([(f"block{i}", [])])
        return found

    def explanations(self, k=3, max_iter=200):
        """Up to k minimal unsatisfiable subsets of families (MARCO)."""
        sat_ctl, enf, _ = self._control("mode(explain).", opt="ignore")
        keys = sorted(enf)
        idx = {key: i for i, key in enumerate(keys)}
        grow_ctl, genf, _ = self._control(
            "mode(explain).", parts=[("grow", "#minimize{ 1@20,F,K : viol(F,K,_), key(F,K) }.")])
        blocks, muses = [], []
        for _ in range(max_iter):
            seed = self._maximal_seed(len(keys), blocks)
            if seed is None:
                break                                   # every subset explored
            on = [keys[i] for i in seed]
            off = [key for key in keys if idx[key] not in seed]
            ok, _, core = self._solve(sat_ctl, enf, on, off, want_core=True)
            if ok:                                      # grow to a maximal satisfiable set
                _, model, _ = self._solve(grow_ctl, genf, on)
                violated = {f"enf({a[5:a.rfind(',')]})" for a in model if a.startswith("viol(")}
                comp = [idx[v] for v in violated if v in idx] or [i for i in range(len(keys)) if i not in seed]
                blocks.append(("down", comp))           # some family of the complement
            else:                                       # shrink the core to a MUS
                mus = list(core) or on
                for key in list(mus):
                    trial = [x for x in mus if x != key]
                    if not self._solve(sat_ctl, enf, trial, [x for x in keys if x not in trial])[0]:
                        mus = trial
                muses.append(sorted(mus))
                blocks.append(("up", [idx[x] for x in mus]))
                if len(muses) == k:
                    break
        return muses

    @staticmethod
    def _maximal_seed(n, blocks):
        prog = [f"{{ on(0..{n-1}) }}.", f"#maximize{{ 1,I : on(I) }}."]
        for kind, ids in blocks:
            if kind == "up":
                prog.append(":- " + ", ".join(f"on({i})" for i in ids) + ".")
            else:
                prog.append(":- " + ", ".join(f"not on({i})" for i in ids) + ".")
        ctl = clingo.Control(["--opt-mode=opt"])
        ctl.add("base", [], "\n".join(prog))
        ctl.ground([("base", [])])
        best = []
        res = ctl.solve(on_model=lambda m: best.__setitem__(
            slice(None), [s.arguments[0].number for s in m.symbols(atoms=True) if s.name == "on"]))
        return set(best) if res.satisfiable else None
