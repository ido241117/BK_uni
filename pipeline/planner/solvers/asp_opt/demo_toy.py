from pathlib import Path
from driver import Planner
HERE = Path(__file__).parent
F = [str(HERE / "engine.lp"), str(HERE / "toy.lp")]
print("generate ok:", Planner(F).generate()[0])
print("\n[A] two independent conflicts: pin(cap,2), pin(e2,2)")
p = Planner(F, "pin(cap,2). pin(e2,2).")
for m in p.explanations(5): print("  explanation:", m)
for r, plan in p.repairs(5): print("  repair:", r, [x for x in plan if x.startswith("grad")])
print("\n[B] one conflict, three ways out: pin(cap,4), skip(2)")
p = Planner(F, "pin(cap,4). skip(2).")
for m in p.explanations(5): print("  explanation:", m)
for r, plan in p.repairs(5): print("  repair:", r, [x for x in plan if x.startswith("grad")])
print("\n[C] repairing a draft")
p = Planner(F)
d = "draft(a1,2). draft(a2,2). draft(b1,2). draft(b2,2). draft(e1,3)."
print("  check:", p.check(d))
for r, plan in p.repairs(3, d): print("  repair:", r)
