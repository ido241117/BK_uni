"""The LLM comparison's setup and representative prompts, for docs/latex/main.tex (Section "LLM Comparison"
and Appendix "LLM Prompts").

    cd pipeline
    python docs/latex/llm_prompt.py

Re-renders the prompt of every development, test and infeasible case from the frozen test set and
checks it against the prompt hash stored with each answer in ``results/llm/*.jsonl``, so the files written
here are the prompts the model saw. Writes

- ``docs/latex/figures/llm_prompt_<case>.txt``: the full prompt of the example case;
- ``docs/latex/figures/llm_prompt_<case>_student.txt``: the "Student" part of the contrast case;

and prints the run setup (from the results headers), the prompt sizes and the prompt's parts.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # pipeline/, for a run as a script

from evaluation.solver_vs_llm.restore import load_cases
from planner.solvers.llm.prompt import LEGACY_PROMPT_VERSION, render
from planner.solvers.llm.transport import prompt_sha256

PIPELINE = Path(__file__).resolve().parents[2]
RESULTS = PIPELINE / "evaluation" / "solver_vs_llm" / "results" / "llm"
FIGURES = Path(__file__).parent / "figures"
EXAMPLE = "s102-k3"      # held-out test case, no summer study (its answer is a false infeasibility claim)
CONTRAST = "s119-k3"     # held-out test case, summer study


def records(name: str) -> tuple[dict, list[dict]]:
    lines = [json.loads(x) for x in (RESULTS / f"{name}.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    return lines[0]["run"], [r for r in lines[1:] if "completion" in r]


def part(prompt: str, heading: str) -> str:
    start = prompt.index(f"## {heading}\n")
    end = prompt.find("\n## ", start + 1)
    return prompt[start:end if end >= 0 else len(prompt)].rstrip("\n") + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    cases = load_cases()
    prompts = {c.id: render(c.fixture, c.scenario, LEGACY_PROMPT_VERSION) for c in cases}
    split = {c.id: c.split for c in cases}

    print("== Run setup (results headers) ==")
    for name in ("smoke", "pilot", "heldout"):
        run, recs = records(name)
        m = run["manifest"]
        bad = [r["trial_id"] for r in recs if prompt_sha256(prompts[r["case_id"]]) != r["prompt_sha256"]]
        secs = [r["completion"]["seconds"] for r in recs]
        print(f"{name}: started {run['started']}; answers {len(recs)}; prompt hash mismatches {len(bad)}; "
              f"answer seconds sum {sum(secs):.1f}")
        if name == "heldout":
            print(f"  model {m['model_repo']} / {m['model_file']} sha256 {m['model_sha256']}")
            print(f"  llama.cpp {m['llama_cpp_commit']}")
            print(f"  gpu {m['gpu']}; parallel {m['parallel']}; ctx_per_slot {m['ctx_per_slot']}; "
                  f"server flags {' '.join(m['server_flags'])}")
            print(f"  sampling {json.dumps(run['sampling'])}; workers {run['workers']}")
            print(f"  served model path {sorted({r['completion']['model'] for r in recs})}")

    print("\n== Prompt sizes ==")
    for label, ids in (("dev", [i for i in prompts if split[i] == "dev"]),
                       ("held-out (test + infeasible)", [i for i in prompts if split[i] in ("test", "infeasible")])):
        chars = sorted(len(prompts[i]) for i in ids)
        lines = sorted(prompts[i].count("\n") + 1 for i in ids)
        print(f"{label}: {len(ids)} prompts; characters {chars[0]}-{chars[-1]}, median {statistics.median(chars)}; "
              f"lines {lines[0]}-{lines[-1]}, median {statistics.median(lines)}")
    toks = sorted(r["completion"]["prompt_tokens"] for n in ("smoke", "pilot", "heldout") for r in records(n)[1])
    print(f"prompt tokens of the answered trials (server count): {len(toks)} trials; "
          f"{toks[0]}-{toks[-1]}, median {statistics.median(toks)}")
    non_ascii = sorted({ch for p in prompts.values() for ch in p if ord(ch) > 127})
    print(f"non-ASCII characters in the prompts: {ascii(''.join(non_ascii))}")

    print("\n== Parts of the prompt (example case) ==")
    ex = prompts[EXAMPLE]
    for h in ("Program rules", "Named offerings", "Courses (code, credits, summer if offered in summer, "
              "prerequisites P, corequisites C)", "Requirement groups", "Student", "Goal", "Answer format"):
        body = part(ex, h)
        print(f"{h.split(' (')[0]}: {body.count(chr(10)) - 1} lines after the heading")
    catalog = part(ex, "Courses (code, credits, summer if offered in summer, prerequisites P, corequisites C)")
    rows = [x for x in catalog.splitlines() if x.startswith("- ")]
    print(f"course lines {len(rows)}, of which marked summer {sum(', summer' in x for x in rows)}")

    FIGURES.mkdir(exist_ok=True)
    out1 = FIGURES / f"llm_prompt_{EXAMPLE}.txt"
    out1.write_text(ex, encoding="utf-8", newline="\n")
    out2 = FIGURES / f"llm_prompt_{CONTRAST}_student.txt"
    out2.write_text(part(prompts[CONTRAST], "Student"), encoding="utf-8", newline="\n")
    for cid, out in ((EXAMPLE, out1), (CONTRAST, out2)):
        print(f"\n{cid} ({split[cid]}): prompt sha256 {prompt_sha256(prompts[cid])}, {len(prompts[cid])} characters "
              f"-> {out.relative_to(PIPELINE).as_posix()}")
    print("\n" + part(prompts[CONTRAST], "Student"))


if __name__ == "__main__":
    main()
