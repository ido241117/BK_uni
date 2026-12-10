"""Run the bundle's prompts against a running llama-server and append every answer to a JSONL.

    python run_bundle.py --prompts prompts_dev.jsonl --out /content/drive/MyDrive/llm/dev.jsonl \
        --url http://127.0.0.1:8080 --only pilot --workers 2 --manifest manifest.json

Resumable: trials already in ``--out`` with an answer are skipped, so a disconnected Colab session
continues where it stopped. A transport failure is written as such and is retried on the next start
(never counted as a model answer). Standard library only; ``transport.py`` sits beside this file.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from transport import SAMPLING, LlamaServerTransport, prompt_sha256  # noqa: E402


def done_trials(out: Path) -> set[str]:
    if not out.exists():
        return set()
    done = set()
    for line in out.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if "completion" in r and not r["completion"].get("error"):
                done.add(r["trial_id"])
    return done


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompts", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--only", choices=["all", "smoke", "pilot"], default="all",
                    help="smoke: the first pilot trial; pilot: the pilot trials (dev prompts only)")
    ap.add_argument("--workers", type=int, default=1, help="parallel requests; match llama-server --parallel")
    ap.add_argument("--manifest", help="run manifest (model, llama.cpp commit, GPU) written once into --out")
    a = ap.parse_args(argv)

    rows = [json.loads(x) for x in Path(a.prompts).read_text(encoding="utf-8").splitlines() if x.strip()]
    for r in rows:
        if prompt_sha256(r["prompt"]) != r["prompt_sha256"]:
            raise SystemExit(f"{r['trial_id']}: prompt hash mismatch, bundle damaged")
    if a.only != "all":
        rows = [r for r in rows if r.get("pilot")]
        rows = rows[:1] if a.only == "smoke" else rows
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = done_trials(out)
    todo = [r for r in rows if r["trial_id"] not in done]
    lock = threading.Lock()
    with lock, out.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"run": {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "prompts": Path(a.prompts).name,
                                    "only": a.only, "workers": a.workers, "sampling": SAMPLING,
                                    "manifest": json.loads(Path(a.manifest).read_text(encoding="utf-8")) if a.manifest else None}})
                + "\n")
    print(f"{len(rows)} trials, {len(rows) - len(todo)} already done, {len(todo)} to run", flush=True)
    transport = LlamaServerTransport(a.url)
    t0 = time.perf_counter()

    def one(r):
        c = transport.complete(r["prompt"], r["seed"])
        rec = {k: r[k] for k in ("trial_id", "case_id", "group", "replicate", "seed", "prompt_version",
                                 "prompt_sha256")}
        rec["completion"] = c.to_json()
        with lock, out.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
        return r["trial_id"], c

    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for i, (tid, c) in enumerate(pool.map(one, todo), 1):
            state = c.error or f"{c.finish_reason}, {c.completion_tokens} tokens, {c.seconds} s"
            print(f"[{i}/{len(todo)}] {tid}: {state}  (elapsed {time.perf_counter() - t0:.0f} s)", flush=True)


if __name__ == "__main__":
    main()
