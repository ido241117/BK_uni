"""Strict parser of an LLM answer: one terminal JSON object, no repair.

    parsed = parse_answer(text, finish_reason)
    parsed.outcome    "plan" | "infeasible_claim" | "parse_error" | "schema_error" | "token_limit"
    parsed.plan       [{"semester_code": ..., "courses": [...]}, ...] for "plan", else None
    parsed.reason     the infeasibility reason, if given
    parsed.errors     why parsing failed

Rules (``docs/llm-solver-construction-plan.md`` 4.4, 5.1):

- A leading ``<think>...</think>`` block is the model's reasoning and is set aside; an unterminated
  one means the answer never came (``token_limit`` if the output limit was hit, else ``parse_error``).
- The answer must end with exactly one JSON object (optionally inside one ```` ``` ```` fence), with
  only whitespace after it. Prose before it is allowed (reasoning); another answer object anywhere in
  the answer part is an error. Nothing is repaired: no punctuation fixes, no guessed truncation.
- Schema (prompt answer format): ``{"semesters": [{"semester_code": str, "courses": [str, ...]}, ...]}``
  or ``{"infeasible": true}`` with an optional ``"reason": str``. Other keys, wrong types, repeated
  semester rows or ``"infeasible": false`` are schema errors.
- Unknown or duplicate course codes and unknown term codes are not parse errors: the plan is kept
  as given and the validator reports them.
- ``finish_reason == "length"`` (output limit) is ``token_limit`` whatever the text holds.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

PARSER_VERSION = "1"
_THINK = re.compile(r"^\s*<think>(.*?)</think>", re.S)
_FENCE_END = re.compile(r"\n?```\s*$")
_FENCE_START = re.compile(r"```(?:json)?\s*\n?$")


@dataclass(frozen=True)
class Parsed:
    outcome: str
    plan: list[dict[str, Any]] | None = None
    reason: str | None = None
    errors: list[str] = field(default_factory=list)
    reasoning: str = ""


def split_reasoning(text: str) -> tuple[str, str, bool]:
    """(reasoning, answer, closed). ``closed`` is False when a ``<think>`` block never ends."""
    m = _THINK.match(text)
    if m:
        return m.group(1), text[m.end():], True
    if text.lstrip().startswith("<think>"):
        return text.lstrip()[len("<think>"):], "", False
    return "", text, True


def _objects(text: str) -> list[tuple[int, int, Any]]:
    """Every top-level JSON object in ``text`` that decodes: (start, end, value)."""
    dec = json.JSONDecoder()
    out, i = [], 0
    while True:
        i = text.find("{", i)
        if i < 0:
            return out
        try:
            value, end = dec.raw_decode(text, i)
        except json.JSONDecodeError:
            i += 1
            continue
        if isinstance(value, dict):
            out.append((i, end, value))
            i = end
        else:
            i += 1


def _is_answer(value: dict) -> bool:
    return "semesters" in value or "infeasible" in value


def _schema(value: dict) -> tuple[str, list[dict] | None, str | None, list[str]]:
    if "semesters" in value:
        extra = set(value) - {"semesters"}
        if extra:
            return "schema_error", None, None, [f"unknown keys {sorted(extra)}"]
        rows = value["semesters"]
        if not isinstance(rows, list):
            return "schema_error", None, None, ["semesters is not a list"]
        seen, errors = set(), []
        for j, row in enumerate(rows):
            if not isinstance(row, dict) or set(row) != {"semester_code", "courses"}:
                errors.append(f"row {j}: needs exactly semester_code and courses")
                continue
            if not isinstance(row["semester_code"], str):
                errors.append(f"row {j}: semester_code is not a string")
            elif row["semester_code"] in seen:
                errors.append(f"row {j}: semester {row['semester_code']} repeated")
            else:
                seen.add(row["semester_code"])
            if not isinstance(row["courses"], list) or not all(isinstance(c, str) for c in row["courses"]):
                errors.append(f"row {j}: courses is not a list of strings")
        if errors:
            return "schema_error", None, None, errors
        return "plan", [{"semester_code": r["semester_code"], "courses": list(r["courses"])} for r in rows], None, []
    extra = set(value) - {"infeasible", "reason"}
    if extra:
        return "schema_error", None, None, [f"unknown keys {sorted(extra)}"]
    if value["infeasible"] is not True:
        return "schema_error", None, None, ["infeasible must be true (a plan uses the semesters form)"]
    reason = value.get("reason")
    if reason is not None and not isinstance(reason, str):
        return "schema_error", None, None, ["reason is not a string"]
    return "infeasible_claim", None, reason, []


def parse_answer(text: str, finish_reason: str | None = "stop") -> Parsed:
    reasoning, answer, closed = split_reasoning(text)
    if finish_reason == "length":
        return Parsed("token_limit", errors=["output token limit reached"], reasoning=reasoning)
    if not closed:
        return Parsed("parse_error", errors=["reasoning block never closed"], reasoning=reasoning)
    body = answer.rstrip()
    fenced = _FENCE_END.search(body)
    if fenced:
        body = body[:fenced.start()].rstrip()
    objs = [o for o in _objects(body) if _is_answer(o[2])]
    if not objs:
        return Parsed("parse_error", errors=["no JSON answer object"], reasoning=reasoning)
    if len(objs) > 1:
        return Parsed("parse_error", errors=[f"{len(objs)} answer objects"], reasoning=reasoning)
    start, end, value = objs[0]
    if body[end:].strip():
        return Parsed("parse_error", errors=["text after the JSON answer"], reasoning=reasoning)
    if fenced and not _FENCE_START.search(body[:start].rstrip(" ")):
        return Parsed("parse_error", errors=["closing fence without an opening fence"], reasoning=reasoning)
    outcome, plan, reason, errors = _schema(value)
    return Parsed(outcome, plan, reason, errors, reasoning)
