"""Completion transports of the LLM solver. Standard library only, so the Colab bundle can ship this file.

    t = LlamaServerTransport("http://127.0.0.1:8080", SAMPLING)   # llama.cpp ``llama-server``
    c = t.complete(prompt, seed)          # -> Completion(text, finish_reason, tokens, seconds, ...)

| Transport | Use |
|---|---|
| ``LlamaServerTransport`` | a running ``llama-server`` (OpenAI-style ``/v1/chat/completions``); Colab |
| ``ReplayTransport`` | answers stored in a results JSONL (the Colab output), looked up by prompt hash and seed |
| ``FakeTransport`` | tests: fixed answers, no model |

``Completion.text`` is the full output: the reasoning (``reasoning_content``, if the server splits it
off) wrapped in ``<think>...</think>``, then the answer, so the parser and the stored record see the
same text whatever the server's reasoning format.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

# Qwen3 thinking-mode settings from the model card (docs/minimal-comparison-plan.md section 0).
SAMPLING = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "max_tokens": 16384}
# Qwen3 non-thinking settings from the model card; the chat template is told enable_thinking=false
# (llama-server --jinja), so no <think> block is generated. Used for the local CPU run.
SAMPLING_NO_THINK = {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "max_tokens": 4096,
                     "chat_template_kwargs": {"enable_thinking": False}}


def prompt_sha256(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Completion:
    text: str
    finish_reason: str | None          # "stop", "length", or None if unknown
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    seconds: float | None = None
    model: str | None = None
    error: str | None = None           # transport failure after the retries; text is then ""

    def to_json(self) -> dict:
        return asdict(self)


def join_reasoning(reasoning: str | None, content: str | None) -> str:
    content = content or ""
    return f"<think>{reasoning}</think>\n{content}" if reasoning else content


class FakeTransport:
    """Returns ``answers`` in order (str, or a Completion)."""

    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def complete(self, prompt: str, seed: int) -> Completion:
        self.calls.append((prompt, seed))
        a = self.answers.pop(0)
        return a if isinstance(a, Completion) else Completion(a, "stop", seconds=0.0, model="fake")


class ReplayTransport:
    """Answers from a results JSONL written by the Colab runner; one record per (prompt hash, seed)."""

    def __init__(self, path: str | Path):
        self.records: dict[tuple[str, int], dict] = {}
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if "completion" in r:
                    self.records[(r["prompt_sha256"], int(r["seed"]))] = r

    def complete(self, prompt: str, seed: int) -> Completion:
        r = self.records.get((prompt_sha256(prompt), int(seed)))
        if r is None:
            raise KeyError(f"no stored answer for prompt {prompt_sha256(prompt)[:12]} seed {seed}")
        return Completion(**r["completion"])


class LlamaServerTransport:
    """llama.cpp ``llama-server`` started with ``--jinja`` (Qwen3 chat template; thinking on unless
    ``sampling`` is ``SAMPLING_NO_THINK``).
    ``retries`` covers connection and server errors only, never a bad answer."""

    def __init__(self, url: str, sampling: dict | None = None, timeout: float = 3600.0, retries: int = 2):
        self.url = url.rstrip("/") + "/v1/chat/completions"
        self.sampling = dict(SAMPLING if sampling is None else sampling)
        self.timeout, self.retries = timeout, retries

    def complete(self, prompt: str, seed: int) -> Completion:
        body = json.dumps({"messages": [{"role": "user", "content": prompt}], "seed": int(seed),
                           "stream": False, **self.sampling}).encode("utf-8")
        last = ""
        for attempt in range(self.retries + 1):
            t0 = time.perf_counter()
            try:
                req = urllib.request.Request(self.url, body, {"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                choice = data["choices"][0]
                if not isinstance(choice, dict):
                    raise TypeError("choice is not an object")
                msg = choice.get("message") or {}
                if not isinstance(msg, dict):
                    raise TypeError("message is not an object")
                usage = data.get("usage") or {}
                if not isinstance(usage, dict):
                    raise TypeError("usage is not an object")
            except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError,
                    KeyError, IndexError, TypeError, AttributeError) as e:
                reply = e.read()[:300].decode("utf-8", "replace") if isinstance(e, urllib.error.HTTPError) else ""
                last = f"attempt {attempt + 1}: {e!r}" + (f" {reply}" if reply else "")
                if attempt < self.retries:
                    time.sleep(min(30, 5 * (attempt + 1)))
                continue
            seconds = time.perf_counter() - t0
            return Completion(join_reasoning(msg.get("reasoning_content"), msg.get("content")),
                              choice.get("finish_reason"), usage.get("prompt_tokens"),
                              usage.get("completion_tokens"), round(seconds, 3), data.get("model"))
        return Completion("", None, error=last)
