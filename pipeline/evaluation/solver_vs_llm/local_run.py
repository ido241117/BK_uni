"""Run the LLM trials on this machine (CPU llama-server) instead of Colab.

    cd pipeline
    python -m evaluation.solver_vs_llm.local_run smoke      # one dev trial, prints the answer's tail and speed
    python -m evaluation.solver_vs_llm.local_run pilot      # the 5 pilot dev cases
    python -m evaluation.solver_vs_llm.local_run heldout    # 130 held-out trials (only after the pilot review)
    -> evaluation/solver_vs_llm/results/llm/<block>.jsonl, scored by ``score_llm`` as for the Colab run

Same prompts (the exported bundle's JSONL, re-exported if absent), same model file, sampling and
context per slot as the Colab protocol; what differs is recorded in the run manifest (CPU, threads,
llama.cpp build). Resumable like the Colab run: finished trials are skipped. Do not run it next to a
solver benchmark block: both would share the same cores.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import platform
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from evaluation.solver_vs_llm.colab import export as bundle

HERE = Path(__file__).parent
LOCAL = Path(os.environ.get("LLM_LOCAL", "D:/U/DACN/llm-local"))   # binaries and model, outside the repo
SERVER = LOCAL / "llama-b12977-bin-win-cpu-x64" / "llama-server.exe"
MODEL = LOCAL / "models" / bundle.MODEL["file"]
OUT = HERE / "results" / "llm"
THREADS = 3            # leave one physical core of the i7-8550U free during generation
THREADS_BATCH = 6      # leave two of its eight logical CPUs free while reading the prompt
PARALLEL = 1           # one slot: on CPU parallel slots only split the same throughput
SERVER_TIMEOUT = 36000  # llama-server read/write timeout (s); its default would cut long answers
REQUEST_TIMEOUT = 6 * 3600.0


def model_sha256(path: Path) -> str:
    cache = path.with_suffix(path.suffix + ".sha256")
    if cache.exists():
        return cache.read_text().strip()
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 24), b""):
            h.update(block)
    cache.write_text(h.hexdigest())
    return h.hexdigest()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(port: int, log: Path) -> subprocess.Popen:
    args = [str(SERVER), "-m", str(MODEL), "-c", str(PARALLEL * bundle.CTX_PER_SLOT), "--parallel", str(PARALLEL),
            "-t", str(THREADS), "-tb", str(THREADS_BATCH), "--jinja", "--timeout", str(SERVER_TIMEOUT), "--host", "127.0.0.1",
            "--port", str(port)]
    proc = subprocess.Popen(args, stdout=log.open("w", encoding="utf-8"), stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}"
    for _ in range(240):
        if proc.poll() is not None:
            raise RuntimeError(f"llama-server exited ({proc.returncode}):\n{log.read_text(errors='replace')[-3000:]}")
        try:
            if json.load(urllib.request.urlopen(url + "/health")).get("status") == "ok":
                return proc
        except Exception:
            pass
        time.sleep(2)
    proc.terminate()
    raise RuntimeError(f"llama-server not ready after 8 minutes:\n{log.read_text(errors='replace')[-3000:]}")


def manifest(path: Path, no_think: bool) -> None:
    version = subprocess.run([str(SERVER), "--version"], capture_output=True, text=True)
    path.write_text(json.dumps({
        "model_repo": bundle.MODEL["repo"], "model_file": bundle.MODEL["file"], "model_sha256": model_sha256(MODEL),
        "llama_cpp": (version.stdout + version.stderr).strip()[-300:], "llama_cpp_asset": SERVER.parent.name,
        "device": f"CPU {platform.processor()}, {os.cpu_count()} logical CPUs", "threads": THREADS,
        "threads_batch": THREADS_BATCH, "thinking": not no_think,
        "parallel": PARALLEL, "ctx_per_slot": bundle.CTX_PER_SLOT,
        "server_flags": ["--jinja", "-t", str(THREADS), "-tb", str(THREADS_BATCH), "--timeout", str(SERVER_TIMEOUT)]}, indent=1), encoding="utf-8")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("block", choices=("smoke", "pilot", "heldout"))
    ap.add_argument("--no-think", action="store_true", help="Qwen3 non-thinking mode (the CPU-feasible setting)")
    ap.add_argument("--max-tokens", type=int, help="override the sampling preset's max_tokens")
    ap.add_argument("--out", help="results file name (default <block>.jsonl)")
    ap.add_argument("--max-replicate", type=int, help="held-out: replicates 0..N only (1 = one extra seed)")
    a = ap.parse_args(argv)
    for p in (SERVER, MODEL):
        if not p.exists():
            raise SystemExit(f"missing {p} (set LLM_LOCAL to the folder holding the binaries and models/)")
    files = bundle.OUT / "llm_bundle"          # the runner and its transport ship there, beside the prompts
    if not (files / "prompts_dev.jsonl").exists():
        bundle.export()
    shutil.copy(bundle.transport_module.__file__, files / "transport.py")   # current runner, prompts unchanged
    shutil.copy(bundle.HERE / "run_bundle.py", files / "run_bundle.py")
    OUT.mkdir(parents=True, exist_ok=True)
    man = OUT / "manifest_local.json"
    manifest(man, a.no_think)
    port = free_port()
    print(f"starting llama-server on port {port} ({THREADS} threads)", flush=True)
    server = start_server(port, OUT / "server_local.log")
    try:
        prompts = files / ("prompts_heldout.jsonl" if a.block == "heldout" else "prompts_dev.jsonl")
        out = OUT / (a.out or f"{a.block}.jsonl")
        args = ["--prompts", str(prompts), "--out", str(out), "--url", f"http://127.0.0.1:{port}",
                "--workers", str(PARALLEL), "--manifest", str(man), "--timeout", str(REQUEST_TIMEOUT)]
        if a.block != "heldout":
            args += ["--only", a.block]
        if a.no_think:
            args.append("--no-think")
        if a.max_tokens:
            args += ["--max-tokens", str(a.max_tokens)]
        if a.max_replicate is not None:
            args += ["--max-replicate", str(a.max_replicate)]
        subprocess.run([sys.executable, str(files / "run_bundle.py"), *args], check=True)
    finally:
        server.terminate()
        server.wait()
    if a.block == "smoke":
        last = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()
                if '"completion"' in x][-1]["completion"]
        if last.get("error"):
            print("transport error:", last["error"])
        print(last["finish_reason"], last["completion_tokens"], "tokens,", last["seconds"], "s")
        print(last["text"][-1500:])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
