"""Write the Colab bundle of the LLM trials: prompts, protocol, runner, notebook, as one zip.

    cd pipeline
    python -m evaluation.solver_vs_llm.colab.export            # -> evaluation/solver_vs_llm/colab/bundle/llm_bundle.zip

The prompts are rendered by the solver's own ``render`` from the restored frozen cases, so a
replayed answer is found again by the scorer through the same prompt hash. Re-export after any change
to the prompt; the held-out run uses the bundle exported after the pilot froze the protocol.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

from evaluation.solver_vs_llm.llm_trials import pilot_cases, repeat_subset, trials
from evaluation.solver_vs_llm.restore import FROZEN, frozen_sha256, load_cases
from planner.solvers.llm import transport as transport_module
from planner.solvers.llm.adapter import PROMPT_VERSION
from planner.solvers.llm.parse import PARSER_VERSION
from planner.solvers.llm.prompt import render
from planner.solvers.llm.transport import SAMPLING, prompt_sha256

HERE = Path(__file__).parent
OUT = HERE / "bundle"
RESULTS_DIR = f"results-{PROMPT_VERSION}"   # under MyDrive/llm/
MODEL = {"repo": "Qwen/Qwen3-8B-GGUF", "file": "Qwen3-8B-Q4_K_M.gguf"}
CTX_PER_SLOT = 20480        # prompt (about 2.5k tokens) + 16,384 output tokens, with margin
PARALLEL = 2                # llama-server slots on a free T4 (16 GB): model ~5 GB + 2 x ~3 GB KV cache
LLAMA_CPP_TAG = "b12977"    # nightly of 2026-12-04; ships llama-b12977-bin-ubuntu-cuda-12.8-x64.tar.gz

# Notebook cell: install llama-server into MyDrive/llm/llama-bin once, then copy it to /content/llama-bin.
# Prebuilt release binary first; a source build only if that binary does not list a CUDA device. Every step
# checks its exit code, and nothing is written to Drive until the server has listed the GPU.
LLAMA_CELL = r"""import re, shutil, tarfile
BIN, LOCAL, STAGE = DRIVE + '/llama-bin', '/content/llama-bin', '/content/llama-stage'

