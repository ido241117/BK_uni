"""Sample inputs: ``toy.json`` (made up, 14 courses) and ``khmt2023.json`` (real curriculum, made-up student)."""

from pathlib import Path

TOY = Path(__file__).with_name("fixtures") / "toy.json"
KHMT = TOY.with_name("khmt2023.json")