def sh(cmd):
    p = subprocess.Popen(cmd, shell=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    tail, last = [], None
    for line in p.stdout:
        tail = (tail + [line])[-60:]
        pct = re.match(r'\[\s*(\d+)%\]', line)
        if pct and pct.group(1) != last:                 # cmake progress, once per percent
            last = pct.group(1); print(f'{last}% {time.strftime("%H:%M")}', flush=True)
    if p.wait():
        raise RuntimeError(f'failed ({p.returncode}): {cmd}\n' + ''.join(tail))

def lib_env(d):              # the binary's folder first, Colab's own library path (NVIDIA driver) kept
    return {**os.environ, 'LD_LIBRARY_PATH': ':'.join(x for x in (d, os.environ.get('LD_LIBRARY_PATH')) if x)}

def sees_gpu(d):
    r = subprocess.run([d + '/llama-server', '--list-devices'], text=True, capture_output=True, env=lib_env(d))
    print((r.stdout + r.stderr)[-1500:])
    return r.returncode == 0 and re.search(r'CUDA\d+:', r.stdout + r.stderr) is not None

def diagnose(d):            # why no CUDA device: driver, missing libraries of the CUDA backend
    print(subprocess.run('nvidia-smi --query-gpu=name,driver_version --format=csv,noheader; '
                         'ldconfig -p | grep -E "libcuda.so" ; echo LD_LIBRARY_PATH=$LD_LIBRARY_PATH',
                         shell=True, text=True, capture_output=True).stdout)
    for f in sorted(os.listdir(d)):
        if f.startswith('libggml-cuda'):
            out = subprocess.run(['ldd', os.path.join(d, f)], text=True, capture_output=True, env=lib_env(d)).stdout
            print(f, 'missing:', [l.strip() for l in out.splitlines() if 'not found' in l] or 'none')

def prebuilt():
    rel = json.load(urllib.request.urlopen(
        f'https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/{LLAMA_CPP_TAG}'))
    suffix = f'bin-ubuntu-cuda-{CUDA_FLAVOUR}-x64.tar.gz'
    assets = [a for a in rel['assets'] if a['name'].endswith(suffix)]   # llama-... and cudart-llama-...
    if not any(a['name'].startswith('llama-') for a in assets):
        raise RuntimeError(f'no llama-*-{suffix} in release {LLAMA_CPP_TAG}')
    shutil.rmtree('/content/llama-dl', ignore_errors=True); os.makedirs('/content/llama-dl')
    for a in assets:
        path = '/content/llama-dl/' + a['name']
        print('download', a['name'], a['size'] // 2**20, 'MiB')
        urllib.request.urlretrieve(a['browser_download_url'], path)
        tarfile.open(path).extractall('/content/llama-dl/x', filter='tar')
    server = next(os.path.join(r, 'llama-server') for r, _, f in os.walk('/content/llama-dl/x') if 'llama-server' in f)
    shutil.copytree(os.path.dirname(server), STAGE, symlinks=True)
    for r, _, files in os.walk('/content/llama-dl/x'):                # CUDA runtime libraries next to the binary
        for f in files:
            if '.so' in f and not os.path.exists(os.path.join(STAGE, f)):
                shutil.copy2(os.path.join(r, f), STAGE, follow_symlinks=False)
    return f"{LLAMA_CPP_TAG} {rel['target_commitish']} prebuilt {[a['name'] for a in assets]}"

def build():
    src = '/content/llama.cpp'
    if not os.path.exists(src + '/.git'):
        sh(f'git clone -q https://github.com/ggml-org/llama.cpp {src}')
    sh(f'git -C {src} checkout -q {LLAMA_CPP_TAG}')
    sh(f'cmake -S {src} -B {src}/build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DGGML_CUDA_NCCL=OFF '
       '-DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF')
    sh(f'cmake --build {src}/build --config Release -j {os.cpu_count()} --target llama-server')
    shutil.copytree(src + '/build/bin', STAGE, symlinks=True)
    commit = subprocess.check_output(['git', '-C', src, 'rev-parse', 'HEAD']).decode().strip()
    return f'{LLAMA_CPP_TAG} {commit} built from source, sm_75'

if not os.path.exists(BIN + '/llama-server'):
    shutil.rmtree(BIN, ignore_errors=True)                    # leftovers of an interrupted install
    info = None
    if not FORCE_BUILD:
        shutil.rmtree(STAGE, ignore_errors=True)
        info = prebuilt()
        if not sees_gpu(STAGE):
            diagnose(STAGE)
            raise RuntimeError('the prebuilt binary lists no CUDA device (diagnostics above); send them back, '
                               'or set FORCE_BUILD = True to compile from source (slow)')
    if info is None:
        shutil.rmtree(STAGE, ignore_errors=True)
        info = build()
        if not sees_gpu(STAGE):
            raise RuntimeError('the source build lists no CUDA device')
    shutil.copytree(STAGE, BIN)                               # Drive stores no symlinks: copy the files
    open(BIN + '/COMMIT', 'w').write(info)
shutil.rmtree(LOCAL, ignore_errors=True)
shutil.copytree(BIN, LOCAL)
os.chmod(LOCAL + '/llama-server', 0o755)
assert sees_gpu(LOCAL), 'llama-server lists no CUDA device'
print('llama.cpp', open(BIN + '/COMMIT').read())"""

# Notebook cell: start llama-server on a free port (on Colab another process held 8080, 2026-12-11) and wait
# until /health says ok; stop with the log if the server exits or is not ready within 10 minutes.
SERVER_CELL = r"""import socket
if 'server' in globals() and server.poll() is None:
    server.terminate(); server.wait()                         # a server from an earlier run of this cell
with socket.socket() as sock:
    sock.bind(('127.0.0.1', 0)); PORT = sock.getsockname()[1]
URL = f'http://127.0.0.1:{PORT}'
server = subprocess.Popen(['/content/llama-bin/llama-server', '-m', MODEL, '-c', str(PARALLEL * CTX_PER_SLOT),
                           '--parallel', str(PARALLEL), '-ngl', '99', '--jinja', '--host', '127.0.0.1',
                           '--port', str(PORT)], stdout=open('/content/server.log', 'w'), stderr=subprocess.STDOUT,
                          env=lib_env('/content/llama-bin'))
for _ in range(120):
    if server.poll() is not None:
        print(open('/content/server.log').read()[-3000:])
        raise RuntimeError(f'llama-server exited with code {server.returncode} (log above)')
    try:
        if json.load(urllib.request.urlopen(URL + '/health')).get('status') == 'ok':
            print('server ready at', URL); break
    except Exception:
        pass
    time.sleep(5)
else:
    print(open('/content/server.log').read()[-3000:])
    raise RuntimeError('llama-server not ready after 10 minutes (log above)')"""


def prompt_rows(cases) -> tuple[list[dict], list[dict]]:
    by_id = {c.id: c for c in cases}
    pilot = set(pilot_cases(cases))
    dev, held = [], []
    for t in trials(cases):
        c = by_id[t.case_id]
        p = render(c.fixture, c.scenario)
        row = {"trial_id": t.trial_id, "case_id": t.case_id, "group": t.group, "replicate": t.replicate,
               "seed": t.seed, "prompt_version": PROMPT_VERSION, "prompt_sha256": prompt_sha256(p),
               "pilot": t.case_id in pilot, "prompt": p}
        (dev if t.group == "dev" else held).append(row)
    return dev, held


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def notebook() -> dict:
    md = lambda s: {"cell_type": "markdown", "metadata": {}, "source": s}  # noqa: E731
    code = lambda s: {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s}  # noqa: E731
    cells = [
        md("# LLM trials on a free Colab T4\n\nRuntime > Change runtime type > **T4 GPU**. Upload `llm_bundle.zip` "
           "to `MyDrive/llm/`. Run the cells in order. Answers go to "
           f"`MyDrive/llm/{RESULTS_DIR}/` after every trial, so "
           "a disconnected session continues where it stopped: rerun all cells (the llama.cpp binary and the model are "
           "cached on Drive).\n\n**Order:** smoke test -> pilot (5 dev cases) -> send the pilot file back for review -> "
           "held-out run only after the protocol is frozen."),
        code("DRIVE = '/content/drive/MyDrive/llm'\n"
             f"RESULTS = DRIVE + '/{RESULTS_DIR}'   # one folder per prompt version: old answers are never resumed\n"
             f"PARALLEL = {PARALLEL}            # llama-server slots = parallel requests\n"
             f"CTX_PER_SLOT = {CTX_PER_SLOT}\n"
             f"MODEL_REPO, MODEL_FILE = {MODEL['repo']!r}, {MODEL['file']!r}\n"
             f"LLAMA_CPP_TAG = {LLAMA_CPP_TAG!r}     # release tag: prebuilt binary, or the source checked out by the fallback build\n"
             "CUDA_FLAVOUR = '12.8'      # prebuilt asset llama-<tag>-bin-ubuntu-cuda-<flavour>-x64.tar.gz\n"
             "FORCE_BUILD = False        # True: skip the prebuilt binary and compile from source (slow on Colab)\n"),
        code("from google.colab import drive\ndrive.mount('/content/drive')\n"
             "import os, zipfile, subprocess, json, hashlib, time, urllib.request\n"
             "os.makedirs(RESULTS, exist_ok=True)\n"
             "zipfile.ZipFile(DRIVE + '/llm_bundle.zip').extractall('/content/bundle')\n"
             "print(open('/content/bundle/README.md').read()[:400])\n"
             "!nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv"),
        md("## llama.cpp with CUDA (prebuilt release binary and CUDA runtime, about 800 MB; then copied from Drive)\n\n"
           "If the binary does not see the GPU, the cell prints diagnostics and stops; `FORCE_BUILD = True` "
           "compiles from source instead (untimed; can exceed 30 min on the 2-CPU Colab VM). If the smoke test later fails with `no kernel image is available`, set "
           "`FORCE_BUILD = True`, delete `MyDrive/llm/llama-bin` and rerun from this cell."),
        code(LLAMA_CELL),
        md("## Model (5 GB, cached on Drive)"),
        code("from huggingface_hub import hf_hub_download\n"
             "MODEL = hf_hub_download(MODEL_REPO, MODEL_FILE, cache_dir=DRIVE + '/hf')\n"
             "sha_file = DRIVE + '/model.sha256'\n"
             "if not os.path.exists(sha_file):\n"
             "    h = hashlib.sha256()\n"
             "    with open(MODEL, 'rb') as f:\n"
             "        for block in iter(lambda: f.read(1 << 24), b''):\n"
             "            h.update(block)\n"
             "    open(sha_file, 'w').write(h.hexdigest())\n"
             "gpu = subprocess.check_output(['nvidia-smi', '--query-gpu=name,driver_version', '--format=csv,noheader']).decode().strip()\n"
             "manifest = {'model_repo': MODEL_REPO, 'model_file': MODEL_FILE, 'model_sha256': open(sha_file).read(),\n"
             "            'llama_cpp_commit': open(BIN + '/COMMIT').read(), 'gpu': gpu, 'parallel': PARALLEL,\n"
             "            'ctx_per_slot': CTX_PER_SLOT, 'server_flags': ['--jinja', '-ngl', '99']}\n"
             "json.dump(manifest, open('/content/manifest.json', 'w'), indent=1)\n"
             "manifest"),
        md("## Start llama-server"),
        code(SERVER_CELL),
        md("## 1. Smoke test: one dev trial"),
        code("!python /content/bundle/run_bundle.py --prompts /content/bundle/prompts_dev.jsonl "
             "--out {RESULTS}/smoke.jsonl --only smoke --url {URL} --manifest /content/manifest.json\n"
             "last = [json.loads(l) for l in open(RESULTS + '/smoke.jsonl') if 'completion' in l][-1]\n"
             "if last['completion'].get('error'):\n"
             "    print('transport error:', last['completion']['error'])\n"
             "print(last['completion']['finish_reason'], last['completion']['completion_tokens'], 'tokens')\n"
             "print(last['completion']['text'][-1500:])"),
        md(f"## 2. Pilot: 5 dev cases, one answer each\n\nSend `MyDrive/llm/{RESULTS_DIR}/pilot.jsonl` back for review "
           "before anything else; the seconds per answer give the held-out run time."),
        code("!python /content/bundle/run_bundle.py --prompts /content/bundle/prompts_dev.jsonl "
             "--out {RESULTS}/pilot.jsonl --only pilot --workers {PARALLEL} --url {URL} --manifest /content/manifest.json"),
        md("## 3. Held-out run: 130 trials\n\n**Only after the pilot review froze the protocol** (and with the bundle "
           "exported after that). Rerun this cell after a disconnect; finished trials are skipped."),
        code("!python /content/bundle/run_bundle.py --prompts /content/bundle/prompts_heldout.jsonl "
             "--out {RESULTS}/heldout.jsonl --workers {PARALLEL} --url {URL} --manifest /content/manifest.json"),
        code("server.terminate()"),
    ]
    return {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4"},
                                         "kernelspec": {"name": "python3", "display_name": "Python 3"}},
            "nbformat": 4, "nbformat_minor": 5}


README = """# LLM bundle (Colab, free T4)

Built by `python -m evaluation.solver_vs_llm.colab.export` from the frozen test set.

| File | Content |
|---|---|
| `llm_colab.ipynb` | Notebook: llama.cpp with CUDA, Qwen3-8B Q4_K_M, smoke test, pilot, held-out run |
| `prompts_dev.jsonl` | {n_dev} dev trials (prompt work, smoke test, pilot = the `pilot` rows) |
| `prompts_heldout.jsonl` | {n_held} held-out trials: 60 test + 10 infeasible (replicate 0), 30 x 2 repeats |
| `protocol.json` | Prompt and parser versions, sampling, seeds, repeat subset, frozen-file hash |
| `run_bundle.py`, `transport.py` | Runner (resumable) and the solver's own transport |

Steps: upload `llm_bundle.zip` to `MyDrive/llm/`, extract `llm_colab.ipynb` from the zip and open it in
Colab with a T4 runtime (the notebook reads the zip from Drive), then run the cells in order. Results:
`MyDrive/llm/{results_dir}/*.jsonl`; bring them back to
`pipeline/evaluation/solver_vs_llm/results/llm/` and score them with
`python -m evaluation.solver_vs_llm.score_llm`.
"""


def export(out: Path = OUT) -> Path:
    cases = load_cases()
    dev, held = prompt_rows(cases)
    if out.exists():
        shutil.rmtree(out)
    files = out / "llm_bundle"
    files.mkdir(parents=True)
    for name, rows in (("prompts_dev.jsonl", dev), ("prompts_heldout.jsonl", held)):
        (files / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    shutil.copy(transport_module.__file__, files / "transport.py")
    shutil.copy(HERE / "run_bundle.py", files / "run_bundle.py")
    (files / "llm_colab.ipynb").write_text(json.dumps(notebook(), indent=1), encoding="utf-8")
    (files / "README.md").write_text(README.format(results_dir=RESULTS_DIR, n_dev=len(dev), n_held=len(held)), encoding="utf-8")
    protocol = {"prompt_version": PROMPT_VERSION, "parser_version": PARSER_VERSION, "sampling": SAMPLING,
                "model": MODEL, "ctx_per_slot": CTX_PER_SLOT, "parallel": PARALLEL,
                "frozen_testset": {"path": str(FROZEN.relative_to(FROZEN.parents[3])), "sha256": frozen_sha256()},
                "repeat_subset": repeat_subset(cases), "pilot_cases": pilot_cases(cases),
                "trials": {r["trial_id"]: {"seed": r["seed"], "prompt_sha256": r["prompt_sha256"]} for r in dev + held},
                "files": {p.name: _sha(p) for p in sorted(files.iterdir())}}
    (files / "protocol.json").write_text(json.dumps(protocol, indent=1), encoding="utf-8")
    zpath = out / "llm_bundle.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(files.iterdir()):
            z.write(p, p.name)
    return zpath


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    z = export(ap.parse_args(argv).out)
    print(f"wrote {z} ({z.stat().st_size // 1024} KiB)")


if __name__ == "__main__":
    main()
